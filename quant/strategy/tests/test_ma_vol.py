"""Tests for `MAVolStrategy` (design.md §1, plan.md decisions 2/10)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from quant_common.testing import make_tick
from quant_common.types import Tick
from quant_strategy.ma_vol import MAVolStrategy


def _tick_at(minute: int, price: str) -> Tick:
    return make_tick(
        timestamp=datetime(2026, 1, 1, 0, minute, 0, tzinfo=UTC),
        bid=Decimal(price),
        ask=Decimal(price),
    )


def _flat_history(up_to_minute: int, price: str = "1.00000") -> list[Tick]:
    return [_tick_at(m, price) for m in range(up_to_minute + 1)]


def test_insufficient_history_returns_none() -> None:
    strategy = MAVolStrategy()
    history = [_tick_at(0, "1.00000")]
    tick = _tick_at(1, "1.00000")

    assert strategy.on_tick(tick, history) is None


def test_flat_prices_never_cross_and_return_none() -> None:
    strategy = MAVolStrategy()
    history = _flat_history(13)
    tick = _tick_at(14, "1.00000")

    assert strategy.on_tick(tick, history) is None


def test_upward_crossover_with_low_volatility_triggers_long() -> None:
    strategy = MAVolStrategy(vol_threshold=Decimal("0.1"), trade_size=Decimal("10000"))
    history = _flat_history(14)
    tick = _tick_at(15, "1.01000")

    target = strategy.on_tick(tick, history)

    assert target is not None
    assert target.native_size == Decimal("10000")
    assert target.instrument_id == tick.instrument_id
    assert target.equity_value_gbp == Decimal("10000") * Decimal("1.01000")
    assert target.timestamp == tick.timestamp


def test_downward_crossover_with_low_volatility_triggers_short() -> None:
    strategy = MAVolStrategy(vol_threshold=Decimal("0.1"), trade_size=Decimal("10000"))
    history = _flat_history(14)
    tick = _tick_at(15, "0.99000")

    target = strategy.on_tick(tick, history)

    assert target is not None
    assert target.native_size == Decimal("-10000")
    assert target.equity_value_gbp == Decimal("10000") * Decimal("0.99000")


def test_crossover_gated_by_high_volatility_returns_none() -> None:
    strategy = MAVolStrategy(vol_threshold=Decimal("0"), trade_size=Decimal("10000"))
    history = _flat_history(14)
    tick = _tick_at(15, "1.01000")

    assert strategy.on_tick(tick, history) is None


def test_on_tick_is_pure_function_of_history_up_to_current_tick() -> None:
    """Calling on_tick twice with the same (tick, history) — regardless of
    what a caller might do with unrelated future ticks — must be
    deterministic (design.md §3.1's purity requirement)."""
    strategy = MAVolStrategy(vol_threshold=Decimal("0.1"), trade_size=Decimal("10000"))
    history = _flat_history(14)
    tick = _tick_at(15, "1.01000")

    first = strategy.on_tick(tick, history)
    second = strategy.on_tick(tick, history)

    assert first == second
