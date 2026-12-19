"""Tests for `quant_monitoring.alerting.slack.SlackSink` (design.md §3.5,
plan.md lines 133/232/285) against an `httpx.MockTransport` fake transport —
no real network call, same precedent as WP13/WP15's fake-`ib_async`-transport
testing."""

import json
from datetime import UTC, datetime

import httpx
import pytest
from quant_monitoring.alerting import AlertEvent
from quant_monitoring.alerting.slack import SlackSink

WEBHOOK_URL = "https://hooks.slack.com/services/T000/B000/XXX"


def _event() -> AlertEvent:
    return AlertEvent(
        severity="warning",
        source="reconciliation",
        message="position mismatch",
        occurred_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def test_send_posts_text_payload_to_the_webhook_url() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"ok": True})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    sink = SlackSink(webhook_url=WEBHOOK_URL, client=client)

    sink.send(_event())

    assert len(requests) == 1
    assert str(requests[0].url) == WEBHOOK_URL
    body = json.loads(requests[0].content)
    assert "WARNING" in body["text"]
    assert "reconciliation" in body["text"]
    assert "position mismatch" in body["text"]


def test_send_raises_on_a_non_2xx_response() -> None:
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(500)))
    sink = SlackSink(webhook_url=WEBHOOK_URL, client=client)

    with pytest.raises(httpx.HTTPStatusError):
        sink.send(_event())
