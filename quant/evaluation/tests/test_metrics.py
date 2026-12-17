"""Tests for metrics.py (design.md §3.4, plan.md decision 5). Pure in-memory,
no DB/MLflow dependency, built on `quant_common.testing.make_fill` for the
Fill-sequence functions — mirrors `src/` per design.md §4."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from quant_common.testing import make_fill
from quant_evaluation.metrics import (
    cost_stress,
    markouts,
    max_drawdown,
    monte_carlo_block,
    monte_carlo_bootstrap,
    sharpe,
    sortino,
    win_rate,
)


def _t(minute: int) -> datetime:
    return datetime(2026, 1, 1, 0, minute, 0, tzinfo=UTC)


# --- sharpe / sortino -------------------------------------------------------


def test_sharpe_of_varying_positive_returns() -> None:
    returns = [Decimal("0.02"), Decimal("0.01"), Decimal("0.03")]

    assert sharpe(returns) == pytest.approx(2.0)


def test_sharpe_empty_is_zero() -> None:
    assert sharpe([]) == 0.0


def test_sharpe_single_value_is_zero() -> None:
    assert sharpe([Decimal("0.01")]) == 0.0


def test_sharpe_zero_variance_is_zero() -> None:
    assert sharpe([Decimal("0.02"), Decimal("0.02")]) == 0.0


def test_sortino_uses_only_downside_deviation() -> None:
    returns = [Decimal("0.10"), Decimal("-0.02"), Decimal("-0.06"), Decimal("0.02")]

    result = sortino(returns)

    assert result == pytest.approx(0.01 / 0.028284271247461905, rel=1e-6)


def test_sortino_no_downside_is_zero() -> None:
    assert sortino([Decimal("0.01"), Decimal("0.02")]) == 0.0


def test_sortino_single_downside_point_is_zero() -> None:
    assert sortino([Decimal("0.05"), Decimal("-0.01"), Decimal("0.02")]) == 0.0


# --- max_drawdown ------------------------------------------------------------


def test_max_drawdown_peak_to_trough() -> None:
    curve = [Decimal("100"), Decimal("120"), Decimal("90"), Decimal("110")]

    assert max_drawdown(curve) == Decimal("30")


def test_max_drawdown_flat_curve_is_zero() -> None:
    assert max_drawdown([Decimal("100"), Decimal("100"), Decimal("100")]) == Decimal(0)


def test_max_drawdown_empty_is_zero() -> None:
    assert max_drawdown([]) == Decimal(0)


# --- win_rate / markouts / cost_stress ---------------------------------------


def _round_trip_fills() -> list:
    return [
        make_fill(order_id="o1", qty=Decimal("10"), price=Decimal("100"), fill_time=_t(0)),
        make_fill(order_id="o1", qty=Decimal("10"), price=Decimal("110"), fill_time=_t(1)),
        make_fill(order_id="o2", qty=Decimal("10"), price=Decimal("100"), fill_time=_t(2)),
        make_fill(order_id="o2", qty=Decimal("10"), price=Decimal("90"), fill_time=_t(3)),
        make_fill(order_id="o3", qty=Decimal("10"), price=Decimal("95"), fill_time=_t(4)),
    ]


def test_win_rate_pairs_consecutive_fills_and_drops_trailing_odd_fill() -> None:
    trades = _round_trip_fills()

    assert win_rate(trades) == 0.5


def test_win_rate_no_trades_is_zero() -> None:
    assert win_rate([]) == 0.0


def test_markouts_uses_next_fill_at_or_after_horizon() -> None:
    trades = _round_trip_fills()

    result = markouts(trades, [timedelta(minutes=1)])

    assert result[timedelta(minutes=1)] == Decimal("-1.25")


def test_markouts_horizon_with_no_eligible_fills_is_zero() -> None:
    trades = _round_trip_fills()

    result = markouts(trades, [timedelta(minutes=10)])

    assert result[timedelta(minutes=10)] == Decimal(0)


def test_cost_stress_scales_assumed_cost_by_multiplier() -> None:
    trades = _round_trip_fills()
    multipliers = [1.0, 2.0, 3.0]

    result = cost_stress(trades, multipliers)

    assert set(result.keys()) == set(multipliers)
    for m in multipliers:
        metrics = result[m]
        assert metrics.pnl == Decimal("-0.2") * Decimal(str(m))
        assert metrics.max_drawdown == Decimal("100") + Decimal("0.1") * Decimal(str(m))
        assert metrics.win_rate == 0.5
        assert metrics.sortino == 0.0
        assert metrics.markouts is None
        assert metrics.sharpe == pytest.approx(-0.0007071067811865475 * m, rel=1e-6)


def test_cost_stress_no_round_trips_is_degenerate() -> None:
    result = cost_stress([], [1.0])

    metrics = result[1.0]
    assert metrics.pnl == Decimal(0)
    assert metrics.max_drawdown == Decimal(0)
    assert metrics.win_rate == 0.0


# --- monte carlo ---------------------------------------------------------------


def _sample_returns() -> list[Decimal]:
    return [Decimal("0.01"), Decimal("-0.02"), Decimal("0.03"), Decimal("0.00"), Decimal("-0.01")]


def test_monte_carlo_bootstrap_statistical_properties() -> None:
    result = monte_carlo_bootstrap(_sample_returns(), n_runs=200)

    assert len(result.runs) == 200
    assert all(isinstance(r, Decimal) for r in result.runs)
    assert result.percentile_5 <= result.median <= result.percentile_95


def test_monte_carlo_bootstrap_empty_returns_is_degenerate() -> None:
    result = monte_carlo_bootstrap([], n_runs=100)

    assert result.runs == []
    assert result.mean == Decimal(0)


def test_monte_carlo_bootstrap_zero_runs_is_degenerate() -> None:
    result = monte_carlo_bootstrap(_sample_returns(), n_runs=0)

    assert result.runs == []


def test_monte_carlo_block_statistical_properties() -> None:
    result = monte_carlo_block(_sample_returns(), block_size=2, n_runs=200)

    assert len(result.runs) == 200
    assert all(isinstance(r, Decimal) for r in result.runs)
    assert result.percentile_5 <= result.median <= result.percentile_95


def test_monte_carlo_block_size_larger_than_data_is_clamped() -> None:
    result = monte_carlo_block(_sample_returns(), block_size=100, n_runs=50)

    assert len(result.runs) == 50


def test_monte_carlo_block_empty_returns_is_degenerate() -> None:
    result = monte_carlo_block([], block_size=2, n_runs=100)

    assert result.runs == []
