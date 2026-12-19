"""`ConsoleSink` (design.md §1/§3.5, plan.md decision 9): the visual/
console-only alert sink, Phase 4's starting point before Slack/Discord
webhooks (Phase 5, `slack.py`/`discord.py`).
"""

import sys
from typing import TextIO

from quant_monitoring.alerting import AlertEvent, AlertSink


class ConsoleSink(AlertSink):
    def __init__(self, stream: TextIO = sys.stdout) -> None:
        self._stream = stream

    def send(self, event: AlertEvent) -> None:
        print(
            f"[{event.severity.upper()}] {event.occurred_at.isoformat()} "
            f"{event.source}: {event.message}",
            file=self._stream,
        )
