from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import ClassVar

import pytest
from mlflow.tracking import MlflowClient
from quant_common.testing import make_tick
from quant_common.types import TargetPosition, Tick
from quant_evaluation.metrics import Metrics
from quant_research.sweep import run_grid_sweep, run_walk_forward_sweep
from quant_strategy.base import Strategy


@pytest.fixture(autouse=True)
def _allow_mlflow_file_store(
    mlflow_tracking_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """This installed mlflow version puts the file-store backend into
    "maintenance mode" by default (see quant/reporting/tests/test_mlflow_sink.py's
    same workaround) — a runtime opt-out of that version's own behaviour, not a
    design.md requirement, scoped to this test module only."""
    monkeypatch.setenv("MLFLOW_ALLOW_FILE_STORE", "true")


class _BuyOnceStrategy(Strategy):
    """Test-local double: buys once, on the first tick it ever sees (i.e.
    when `history` is empty), then never trades again. `flip` controls
    direction so a grid/walk-forward test can tune toward the obviously
    better side of a trending price series without needing a real
    strategy's MA/vol logic."""

    id: ClassVar[str] = "TEST_BUY_ONCE"
    version: ClassVar[str] = "1.0.0"
    required_lookback: ClassVar[timedelta] = timedelta(0)

    def __init__(self, trade_size: Decimal, flip: Decimal = Decimal(1)) -> None:
        self.trade_size = trade_size
        self.flip = flip

    def on_tick(self, tick: Tick, history: Sequence[Tick]) -> TargetPosition | None:
        if history:
            return None
        signed_size = self.flip * self.trade_size
        target = TargetPosition(
            strategy_id=self.id,
            instrument_id=tick.instrument_id,
            native_size=signed_size,
            equity_value_gbp=abs(signed_size) * tick.ask,
            timestamp=tick.timestamp,
        )
        self.log_decision(tick, target, "test buy-once")
        return target


def _make_rising_ticks(
    n: int,
    start: datetime | None = None,
    step: timedelta = timedelta(minutes=1),
) -> list[Tick]:
    base = start if start is not None else datetime(2024, 1, 1, tzinfo=UTC)
    ticks = []
    for i in range(n):
        price = Decimal("1.00000") + Decimal(i) * Decimal("0.00100")
        ticks.append(
            make_tick(
                timestamp=base + i * step,
                bid=price,
                ask=price + Decimal("0.00010"),
            )
        )
    return ticks


def test_run_grid_sweep_produces_one_result_per_combination(mlflow_tracking_uri: str) -> None:
    ticks = _make_rising_ticks(n=5)
    param_grid = {"trade_size": [Decimal(10), Decimal(20)], "flip": [Decimal(1), Decimal(-1)]}

    results = run_grid_sweep(_BuyOnceStrategy, param_grid, ticks, experiment_name="test-grid")

    assert len(results) == 4
    seen = {tuple(sorted(r.params.items())) for r in results}
    assert len(seen) == 4
    for result in results:
        assert isinstance(result.metrics, Metrics)
        assert result.run_id


def test_run_grid_sweep_logs_params_metrics_and_artifacts(mlflow_tracking_uri: str) -> None:
    ticks = _make_rising_ticks(n=5)
    param_grid = {"trade_size": [Decimal(10)], "flip": [Decimal(1)]}

    results = run_grid_sweep(
        _BuyOnceStrategy, param_grid, ticks, experiment_name="test-grid-single"
    )

    assert len(results) == 1
    result = results[0]
    assert result.params == {"trade_size": Decimal(10), "flip": Decimal(1)}

    client = MlflowClient()
    run = client.get_run(result.run_id)
    assert run.data.params["trade_size"] == "10"
    assert run.data.params["flip"] == "1"
    assert run.data.metrics["pnl"] == float(result.metrics.pnl)
    assert run.data.metrics["win_rate"] == result.metrics.win_rate

    artifact_paths = {artifact.path for artifact in client.list_artifacts(result.run_id)}
    assert artifact_paths == {"equity_curve.html", "tear_sheet.html"}


def test_run_grid_sweep_handles_empty_ticks(mlflow_tracking_uri: str) -> None:
    param_grid = {"trade_size": [Decimal(5)], "flip": [Decimal(1)]}

    results = run_grid_sweep(_BuyOnceStrategy, param_grid, [], experiment_name="test-empty")

    assert len(results) == 1
    assert results[0].metrics.pnl == Decimal(0)
    assert results[0].metrics.win_rate == 0.0
    assert results[0].metrics.max_drawdown == Decimal(0)


def test_run_walk_forward_sweep_picks_better_candidate_and_folds_correctly(
    mlflow_tracking_uri: str,
) -> None:
    ticks = _make_rising_ticks(n=31)
    param_grid = {"trade_size": [Decimal(10)], "flip": [Decimal(1), Decimal(-1)]}

    results = run_walk_forward_sweep(
        _BuyOnceStrategy,
        param_grid,
        ticks,
        train_window=timedelta(minutes=10),
        test_window=timedelta(minutes=5),
        step=timedelta(minutes=5),
        experiment_name="test-walk-forward",
    )

    # train+test=15min window, 5min step, over a 30min series -> 4 rolling folds
    assert len(results) == 4
    for result in results:
        # price trends strictly upward across the whole series, so the
        # long candidate (flip=1) has strictly higher train-window Sharpe
        # than the short candidate (flip=-1) in every fold.
        assert result.params["flip"] == Decimal(1)
        assert result.run_id


def test_run_walk_forward_sweep_handles_too_short_series(mlflow_tracking_uri: str) -> None:
    ticks = _make_rising_ticks(n=3)
    param_grid = {"trade_size": [Decimal(10)], "flip": [Decimal(1)]}

    results = run_walk_forward_sweep(
        _BuyOnceStrategy,
        param_grid,
        ticks,
        train_window=timedelta(minutes=10),
        test_window=timedelta(minutes=5),
        step=timedelta(minutes=5),
        experiment_name="test-walk-forward-short",
    )

    assert results == []
