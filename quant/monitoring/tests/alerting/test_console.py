"""Tests for `quant_monitoring.alerting.console.ConsoleSink` (design.md §3.5,
plan.md decision 9)."""

import io
from datetime import UTC, datetime

from quant_monitoring.alerting import AlertEvent
from quant_monitoring.alerting.console import ConsoleSink


def test_send_writes_one_formatted_line_to_the_injected_stream() -> None:
    stream = io.StringIO()
    sink = ConsoleSink(stream=stream)
    event = AlertEvent(
        severity="critical",
        source="risk",
        message="drawdown breach",
        occurred_at=datetime(2026, 1, 1, tzinfo=UTC),
    )

    sink.send(event)

    output = stream.getvalue()
    assert "CRITICAL" in output
    assert "risk" in output
    assert "drawdown breach" in output
    assert "2026-01-01" in output
