"""Renders and logs the standard reporting artifact set to an MLflow run
(design.md §3.10). Called once per run from `research/sweep.py` (WP7, every sweep
iteration) and from the event backtester's single-run entry point.

**Flagged assumption** (documented in the module docstring, same style
`quant_evaluation.metrics` uses for its own "only `Sequence[Fill]` available" gaps):
`log_backtest_report`'s frozen signature (design.md §3.10) carries only `metrics` and
`trades` — no tick-level `equity_curve: Sequence[Decimal]`, so `equity_curve_chart`
can't be fed the real mark-to-market curve here. Instead the "standard artifact set"
this function logs is the pair actually constructible from its own inputs: an equity
curve derived from `trades` via the same round-trip-pairing convention
`quant_evaluation.metrics.cost_stress` already uses internally (sort by `fill_time`,
pair into round trips, cumulative gross P&L), plus `tear_sheet_html(metrics, trades)`.
`cost_stress_table` is not logged here — it needs a `cost_stress_result` that only
exists once a caller has run `evaluation.cost_stress` itself, which this function's
signature has no room for; it stays directly callable from `artifacts.py` for whichever
caller already has that result.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from mlflow.tracking import MlflowClient
from quant_common.types import Fill
from quant_evaluation.metrics import Metrics

from quant_reporting.artifacts import equity_curve_chart, tear_sheet_html


def _equity_curve_from_trades(trades: Sequence[Fill]) -> list[Decimal]:
    ordered = sorted(trades, key=lambda f: f.fill_time)
    pairs = [(ordered[i], ordered[i + 1]) for i in range(0, len(ordered) - 1, 2)]
    curve: list[Decimal] = []
    running = Decimal(0)
    for entry, exit_ in pairs:
        running += (exit_.price - entry.price) * entry.qty
        curve.append(running)
    return curve


def log_backtest_report(run_id: str, metrics: Metrics, trades: Sequence[Fill]) -> None:
    client = MlflowClient()
    equity_curve = _equity_curve_from_trades(trades)
    client.log_figure(run_id, equity_curve_chart(equity_curve), "equity_curve.html")
    client.log_text(run_id, tear_sheet_html(metrics, trades), "tear_sheet.html")


__all__ = ["log_backtest_report"]
