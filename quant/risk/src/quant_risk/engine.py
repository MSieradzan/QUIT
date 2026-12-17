"""Account-level pre-trade risk check and halt mechanism (design.md §3.3, plan.md task 3.6/3.7).

**Scope, confirmed with the user before implementation** (design.md §3.3 only mentions
"account-level exposure"; plan.md task 3.6 says "global exposure/drawdown limits" — both):
`Risk.check` enforces a gross-exposure cap (scale down only, never up) and a drawdown-based
auto-halt, same as `quant_portfolio.ledger.Portfolio.check_feasibility`'s clamp-only shape but
against the whole account rather than one strategy's pot.

**Drawdown basis, confirmed with the user**: drawdown-from-initial-capital, not a persisted
peak/high-water-mark — design.md's schema (frozen, §2.2) has no column for a peak, and this WP
isn't adding one. `total_initial = sum(cash_gbp - realized_pnl_gbp)` and
`total_current = sum(cash_gbp + unrealized_pnl_gbp)` across every `strategy_ledgers` row give
both figures from state that already exists.

**Auto-halt mechanism, confirmed with the user**: on a breach, `check()` itself inserts a
`risk_events` row (`scope="global"`, `cleared_at=NULL`) — the same mechanism a manual halt
(WP18's future `quant control halt`, design.md §3.8) uses, so automatic and manual halts are
read back identically by `is_halted()`, by construction rather than by two implementations.
Idempotent: a second breach while already halted does not insert a second row.

**Explicit non-goal**: the Portfolio-vs-Risk precedence config (design.md §3.3, plan.md
decision 7) lives in `execution/loop.py` (WP11), not here. `check()` makes no assumption about
whether `Portfolio.check_feasibility` has already run on this `target_position` — it is a
pure, self-contained scale-down over whatever it is handed, which is what leaves room for a
precedence config later without touching this file.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

from quant_common.schema import positions, risk_events, strategy_ledgers
from quant_common.types import TargetPosition
from sqlalchemy import select
from sqlalchemy.engine import Connection

_ZERO = Decimal(0)


class Risk:
    def __init__(
        self,
        conn: Connection,
        max_gross_exposure_gbp: Decimal,
        max_drawdown_pct: Decimal,
    ) -> None:
        self._conn = conn
        self._max_gross_exposure_gbp = max_gross_exposure_gbp
        self._max_drawdown_pct = max_drawdown_pct

    def check(self, strategy_id: str, target_position: TargetPosition) -> TargetPosition:
        """Scales `target_position` down against account-level exposure and drawdown.
        Never scales up (design.md §3.3, plan.md line 80)."""
        if self.is_halted():
            return _scale(target_position, _ZERO)

        clamped = self._clamp_exposure(target_position)

        if self._drawdown_breached():
            self._open_risk_event(reason="drawdown_breach")
            return _scale(clamped, _ZERO)

        return clamped

    def is_halted(self) -> bool:
        row = self._conn.execute(
            select(risk_events.c.id)
            .where(risk_events.c.scope == "global")
            .where(risk_events.c.cleared_at.is_(None))
            .limit(1)
        ).fetchone()
        return row is not None

    def _clamp_exposure(self, target_position: TargetPosition) -> TargetPosition:
        existing_exposure = self._conn.execute(
            select(positions.c.net_qty, positions.c.avg_price)
        ).fetchall()
        total_existing = sum(
            (abs(Decimal(row.net_qty) * Decimal(row.avg_price)) for row in existing_exposure),
            start=_ZERO,
        )

        requested = abs(target_position.equity_value_gbp)
        if requested == 0:
            return target_position

        headroom = max(self._max_gross_exposure_gbp - total_existing, _ZERO)
        if requested <= headroom:
            return target_position

        scale = headroom / requested
        return _scale(target_position, scale)

    def _drawdown_breached(self) -> bool:
        ledgers = self._conn.execute(
            select(
                strategy_ledgers.c.cash_gbp,
                strategy_ledgers.c.realized_pnl_gbp,
                strategy_ledgers.c.unrealized_pnl_gbp,
            )
        ).fetchall()
        if not ledgers:
            return False

        total_initial = sum(
            (Decimal(row.cash_gbp) - Decimal(row.realized_pnl_gbp) for row in ledgers),
            start=_ZERO,
        )
        total_current = sum(
            (Decimal(row.cash_gbp) + Decimal(row.unrealized_pnl_gbp) for row in ledgers),
            start=_ZERO,
        )
        if total_initial <= 0:
            return False

        drawdown_pct = max((total_initial - total_current) / total_initial, _ZERO)
        return drawdown_pct >= self._max_drawdown_pct

    def _open_risk_event(self, reason: str) -> None:
        self._conn.execute(
            risk_events.insert().values(
                id=str(uuid.uuid4()),
                scope="global",
                reason=reason,
                action="halt_new_orders",
                triggered_at=datetime.now(UTC),
                cleared_at=None,
            )
        )


def _scale(target_position: TargetPosition, scale: Decimal) -> TargetPosition:
    return replace(
        target_position,
        native_size=target_position.native_size * scale,
        equity_value_gbp=target_position.equity_value_gbp * scale,
    )


__all__ = ["Risk"]
