"""Hyperparameter sweep harness (design.md §1, plan.md tasks 2.12-2.13): grid
sweep plus walk-forward mode over the event backtester, logging every run to
MLflow via `quant_reporting.mlflow_sink.log_backtest_report` — the one MLflow
integration point, reused here rather than re-implemented.

Built on `quant_backtest_event.backtester.run_backtest`, not the vector
backtester: `run_backtest` is generic over any `Strategy` subclass, whereas
the vector backtester is `MAVolStrategy`-specific and explicitly documents
itself as an approximate screener, not the trusted path (plan.md task 2.12
leaves the choice as "either"). Callers pass a `strategy_factory` rather
than this module hardcoding a concrete strategy, so `quant_research` has no
dependency on `quant_strategy` at all.

**Flagged assumption** (same "frozen signature doesn't pin every input"
situation `quant_evaluation.metrics`/`quant_reporting.mlflow_sink` already
documented for themselves): `quant_evaluation.metrics.sharpe`/`sortino` take
`returns: Sequence[Decimal]` with no pinned granularity or horizon. The only
return series available at this layer is `BacktestResult.equity_curve`
(mark-to-market PnL, one entry per tick), so this module feeds them its
tick-to-tick deltas. `pnl` is the curve's final value; `max_drawdown` is
computed over the curve itself; `win_rate` is computed over the backtest's
`fills`.

**Flagged assumption — walk-forward selection metric**: plan.md task 2.13
("rolling tune/test windows") doesn't pin how a fold's winning candidate is
chosen. This module tunes on train-window Sharpe (already a computed field,
and the standard walk-forward tuning criterion) and re-runs only the winner
on the held-out test window, logging one MLflow run per fold.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

import mlflow
from quant_backtest_event.backtester import BacktestResult, run_backtest
from quant_common.types import Tick
from quant_evaluation.metrics import Metrics, max_drawdown, sharpe, sortino, win_rate
from quant_reporting.mlflow_sink import log_backtest_report
from quant_strategy.base import Strategy


@dataclass(frozen=True)
class SweepResult:
    params: dict[str, Decimal]
    metrics: Metrics
    run_id: str


def _param_combinations(param_grid: Mapping[str, Sequence[Decimal]]) -> list[dict[str, Decimal]]:
    keys = list(param_grid.keys())
    value_lists = [param_grid[key] for key in keys]
    return [dict(zip(keys, combo, strict=True)) for combo in itertools.product(*value_lists)]


def _metrics_from_backtest(result: BacktestResult) -> Metrics:
    curve = result.equity_curve
    pnl = curve[-1] if curve else Decimal(0)
    returns = [curve[i] - curve[i - 1] for i in range(1, len(curve))]
    return Metrics(
        pnl=pnl,
        sharpe=sharpe(returns),
        sortino=sortino(returns),
        max_drawdown=max_drawdown(curve),
        win_rate=win_rate(result.fills),
    )


def _log_run(
    experiment_name: str,
    params: Mapping[str, Decimal],
    metrics: Metrics,
    result: BacktestResult,
    tags: Mapping[str, str] | None = None,
) -> str:
    mlflow.set_experiment(experiment_name)
    with mlflow.start_run(tags=dict(tags) if tags else None) as run:
        mlflow.log_params({key: str(value) for key, value in params.items()})
        mlflow.log_metric("pnl", float(metrics.pnl))
        mlflow.log_metric("sharpe", metrics.sharpe)
        mlflow.log_metric("sortino", metrics.sortino)
        mlflow.log_metric("max_drawdown", float(metrics.max_drawdown))
        mlflow.log_metric("win_rate", metrics.win_rate)
        run_id = str(run.info.run_id)
        log_backtest_report(run_id, metrics, result.fills)
    return run_id


def run_grid_sweep(
    strategy_factory: Callable[..., Strategy],
    param_grid: Mapping[str, Sequence[Decimal]],
    ticks: Sequence[Tick],
    experiment_name: str = "sweep",
) -> list[SweepResult]:
    """Runs every combination in `param_grid` through `run_backtest`, logging
    one MLflow run per combination via `log_backtest_report`."""
    results: list[SweepResult] = []
    for params in _param_combinations(param_grid):
        strategy = strategy_factory(**params)
        result = run_backtest(strategy, ticks)
        metrics = _metrics_from_backtest(result)
        run_id = _log_run(experiment_name, params, metrics, result)
        results.append(SweepResult(params=params, metrics=metrics, run_id=run_id))
    return results


def _slice_ticks(ticks: Sequence[Tick], start: datetime, end: datetime) -> list[Tick]:
    return [tick for tick in ticks if start <= tick.timestamp < end]


def run_walk_forward_sweep(
    strategy_factory: Callable[..., Strategy],
    param_grid: Mapping[str, Sequence[Decimal]],
    ticks: Sequence[Tick],
    train_window: timedelta,
    test_window: timedelta,
    step: timedelta,
    experiment_name: str = "sweep-walk-forward",
) -> list[SweepResult]:
    """Rolling tune/test walk-forward mode (plan.md task 2.13). Per fold: runs
    the full grid on the train slice, picks the highest-Sharpe candidate, then
    re-runs only that candidate on the held-out test slice and logs one
    MLflow run for it, tagged with the fold's window boundaries."""
    if not ticks:
        return []

    results: list[SweepResult] = []
    fold_start = ticks[0].timestamp
    series_end = ticks[-1].timestamp

    while fold_start + train_window + test_window <= series_end:
        train_start = fold_start
        train_end = train_start + train_window
        test_end = train_end + test_window

        train_ticks = _slice_ticks(ticks, train_start, train_end)
        test_ticks = _slice_ticks(ticks, train_end, test_end)

        best_params: dict[str, Decimal] | None = None
        best_sharpe: float | None = None
        for params in _param_combinations(param_grid):
            train_result = run_backtest(strategy_factory(**params), train_ticks)
            train_metrics = _metrics_from_backtest(train_result)
            if best_sharpe is None or train_metrics.sharpe > best_sharpe:
                best_sharpe = train_metrics.sharpe
                best_params = params

        assert best_params is not None  # _param_combinations always yields >=1 combo

        test_result = run_backtest(strategy_factory(**best_params), test_ticks)
        test_metrics = _metrics_from_backtest(test_result)
        tags = {
            "train_start": train_start.isoformat(),
            "train_end": train_end.isoformat(),
            "test_start": train_end.isoformat(),
            "test_end": test_end.isoformat(),
        }
        run_id = _log_run(experiment_name, best_params, test_metrics, test_result, tags=tags)
        results.append(SweepResult(params=best_params, metrics=test_metrics, run_id=run_id))

        fold_start += step

    return results


__all__ = ["SweepResult", "run_grid_sweep", "run_walk_forward_sweep"]
