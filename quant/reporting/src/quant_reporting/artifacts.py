"""Reporting artifacts (design.md §3.10, §1): equity-curve chart, tear-sheet HTML,
cost-stress HTML table. Depends only on `quant_evaluation`'s frozen output types
(`Metrics`) and `quant_common`'s `Fill` — never the other way around, so the pure
evaluation library stays provable in isolation (design.md §1, "Reporting/artifacts").

**Flagged assumption** (same "frozen signature doesn't carry every input" situation
`quant_evaluation.metrics` already resolved for `win_rate`/`markouts`/`cost_stress`,
not a new kind of gap): `cost_stress_table` takes a `dict[float, Metrics]` that only
exists once a caller has already run `evaluation.cost_stress` itself — this module
never calls that function, it only renders a result handed to it.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

import plotly.graph_objects as go
from jinja2 import Template
from quant_common.types import Fill
from quant_evaluation.metrics import Metrics

type PlotlyFigure = go.Figure

_TEAR_SHEET_TEMPLATE: Template = Template(
    """\
<html>
<head><title>Tear Sheet</title></head>
<body>
<h1>Tear Sheet</h1>
<table>
<tr><th>PnL</th><td>{{ metrics.pnl }}</td></tr>
<tr><th>Sharpe</th><td>{{ metrics.sharpe }}</td></tr>
<tr><th>Sortino</th><td>{{ metrics.sortino }}</td></tr>
<tr><th>Max Drawdown</th><td>{{ metrics.max_drawdown }}</td></tr>
<tr><th>Win Rate</th><td>{{ metrics.win_rate }}</td></tr>
{% if metrics.markouts %}
<tr><th>Markouts</th><td>
  <table>
  {% for horizon, value in metrics.markouts.items() %}
  <tr><td>{{ horizon }}</td><td>{{ value }}</td></tr>
  {% endfor %}
  </table>
</td></tr>
{% endif %}
</table>
<h2>Trades</h2>
<table>
<tr><th>fill_id</th><th>order_id</th><th>qty</th><th>price</th><th>fill_time</th></tr>
{% for trade in trades %}
<tr><td>{{ trade.fill_id }}</td><td>{{ trade.order_id }}</td><td>{{ trade.qty }}</td>
<td>{{ trade.price }}</td><td>{{ trade.fill_time }}</td></tr>
{% endfor %}
</table>
</body>
</html>
"""
)

_COST_STRESS_TEMPLATE: Template = Template(
    """\
<html>
<head><title>Cost Stress</title></head>
<body>
<h1>Cost Stress</h1>
<table>
<tr><th>Multiplier</th><th>PnL</th><th>Sharpe</th><th>Sortino</th>
<th>Max Drawdown</th><th>Win Rate</th></tr>
{% for multiplier, metrics in result.items()|sort %}
<tr><td>{{ multiplier }}</td><td>{{ metrics.pnl }}</td><td>{{ metrics.sharpe }}</td>
<td>{{ metrics.sortino }}</td><td>{{ metrics.max_drawdown }}</td>
<td>{{ metrics.win_rate }}</td></tr>
{% endfor %}
</table>
</body>
</html>
"""
)


def equity_curve_chart(equity_curve: Sequence[Decimal]) -> PlotlyFigure:
    values = [float(v) for v in equity_curve]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(range(len(values))), y=values, mode="lines", name="equity"))
    fig.update_layout(title="Equity Curve", xaxis_title="Tick", yaxis_title="Equity")
    return fig


def tear_sheet_html(metrics: Metrics, trades: Sequence[Fill]) -> str:
    return _TEAR_SHEET_TEMPLATE.render(metrics=metrics, trades=trades)


def cost_stress_table(cost_stress_result: dict[float, Metrics]) -> str:
    return _COST_STRESS_TEMPLATE.render(result=cost_stress_result)


__all__ = ["PlotlyFigure", "equity_curve_chart", "tear_sheet_html", "cost_stress_table"]
