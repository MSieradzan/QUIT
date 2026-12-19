"""`DiscordSink` (design.md §1/§3.5, plan.md lines 133/232/285): Phase 5
webhook-based alert sink. `client` is injectable (defaults to a real
`httpx.Client`) so tests drive `send` against an `httpx.MockTransport`
fake transport instead of a real network call — same pattern as
`slack.py`'s `SlackSink`.
"""

import httpx

from quant_monitoring.alerting import AlertEvent, AlertSink


class DiscordSink(AlertSink):
    def __init__(self, webhook_url: str, client: httpx.Client | None = None) -> None:
        self._webhook_url = webhook_url
        self._client = client if client is not None else httpx.Client()

    def send(self, event: AlertEvent) -> None:
        content = f"[{event.severity.upper()}] {event.source}: {event.message}"
        response = self._client.post(self._webhook_url, json={"content": content})
        response.raise_for_status()
