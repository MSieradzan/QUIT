"""Event backtester (design.md §1/§4, plan.md task 2.7): steps tick-by-tick,
calls the real `Strategy` unmodified, simple fill model (next-tick price,
fixed spread). This is the trusted backtester — the only one that runs the
same `Strategy` class used in paper/live trading (plan.md decision 4).

No `Broker`/`Portfolio`/`Risk` involved here (those land with WP8/WP9/WP10
and get wired together in WP11's orchestration loop) — this is the simpler,
self-contained fill simulation plan.md task 2.7 asks for.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from quant_common.enums import OrderStatus, Side
from quant_common.types import ExecutionResult, Fill, Order, Tick
from quant_data.replay import Replay
from quant_strategy.base import Strategy


@dataclass(frozen=True)
class BacktestResult:
    orders: list[Order]
    fills: list[Fill]
    equity_curve: list[Decimal]  # one entry per tick: mark-to-market PnL, starting at 0
    final_net_qty: Decimal


def run_backtest(strategy: Strategy, ticks: Sequence[Tick]) -> BacktestResult:
    """Pure, DB-free core loop. A decision made on tick *T* fills at tick
    *T+1*'s price — the ask if buying, the bid if selling (the bid/ask
    spread already on `Tick` is the "fixed spread" fill model; no extra
    spread parameter is needed). A decision made on the final tick has no
    *T+1* to fill against and is left in the result as an unfilled, still
    `PENDING` order."""
    history: list[Tick] = []
    orders: list[Order] = []
    fills: list[Fill] = []
    equity_curve: list[Decimal] = []

    pending_order: Order | None = None
    pending_signed_qty: Decimal = Decimal(0)

    cash = Decimal(0)
    net_qty = Decimal(0)

    for tick in ticks:
        if pending_order is not None:
            fill_price = tick.ask if pending_order.side is Side.BUY else tick.bid
            fill = Fill(
                fill_id=str(uuid4()),
                order_id=pending_order.order_id,
                qty=pending_order.requested_qty,
                price=fill_price,
                fill_time=tick.timestamp,
            )
            fills.append(fill)
            pending_order.status = OrderStatus.FILLED
            pending_order.updated_at = tick.timestamp

            cash -= pending_signed_qty * fill_price
            net_qty += pending_signed_qty

            strategy.on_execution_result(
                ExecutionResult(
                    order_id=pending_order.order_id,
                    status=OrderStatus.FILLED,
                    filled_qty=pending_order.requested_qty,
                    avg_fill_price=fill_price,
                    rejection_reason=None,
                )
            )
            pending_order = None
            pending_signed_qty = Decimal(0)

        target = strategy.on_tick(tick, history)
        if target is not None:
            pending_signed_qty = target.native_size
            pending_order = Order(
                order_id=str(uuid4()),
                strategy_id=strategy.id,
                instrument_id=target.instrument_id,
                side=Side.BUY if target.native_size > 0 else Side.SELL,
                requested_qty=abs(target.native_size),
                status=OrderStatus.PENDING,
                broker_order_id=None,
                created_at=tick.timestamp,
                updated_at=tick.timestamp,
            )
            orders.append(pending_order)

        history.append(tick)
        mid_price = (tick.bid + tick.ask) / 2
        equity_curve.append(cash + net_qty * mid_price)

    return BacktestResult(
        orders=orders, fills=fills, equity_curve=equity_curve, final_net_qty=net_qty
    )


def run_backtest_from_replay(
    replay: Replay,
    strategy: Strategy,
    instrument_id: str,
    start: datetime,
    end: datetime,
) -> BacktestResult:
    """Thin wrapper over WP1's frozen `Replay.get_ticks` interface."""
    ticks = replay.get_ticks(instrument_id, start, end)
    return run_backtest(strategy, ticks)


__all__ = ["BacktestResult", "run_backtest", "run_backtest_from_replay"]
