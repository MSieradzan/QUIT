"""Tests for `quant_monitoring.alerting.discord.DiscordSink` (design.md §3.5,
plan.md lines 133/232/285) against an `httpx.MockTransport` fake transport —
same pattern as `test_slack.py`."""

import json
from datetime import UTC, datetime

import httpx
import pytest
from quant_monitoring.alerting import AlertEvent
from quant_monitoring.alerting.discord import DiscordSink

WEBHOOK_URL = "https://discord.com/api/webhooks/123/abc"


def _event() -> AlertEvent:
    return AlertEvent(
        severity="info",
        source="risk",
        message="halt cleared",
        occurred_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def test_send_posts_content_payload_to_the_webhook_url() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(204)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    sink = DiscordSink(webhook_url=WEBHOOK_URL, client=client)

    sink.send(_event())

    assert len(requests) == 1
    assert str(requests[0].url) == WEBHOOK_URL
    body = json.loads(requests[0].content)
    assert "INFO" in body["content"]
    assert "risk" in body["content"]
    assert "halt cleared" in body["content"]


def test_send_raises_on_a_non_2xx_response() -> None:
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(500)))
    sink = DiscordSink(webhook_url=WEBHOOK_URL, client=client)

    with pytest.raises(httpx.HTTPStatusError):
        sink.send(_event())
