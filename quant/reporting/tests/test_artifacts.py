from decimal import Decimal

from quant_common.testing import make_fill
from quant_evaluation.metrics import Metrics
from quant_reporting.artifacts import cost_stress_table, equity_curve_chart, tear_sheet_html


def test_equity_curve_chart_empty() -> None:
    fig = equity_curve_chart([])
    assert len(fig.data) == 1
    assert list(fig.data[0].y) == []


def test_equity_curve_chart_nonempty() -> None:
    curve = [Decimal("100"), Decimal("105"), Decimal("95")]
    fig = equity_curve_chart(curve)
    assert len(fig.data) == 1
    assert list(fig.data[0].y) == [100.0, 105.0, 95.0]
    assert list(fig.data[0].x) == [0, 1, 2]


def test_tear_sheet_html_contains_metrics_and_trades() -> None:
    metrics = Metrics(
        pnl=Decimal("123.45"),
        sharpe=1.23,
        sortino=1.45,
        max_drawdown=Decimal("10.00"),
        win_rate=0.6,
        markouts={},
    )
    trades = [
        make_fill(fill_id="f1", order_id="o1", qty=Decimal("10"), price=Decimal("1.1")),
        make_fill(fill_id="f2", order_id="o2", qty=Decimal("20"), price=Decimal("1.2")),
    ]
    html = tear_sheet_html(metrics, trades)
    assert "123.45" in html
    assert "1.23" in html
    assert "f1" in html
    assert "f2" in html
    assert html.count("<tr>") >= len(trades)


def test_tear_sheet_html_with_markouts() -> None:
    from datetime import timedelta

    metrics = Metrics(
        pnl=Decimal("1"),
        sharpe=0.0,
        sortino=0.0,
        max_drawdown=Decimal("0"),
        win_rate=0.0,
        markouts={timedelta(minutes=5): Decimal("2.5")},
    )
    html = tear_sheet_html(metrics, [])
    assert "2.5" in html


def test_cost_stress_table_one_row_per_multiplier() -> None:
    result = {
        0.5: Metrics(
            pnl=Decimal("10"), sharpe=0.1, sortino=0.1, max_drawdown=Decimal("1"), win_rate=0.5
        ),
        2.0: Metrics(
            pnl=Decimal("-5"), sharpe=-0.1, sortino=-0.1, max_drawdown=Decimal("5"), win_rate=0.4
        ),
    }
    html = cost_stress_table(result)
    assert "0.5" in html
    assert "2.0" in html
    assert "-5" in html
