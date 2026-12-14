"""Tests for the event backtester's fill model and feedback loop
(design.md §1/§4, plan.md task 2.7)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import ClassVar

import duckdb
from quant_backtest_event.backtester import run_backtest, run_backtest_from_replay
from quant_common.enums import OrderStatus
from quant_common.types import ExecutionResult, TargetPosition, Tick
from quant_data import storage
from quant_data.replay import Replay
from quant_strategy.base import Strategy
from quant_strategy.ma_vol import MAVolStrategy


def _tick_at(minute: int, bid: str, ask: str) -> Tick:
    return Tick(
        instrument_id="EUR/USD",
        timestamp=datetime(2026, 1, 1, 0, minute, 0, tzinfo=UTC),
        bid=Decimal(bid),
        ask=Decimal(ask),
    )


class _BuyOnFirstTickStrategy(Strategy):
    """Decides BUY exactly once, on the very first tick it sees, then never
    again — deterministic, independent of `MAVolStrategy`'s own signal
    logic, so the fill/feedback mechanics are tested in isolation."""

    id: ClassVar[str] = "BUY_ONCE_TEST"
    version: ClassVar[str] = "0.0.1"
    required_lookback: ClassVar[timedelta] = timedelta(0)

    def __init__(self) -> None:
        self.decided = False
        self.execution_results: list[ExecutionResult] = []

    def on_tick(self, tick: Tick, history: Sequence[Tick]) -> TargetPosition | None:
        if self.decided:
            return None
        self.decided = True
        return TargetPosition(
            strategy_id=self.id,
            instrument_id=tick.instrument_id,
            native_size=Decimal("10000"),
            equity_value_gbp=Decimal("10000") * tick.ask,
            timestamp=tick.timestamp,
        )

    def on_execution_result(self, result: ExecutionResult) -> None:
        self.execution_results.append(result)


class _SellOnFirstTickStrategy(_BuyOnFirstTickStrategy):
    id: ClassVar[str] = "SELL_ONCE_TEST"

    def on_tick(self, tick: Tick, history: Sequence[Tick]) -> TargetPosition | None:
        target = super().on_tick(tick, history)
        if target is None:
            return None
        return TargetPosition(
            strategy_id=target.strategy_id,
            instrument_id=target.instrument_id,
            native_size=-target.native_size,
            equity_value_gbp=target.equity_value_gbp,
            timestamp=target.timestamp,
        )


def test_buy_decision_fills_at_next_ticks_ask() -> None:
    strategy = _BuyOnFirstTickStrategy()
    ticks = [
        _tick_at(0, "1.10000", "1.10010"),
        _tick_at(1, "1.10100", "1.10120"),
        _tick_at(2, "1.10200", "1.10220"),
    ]

    result = run_backtest(strategy, ticks)

    assert len(result.fills) == 1
    assert result.fills[0].price == Decimal("1.10120")
    assert result.fills[0].fill_time == ticks[1].timestamp
    assert result.orders[0].status == OrderStatus.FILLED


def test_sell_decision_fills_at_next_ticks_bid() -> None:
    strategy = _SellOnFirstTickStrategy()
    ticks = [
        _tick_at(0, "1.10000", "1.10010"),
        _tick_at(1, "1.10100", "1.10120"),
    ]

    result = run_backtest(strategy, ticks)

    assert len(result.fills) == 1
    assert result.fills[0].price == Decimal("1.10100")


def test_on_execution_result_called_before_next_on_tick_with_fill_details() -> None:
    strategy = _BuyOnFirstTickStrategy()
    ticks = [
        _tick_at(0, "1.10000", "1.10010"),
        _tick_at(1, "1.10100", "1.10120"),
        _tick_at(2, "1.10200", "1.10220"),
    ]

    run_backtest(strategy, ticks)

    assert len(strategy.execution_results) == 1
    result = strategy.execution_results[0]
    assert result.status == OrderStatus.FILLED
    assert result.filled_qty == Decimal("10000")
    assert result.avg_fill_price == Decimal("1.10120")
    assert result.rejection_reason is None


def test_decision_on_last_tick_stays_unfilled() -> None:
    strategy = _BuyOnFirstTickStrategy()
    ticks = [_tick_at(0, "1.10000", "1.10010")]

    result = run_backtest(strategy, ticks)

    assert result.fills == []
    assert len(result.orders) == 1
    assert result.orders[0].status == OrderStatus.PENDING


def test_equity_curve_has_one_entry_per_tick_and_marks_to_market() -> None:
    strategy = _BuyOnFirstTickStrategy()
    ticks = [
        _tick_at(0, "1.10000", "1.10010"),
        _tick_at(1, "1.10100", "1.10120"),
        _tick_at(2, "1.10200", "1.10220"),
    ]

    result = run_backtest(strategy, ticks)

    assert len(result.equity_curve) == len(ticks)
    assert result.equity_curve[0] == Decimal(0)
    fill_price = Decimal("1.10120")
    mid_at_2 = (ticks[2].bid + ticks[2].ask) / 2
    expected_pnl_at_2 = Decimal("10000") * (mid_at_2 - fill_price)
    assert result.equity_curve[2] == expected_pnl_at_2
    assert result.final_net_qty == Decimal("10000")


def test_no_decisions_yields_flat_equity_curve() -> None:
    class _NeverTradeStrategy(_BuyOnFirstTickStrategy):
        def on_tick(self, tick: Tick, history: Sequence[Tick]) -> TargetPosition | None:
            return None

    ticks = [_tick_at(0, "1.10000", "1.10010"), _tick_at(1, "1.10100", "1.10120")]

    result = run_backtest(_NeverTradeStrategy(), ticks)

    assert result.orders == []
    assert result.fills == []
    assert result.equity_curve == [Decimal(0), Decimal(0)]
    assert result.final_net_qty == Decimal(0)


def test_run_backtest_from_replay_round_trips_through_real_storage(tmp_path: object) -> None:
    con = duckdb.connect(":memory:")
    storage.ensure_schema(con)
    replay = Replay(con)

    base = datetime(2026, 1, 1, tzinfo=UTC)
    ticks = [
        Tick(
            instrument_id="EUR/USD",
            timestamp=base + timedelta(minutes=i),
            bid=Decimal("1.10000") + Decimal(i) * Decimal("0.00050"),
            ask=Decimal("1.10010") + Decimal(i) * Decimal("0.00050"),
        )
        for i in range(20)
    ]
    storage.write_ticks(con, ticks)

    result = run_backtest_from_replay(
        replay,
        MAVolStrategy(),
        "EUR/USD",
        base,
        base + timedelta(minutes=20),
    )

    assert len(result.equity_curve) == 20
