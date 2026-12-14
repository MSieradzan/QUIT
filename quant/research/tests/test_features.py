"""Pure-function tests for features.py (design.md §1, plan.md task 2.4),
entirely over synthetic ticks via `quant_common.testing.make_tick` — no
dependency on `quant_data`."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from quant_common.testing import make_tick
from quant_research.features import mid_price, rolling_moving_average, rolling_volatility


def _tick_at(minute: int, bid: str, ask: str):
    return make_tick(
        timestamp=datetime(2026, 1, 1, 0, minute, 0, tzinfo=UTC),
        bid=Decimal(bid),
        ask=Decimal(ask),
    )


def test_mid_price_is_bid_ask_average() -> None:
    tick = make_tick(bid=Decimal("1.10000"), ask=Decimal("1.10010"))

    assert mid_price(tick) == Decimal("1.10005")


def test_rolling_moving_average_returns_none_for_empty_history() -> None:
    assert rolling_moving_average([], timedelta(minutes=5)) is None


def test_rolling_moving_average_averages_mid_prices_in_window() -> None:
    ticks = [
        _tick_at(0, "1.0", "1.0"),
        _tick_at(1, "2.0", "2.0"),
        _tick_at(2, "3.0", "3.0"),
    ]

    result = rolling_moving_average(ticks, timedelta(minutes=5))

    assert result == Decimal("2.0")


def test_rolling_moving_average_excludes_ticks_outside_the_window() -> None:
    ticks = [
        _tick_at(0, "100.0", "100.0"),  # 3 minutes before the last tick: excluded
        _tick_at(2, "2.0", "2.0"),
        _tick_at(3, "4.0", "4.0"),
    ]

    result = rolling_moving_average(ticks, timedelta(minutes=2))

    assert result == Decimal("3.0")


def test_rolling_moving_average_single_tick_equals_its_own_mid_price() -> None:
    ticks = [_tick_at(0, "1.5", "1.5")]

    assert rolling_moving_average(ticks, timedelta(minutes=5)) == Decimal("1.5")


def test_rolling_volatility_returns_none_below_two_returns() -> None:
    assert rolling_volatility([], timedelta(minutes=5)) is None
    assert rolling_volatility([_tick_at(0, "1.0", "1.0")], timedelta(minutes=5)) is None
    assert (
        rolling_volatility(
            [_tick_at(0, "1.0", "1.0"), _tick_at(1, "2.0", "2.0")], timedelta(minutes=5)
        )
        is None
    )


def test_rolling_volatility_matches_hand_computed_sample_stdev() -> None:
    # Mid prices 1, 2, 4 -> returns [1.0, 1.0] (100% each step) -> stdev 0.
    ticks = [
        _tick_at(0, "1.0", "1.0"),
        _tick_at(1, "2.0", "2.0"),
        _tick_at(2, "4.0", "4.0"),
    ]

    result = rolling_volatility(ticks, timedelta(minutes=5))

    assert result == Decimal("0")


def test_rolling_volatility_is_nonzero_when_returns_actually_disperse() -> None:
    # Mid prices 1, 2, 2 -> returns [1.0, 0.0] -> nonzero sample stdev.
    ticks = [
        _tick_at(0, "1.0", "1.0"),
        _tick_at(1, "2.0", "2.0"),
        _tick_at(2, "2.0", "2.0"),
    ]

    result = rolling_volatility(ticks, timedelta(minutes=5))

    assert result is not None
    assert result > Decimal("0")


def test_rolling_volatility_excludes_ticks_outside_the_window() -> None:
    inside = [
        _tick_at(8, "1.0", "1.0"),
        _tick_at(9, "2.0", "2.0"),
        _tick_at(10, "4.0", "4.0"),
    ]
    stale_outlier = _tick_at(0, "999.0", "999.0")

    result = rolling_volatility([stale_outlier, *inside], timedelta(minutes=2))

    assert result == rolling_volatility(inside, timedelta(minutes=2))
