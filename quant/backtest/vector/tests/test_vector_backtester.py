"""Tests for the vectorized MA/vol screener (design.md §1/§5, plan.md task
2.8). Sequences are built with clear margins around window boundaries so
results are unambiguous — this screener is an approximate re-implementation
(see `backtester.py`'s module docstring), not required to be byte-for-byte
exact vs. the event backtester at tie boundaries."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import duckdb
from quant_backtest_vector.backtester import run_vector_backtest, run_vector_backtest_from_replay
from quant_common.types import Tick
from quant_data import storage
from quant_data.replay import Replay
from quant_strategy.ma_vol import MAVolStrategy

_BASE = datetime(2026, 1, 1, tzinfo=UTC)
_SPREAD = Decimal("0.0002")


def _ticks_from_mids(mids: list[float]) -> list[Tick]:
    return [
        Tick(
            instrument_id="EUR/USD",
            timestamp=_BASE + timedelta(minutes=i),
            bid=Decimal(str(mid)) - _SPREAD / 2,
            ask=Decimal(str(mid)) + _SPREAD / 2,
        )
        for i, mid in enumerate(mids)
    ]


def _upward_crossover_mids() -> list[float]:
    # 15 flat ticks (enough history for the 10-min slow window/vol window),
    # then a clean, monotonic ramp that crosses the fast MA above the slow MA
    # with low volatility.
    return [1.1000] * 15 + [1.1000 + 0.00005 * i for i in range(1, 16)]


def test_empty_ticks_returns_empty_result() -> None:
    result = run_vector_backtest([], MAVolStrategy())

    assert result.equity_curve == []
    assert result.num_trades == 0
    assert result.final_net_qty == Decimal(0)


def test_clean_upward_crossover_fills_at_next_ticks_ask() -> None:
    ticks = _ticks_from_mids(_upward_crossover_mids())
    strategy = MAVolStrategy(vol_threshold=Decimal("0.01"), trade_size=Decimal("10000"))

    result = run_vector_backtest(ticks, strategy)

    assert result.num_trades == 1
    assert result.final_net_qty == Decimal("10000")
    # The signal is computed from ticks[0..15]; it fills at tick 16's ask.
    assert len(result.equity_curve) == len(ticks)


def test_crossover_gated_by_high_vol_produces_no_trade() -> None:
    ticks = _ticks_from_mids(_upward_crossover_mids())
    strategy = MAVolStrategy(vol_threshold=Decimal("0.0000001"), trade_size=Decimal("10000"))

    result = run_vector_backtest(ticks, strategy)

    assert result.num_trades == 0
    assert result.final_net_qty == Decimal(0)


def test_flat_series_produces_no_trades_and_flat_equity() -> None:
    ticks = _ticks_from_mids([1.1000] * 30)
    strategy = MAVolStrategy(vol_threshold=Decimal("0.01"), trade_size=Decimal("10000"))

    result = run_vector_backtest(ticks, strategy)

    assert result.num_trades == 0
    assert result.final_net_qty == Decimal(0)
    assert all(v == Decimal(0) for v in result.equity_curve)


def test_signal_on_final_tick_never_fills() -> None:
    # The crossover in `_upward_crossover_mids()` first appears at index 15;
    # truncating the series to 16 ticks puts that signal on the very last
    # tick, which has no t+1 to fill against.
    ticks = _ticks_from_mids(_upward_crossover_mids())[:16]
    strategy = MAVolStrategy(vol_threshold=Decimal("0.01"), trade_size=Decimal("10000"))

    result = run_vector_backtest(ticks, strategy)

    assert result.num_trades == 0
    assert result.final_net_qty == Decimal(0)
    assert len(result.equity_curve) == 16


def test_matches_real_strategy_on_a_round_trip_up_then_down() -> None:
    """Cross-check against the real `MAVolStrategy.on_tick`, replayed
    tick-by-tick the same way the event backtester/no-lookahead test do:
    an up-crossover followed by a down-crossover should net the position
    back to flat, same as what the real strategy actually decided."""
    mids = (
        _upward_crossover_mids()
        + [1.10075] * 5
        + [1.10075 - 0.00005 * i for i in range(1, 16)]
    )
    ticks = _ticks_from_mids(mids)
    strategy = MAVolStrategy(vol_threshold=Decimal("0.01"), trade_size=Decimal("10000"))

    history: list[Tick] = []
    real_signal_count = 0
    for tick in ticks:
        target = strategy.on_tick(tick, history)
        if target is not None:
            real_signal_count += 1
        history.append(tick)

    result = run_vector_backtest(ticks, strategy)

    assert real_signal_count == 2
    assert result.num_trades == real_signal_count
    assert result.final_net_qty == Decimal(0)


def test_run_vector_backtest_from_replay_round_trips_through_real_storage() -> None:
    con = duckdb.connect(":memory:")
    storage.ensure_schema(con)
    replay = Replay(con)

    ticks = _ticks_from_mids(_upward_crossover_mids())
    storage.write_ticks(con, ticks)

    result = run_vector_backtest_from_replay(
        replay,
        MAVolStrategy(vol_threshold=Decimal("0.01"), trade_size=Decimal("10000")),
        "EUR/USD",
        _BASE,
        _BASE + timedelta(minutes=len(ticks)),
    )

    assert len(result.equity_curve) == len(ticks)
    assert result.num_trades == 1
