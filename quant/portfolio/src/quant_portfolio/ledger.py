"""Per-strategy virtual ledger and feasibility clamp (design.md §3.3, plan.md decision 6).

`StrategyLedger` isn't a `common/` type (not in design.md §2.1's frozen list) — it's defined
here, mirroring the `strategy_ledgers` table (design.md §2.2) column-for-column, the same way
`quant_evaluation.metrics` defines `Metrics`/`MonteCarloResult` locally rather than in
`common/`.

**Reinvestment formula** (confirmed with the user for this WP, since plan.md's "configurable
factor applied to realized profit growth, not flat compounding" doesn't say how losses
behave): the strategy's own cash allocation never grows back up — `initial_allocation`
(derived as `cash_gbp - realized_pnl_gbp`, since cash only ever moves by realized P&L in this
ledger) is reduced dollar-for-dollar by a loss, but only `reinvestment_factor` of a profit is
added back to the deployable pot:

    available_pot = initial_allocation + realized_pnl_gbp            if realized_pnl_gbp < 0
                   = initial_allocation + reinvestment_factor * realized_pnl_gbp   otherwise

**`unrealized_pnl_gbp` flagged assumption**: this interface receives only `Fill`s via
`record_fill`, never ticks, so there is no live price feed to mark open positions against.
`unrealized_pnl_gbp` is therefore a best-effort, non-authoritative figure: after a fill,
it is replaced by the mark-to-that-fill's-price unrealized P&L of *only the instrument just
filled*. For a strategy trading a single instrument this is exact; for a strategy holding
positions in more than one instrument, the other instruments' contributions are simply
dropped until their own next fill, rather than invented from a stale price. This column is
never used in `check_feasibility`'s clamp (that uses `realized_pnl_gbp` only), so the
simplification doesn't distort risk sizing.

This also assumes `Fill.price` (and `Position.avg_price`) are already denominated in the
strategy's fixed base currency (GBP, plan.md decision 0) — consistent with
`TargetPosition.equity_value_gbp` already being GBP-normalized by the strategy itself before
it ever reaches `Portfolio`.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from quant_common.enums import Side
from quant_common.schema import orders, positions, strategy_ledgers
from quant_common.types import Fill, TargetPosition
from sqlalchemy.engine import Connection


@dataclass(frozen=True)
class StrategyLedger:
    strategy_id: str
    cash_gbp: Decimal
    realized_pnl_gbp: Decimal
    unrealized_pnl_gbp: Decimal
    reinvestment_factor: Decimal
    updated_at: datetime


class Portfolio:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def create_ledger(
        self, strategy_id: str, initial_cash_gbp: Decimal, reinvestment_factor: Decimal
    ) -> StrategyLedger:
        """Seeds a strategy's starting virtual ledger (plan.md decision 6's "fixed cash
        amount per strategy"). Not part of the frozen §3.3 interface — a small addition
        alongside it, same precedent as WP1's `seed_default_instruments` and WP8's
        `get_broker`/`BROKER_REGISTRY`. Upserts, so re-seeding in tests is idempotent."""
        ledger = StrategyLedger(
            strategy_id=strategy_id,
            cash_gbp=initial_cash_gbp,
            realized_pnl_gbp=Decimal(0),
            unrealized_pnl_gbp=Decimal(0),
            reinvestment_factor=reinvestment_factor,
            updated_at=datetime.now(UTC),
        )
        self._upsert_ledger(ledger)
        return ledger

    def check_feasibility(
        self, strategy_id: str, target_position: TargetPosition
    ) -> TargetPosition:
        """Clamps the requested size down to what the strategy's own virtual pot can
        afford. Never scales up (design.md §3.3, plan.md line 79)."""
        ledger = self.get_ledger(strategy_id)
        initial_allocation = ledger.cash_gbp - ledger.realized_pnl_gbp
        if ledger.realized_pnl_gbp < 0:
            available_pot = initial_allocation + ledger.realized_pnl_gbp
        else:
            reinvested = ledger.reinvestment_factor * ledger.realized_pnl_gbp
            available_pot = initial_allocation + reinvested
        available_pot = max(available_pot, Decimal(0))

        requested = abs(target_position.equity_value_gbp)
        if requested == 0 or requested <= available_pot:
            return target_position

        scale = available_pot / requested
        return replace(
            target_position,
            native_size=target_position.native_size * scale,
            equity_value_gbp=target_position.equity_value_gbp * scale,
        )

    def record_fill(self, fill: Fill) -> None:
        """Resolves the fill's strategy/instrument/side via its order (looked up against
        the `orders` table — the frozen `Fill` shape carries neither), then updates the
        strategy's virtual `positions` row and `strategy_ledgers` row."""
        order_row = self._conn.execute(
            orders.select().where(orders.c.order_id == fill.order_id)
        ).fetchone()
        if order_row is None:
            raise ValueError(f"no order found for fill.order_id={fill.order_id!r}")

        strategy_id = order_row.strategy_id
        instrument_id = order_row.instrument_id
        side = Side(order_row.side)
        signed_qty = fill.qty if side is Side.BUY else -fill.qty

        position_row = self._conn.execute(
            positions.select().where(
                positions.c.strategy_id == strategy_id,
                positions.c.instrument_id == instrument_id,
            )
        ).fetchone()
        old_net_qty = Decimal(position_row.net_qty) if position_row is not None else Decimal(0)
        old_avg_price = Decimal(position_row.avg_price) if position_row is not None else Decimal(0)

        new_net_qty, new_avg_price, realized_delta = _apply_fill_to_position(
            old_net_qty, old_avg_price, signed_qty, fill.price
        )
        unrealized = (fill.price - new_avg_price) * new_net_qty if new_net_qty != 0 else Decimal(0)
        now = datetime.now(UTC)

        self._upsert_position(strategy_id, instrument_id, new_net_qty, new_avg_price, now)

        ledger = self.get_ledger(strategy_id)
        updated_ledger = replace(
            ledger,
            cash_gbp=ledger.cash_gbp + realized_delta,
            realized_pnl_gbp=ledger.realized_pnl_gbp + realized_delta,
            unrealized_pnl_gbp=unrealized,
            updated_at=now,
        )
        self._upsert_ledger(updated_ledger)

    def get_ledger(self, strategy_id: str) -> StrategyLedger:
        row = self._conn.execute(
            strategy_ledgers.select().where(strategy_ledgers.c.strategy_id == strategy_id)
        ).fetchone()
        if row is None:
            raise ValueError(f"no ledger found for strategy_id={strategy_id!r}")
        return _row_to_ledger(row)

    def _upsert_ledger(self, ledger: StrategyLedger) -> None:
        values = {
            "strategy_id": ledger.strategy_id,
            "cash_gbp": ledger.cash_gbp,
            "realized_pnl_gbp": ledger.realized_pnl_gbp,
            "unrealized_pnl_gbp": ledger.unrealized_pnl_gbp,
            "reinvestment_factor": ledger.reinvestment_factor,
            "updated_at": ledger.updated_at,
        }
        existing = self._conn.execute(
            strategy_ledgers.select().where(strategy_ledgers.c.strategy_id == ledger.strategy_id)
        ).fetchone()
        if existing is None:
            self._conn.execute(strategy_ledgers.insert().values(**values))
        else:
            self._conn.execute(
                strategy_ledgers.update()
                .where(strategy_ledgers.c.strategy_id == ledger.strategy_id)
                .values(**values)
            )

    def _upsert_position(
        self,
        strategy_id: str,
        instrument_id: str,
        net_qty: Decimal,
        avg_price: Decimal,
        updated_at: datetime,
    ) -> None:
        values = {
            "strategy_id": strategy_id,
            "instrument_id": instrument_id,
            "net_qty": net_qty,
            "avg_price": avg_price,
            "updated_at": updated_at,
        }
        existing = self._conn.execute(
            positions.select().where(
                positions.c.strategy_id == strategy_id,
                positions.c.instrument_id == instrument_id,
            )
        ).fetchone()
        if existing is None:
            self._conn.execute(positions.insert().values(**values))
        else:
            self._conn.execute(
                positions.update()
                .where(
                    positions.c.strategy_id == strategy_id,
                    positions.c.instrument_id == instrument_id,
                )
                .values(**values)
            )


def _apply_fill_to_position(
    old_net_qty: Decimal, old_avg_price: Decimal, signed_qty: Decimal, fill_price: Decimal
) -> tuple[Decimal, Decimal, Decimal]:
    """Returns (new_net_qty, new_avg_price, realized_pnl_delta)."""
    new_net_qty = old_net_qty + signed_qty

    same_direction = old_net_qty == 0 or (old_net_qty > 0) == (signed_qty > 0)
    if same_direction:
        if old_net_qty == 0:
            new_avg_price = fill_price
        else:
            new_avg_price = (
                abs(old_net_qty) * old_avg_price + abs(signed_qty) * fill_price
            ) / abs(new_net_qty)
        return new_net_qty, new_avg_price, Decimal(0)

    sign_old = Decimal(1) if old_net_qty > 0 else Decimal(-1)
    close_qty = min(abs(old_net_qty), abs(signed_qty))
    realized_delta = sign_old * close_qty * (fill_price - old_avg_price)

    if new_net_qty == 0:
        return new_net_qty, fill_price, realized_delta
    if (new_net_qty > 0) == (old_net_qty > 0):
        # partial close, direction unchanged — cost basis of what's left doesn't move
        return new_net_qty, old_avg_price, realized_delta
    # flipped through zero — the leftover is a fresh position opened at the fill price
    return new_net_qty, fill_price, realized_delta


def _row_to_ledger(row: Any) -> StrategyLedger:
    return StrategyLedger(
        strategy_id=row.strategy_id,
        cash_gbp=Decimal(row.cash_gbp),
        realized_pnl_gbp=Decimal(row.realized_pnl_gbp),
        unrealized_pnl_gbp=Decimal(row.unrealized_pnl_gbp),
        reinvestment_factor=Decimal(row.reinvestment_factor),
        updated_at=row.updated_at,
    )


__all__ = ["StrategyLedger", "Portfolio"]
