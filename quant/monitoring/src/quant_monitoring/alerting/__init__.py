"""Alert sink registry (design.md §3.5, §1): one file per concrete
`AlertSink`, appended here as each is added — same pattern as
`quant_execution.brokers`.

Callers (the risk engine, reconciliation) publish `AlertEvent`s to whichever
sinks are registered without knowing which ones are active; wiring those
call sites to an actual sink instance is outside this module's scope (and
outside WP20's — `Risk`/`loop.py` are not touched here).
"""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal


@dataclass(frozen=True)
class AlertEvent:
    severity: Literal["info", "warning", "critical"]
    source: str  # e.g. "risk", "reconciliation"
    message: str
    occurred_at: datetime


class AlertSink(ABC):
    @abstractmethod
    def send(self, event: AlertEvent) -> None: ...


from quant_monitoring.alerting.console import ConsoleSink  # noqa: E402
from quant_monitoring.alerting.discord import DiscordSink  # noqa: E402
from quant_monitoring.alerting.slack import SlackSink  # noqa: E402

ALERT_SINK_REGISTRY: dict[str, type[AlertSink]] = {
    "console": ConsoleSink,
    "slack": SlackSink,
    "discord": DiscordSink,
}


def get_alert_sink(name: str, config: Mapping[str, Any]) -> AlertSink:
    return ALERT_SINK_REGISTRY[name](**config)


__all__ = [
    "AlertEvent",
    "AlertSink",
    "ALERT_SINK_REGISTRY",
    "get_alert_sink",
    "ConsoleSink",
    "SlackSink",
    "DiscordSink",
]
