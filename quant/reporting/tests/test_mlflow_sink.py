from decimal import Decimal

import mlflow
import pytest
from mlflow.tracking import MlflowClient
from quant_common.testing import make_fill
from quant_evaluation.metrics import Metrics
from quant_reporting.mlflow_sink import log_backtest_report


def test_log_backtest_report_logs_expected_artifacts(
    mlflow_tracking_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # This installed mlflow version puts its file:// tracking backend (what
    # mlflow_tracking_uri points at, design.md §4) into "maintenance mode",
    # refusing writes unless explicitly opted back into — not a design.md
    # requirement, just this backend's own runtime behaviour, so the opt-out is
    # scoped to this test rather than changing the shared fixture.
    monkeypatch.setenv("MLFLOW_ALLOW_FILE_STORE", "true")
    mlflow.set_experiment("test-wp21-reporting")
    metrics = Metrics(
        pnl=Decimal("50"),
        sharpe=0.5,
        sortino=0.6,
        max_drawdown=Decimal("5"),
        win_rate=0.5,
    )
    trades = [
        make_fill(fill_id="f1", order_id="o1", qty=Decimal("10"), price=Decimal("1.0")),
        make_fill(fill_id="f2", order_id="o1", qty=Decimal("10"), price=Decimal("1.5")),
    ]

    with mlflow.start_run() as run:
        run_id = run.info.run_id
        log_backtest_report(run_id, metrics, trades)

    client = MlflowClient()
    artifact_paths = {a.path for a in client.list_artifacts(run_id)}
    assert artifact_paths == {"equity_curve.html", "tear_sheet.html"}

    tear_sheet_path = client.download_artifacts(run_id, "tear_sheet.html")
    with open(tear_sheet_path, encoding="utf-8") as f:
        tear_sheet_content = f.read()
    assert "f1" in tear_sheet_content
    assert "50" in tear_sheet_content

    equity_curve_path = client.download_artifacts(run_id, "equity_curve.html")
    with open(equity_curve_path, encoding="utf-8") as f:
        equity_curve_content = f.read()
    assert "plotly" in equity_curve_content.lower()
