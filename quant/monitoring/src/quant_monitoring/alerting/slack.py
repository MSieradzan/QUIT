"""`SlackSink` (design.md §1/§3.5, plan.md lines 133/232/285): Phase 5
webhook-based alert sink. `client` is injectable (defaults to a real
`httpx.Client`) so tests drive `send` against an `httpx.MockTransport`
fake transport instead of a real network call — same "injectable,
defaults to the real thing" shape `PaperBroker`'s `PriceModel` and
`IBKRBroker`'s `ib_factory` already use.
"""

import httpx

from quant_monitoring.alerting import AlertEvent, AlertSink


class SlackSink(AlertSink):
    def __init__(self, webhook_url: str, client: httpx.Client | None = None) -> None:
        self._webhook_url = webhook_url
        self._client = client if client is not None else httpx.Client()

    def send(self, event: AlertEvent) -> None:
        text = f"[{event.severity.upper()}] {event.source}: {event.message}"
        response = self._client.post(self._webhook_url, json={"text": text})
        response.raise_for_status()
