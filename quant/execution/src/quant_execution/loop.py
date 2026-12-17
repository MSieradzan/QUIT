"""Orchestration loop (design.md §1/§5 WP11, plan.md task 3.8): wires
`Strategy -> Portfolio -> Risk -> Broker` into one runnable paper-trading
loop.

Drives one `Strategy` instance end-to-end against a shared `Portfolio`/
`Risk`/`OrderEngine`. Several `OrchestrationLoop`s could share one
`Portfolio`/`Risk`/`OrderEngine`/`Broker` for a multi-strategy setup later,
but building and testing cross-strategy same-tick netting is not part of
this WP's criteria, so it isn't added speculatively. Only `PaperBroker`'s
synchronous-fill behaviour is exercised here — async/IBKR fill timing is
Phase 4/WP19 scope.

**Portfolio-vs-Risk precedence** (design.md §3.3, plan.md decision 7): both
`quant_portfolio.ledger.Portfolio.check_feasibility` and
`quant_risk.engine.Risk.check` explicitly left this as this module's job to
build, not theirs. `precedence` picks which of the two gates is applied
first; the other is applied to its (possibly already-clamped) result.
Default is `design.md` §3.3's "Portfolio then Risk, per plan.md line 82".

**Halt/resume surfaces with no halt-specific code here**: `Risk.check`
already zeroes the target when `Risk.is_halted()` is true (an open
`risk_events` row, written either by an automatic drawdown breach inside
`Risk.check` itself, or by a manual `quant control halt` — WP18, not built
yet — inserting the same row shape). A zeroed result after the risk stage
is handled exactly like any other shrink-to-zero: a `REJECTED`
`ExecutionResult` fed back to the strategy, no order sent to the broker.

**Persisting orders/fills during paper trading is this WP's job** (WP8's
and WP9's own `PROGRESS.md` entries say so — neither `OrderEngine` nor
`Portfolio` touches Postgres on its own behalf for this). An `orders` row
is written before `order_engine.submit([order])` is called, because
`Portfolio.record_fill` looks the order up by `fill.order_id` and needs it
to already exist.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from quant_common.enums import OrderStatus, Side
from quant_common.schema import fills as fills_table
from quant_common.schema import orders as orders_table
from quant_common.types import ExecutionResult, Fill, Order, TargetPosition, Tick
from quant_portfolio.ledger import Portfolio
from quant_risk.engine import Risk
from quant_strategy.base import Strategy
from sqlalchemy.engine import Connection

from quant_execution.order_engine import OrderEngine

Precedence = Literal["portfolio_first", "risk_first"]
_Gate = Callable[[str, TargetPosition], TargetPosition]


class OrchestrationLoop:
    def __init__(
        self,
        conn: Connection,
        strategy: Strategy,
        portfolio: Portfolio,
        risk: Risk,
        order_engine: OrderEngine,
        precedence: Precedence = "portfolio_first",
    ) -> None:
        self._conn = conn
        self._strategy = strategy
        self._portfolio = portfolio
        self._risk = risk
        self._order_engine = order_engine
        self._precedence = precedence

    def run(self, ticks: Sequence[Tick]) -> list[ExecutionResult]:
        """Iterates `ticks` in order, building `history` incrementally —
        `history` is every tick strictly before the current one, matching
        `Strategy.on_tick`'s contract and the event backtester's (WP4) own
        history-building convention — and calling `process_tick` for each."""
        history: list[Tick] = []
        results: list[ExecutionResult] = []
        for tick in ticks:
            result = self.process_tick(tick, history)
            if result is not None:
                results.append(result)
            history.append(tick)
        return results

    def process_tick(self, tick: Tick, history: Sequence[Tick]) -> ExecutionResult | None:
        requested = self._strategy.on_tick(tick, history)
        if requested is None:
            return None

        stage1_name, stage1_fn, stage2_name, stage2_fn = self._gates()
        step1 = stage1_fn(requested.strategy_id, requested)
        final = stage2_fn(requested.strategy_id, step1)

        if final.native_size == 0:
            blocking_stage = stage1_name if step1.native_size == 0 else stage2_name
            return self._reject(requested, blocking_stage)

        return self._place_and_record(final)

    def _gates(self) -> tuple[str, _Gate, str, _Gate]:
        if self._precedence == "portfolio_first":
            return (
                "portfolio",
                self._portfolio.check_feasibility,
                "risk",
                self._risk.check,
            )
        return ("risk", self._risk.check, "portfolio", self._portfolio.check_feasibility)

    def _reject(self, requested: TargetPosition, blocking_stage: str) -> ExecutionResult:
        order_id = str(uuid.uuid4())
        now = datetime.now(UTC)
        side = Side.BUY if requested.native_size >= 0 else Side.SELL
        self._conn.execute(
            orders_table.insert().values(
                order_id=order_id,
                strategy_id=requested.strategy_id,
                instrument_id=requested.instrument_id,
                side=side.value,
                requested_qty=abs(requested.native_size),
                status=OrderStatus.REJECTED.value,
                broker_order_id=None,
                created_at=now,
                updated_at=now,
            )
        )
        result = ExecutionResult(
            order_id=order_id,
            status=OrderStatus.REJECTED,
            filled_qty=Decimal(0),
            avg_fill_price=None,
            rejection_reason=f"shrunk to zero by the {blocking_stage} pre-trade check",
        )
        self._strategy.on_execution_result(result)
        return result

    def _place_and_record(self, target: TargetPosition) -> ExecutionResult:
        now = datetime.now(UTC)
        order = Order(
            order_id=str(uuid.uuid4()),
            strategy_id=target.strategy_id,
            instrument_id=target.instrument_id,
            side=Side.BUY if target.native_size > 0 else Side.SELL,
            requested_qty=abs(target.native_size),
            status=OrderStatus.PENDING,
            broker_order_id=None,
            created_at=now,
            updated_at=now,
        )
        self._conn.execute(
            orders_table.insert().values(
                order_id=order.order_id,
                strategy_id=order.strategy_id,
                instrument_id=order.instrument_id,
                side=order.side.value,
                requested_qty=order.requested_qty,
                status=order.status.value,
                broker_order_id=order.broker_order_id,
                created_at=order.created_at,
                updated_at=order.updated_at,
            )
        )

        self._order_engine.submit([order])

        self._conn.execute(
            orders_table.update()
            .where(orders_table.c.order_id == order.order_id)
            .values(
                status=order.status.value,
                broker_order_id=order.broker_order_id,
                updated_at=order.updated_at,
            )
        )

        fills = self._order_engine.get_fills(order.order_id)
        for fill in fills:
            self._conn.execute(
                fills_table.insert().values(
                    fill_id=fill.fill_id,
                    order_id=fill.order_id,
                    broker_fill_id=None,
                    qty=fill.qty,
                    price=fill.price,
                    fill_time=fill.fill_time,
                )
            )
            self._portfolio.record_fill(fill)

        return self._build_result(order, fills)

    def _build_result(self, order: Order, fills: list[Fill]) -> ExecutionResult:
        filled_qty = sum((fill.qty for fill in fills), Decimal(0))
        avg_fill_price: Decimal | None
        if fills:
            avg_fill_price = (
                sum((fill.qty * fill.price for fill in fills), Decimal(0)) / filled_qty
            )
        else:
            avg_fill_price = None

        result = ExecutionResult(
            order_id=order.order_id,
            status=order.status,
            filled_qty=filled_qty,
            avg_fill_price=avg_fill_price,
            rejection_reason=None,
        )
        self._strategy.on_execution_result(result)
        return result


__all__ = ["OrchestrationLoop"]
