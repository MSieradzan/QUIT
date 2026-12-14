"""`Strategy` ABC (design.md §3.1, plan.md decision 3 and lines 60-67, 93-94).

One class, used unmodified by the event backtester, paper trading, and live.
`on_tick`'s `history: Sequence[Tick]` argument — rather than letting the
strategy query a replay/live feed itself — is what makes the hypothesis
lookahead property test (backtest/event/tests/test_no_lookahead.py, WP4)
tractable: the test only has to prove the output is a pure function of
`history` up to time T.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import timedelta
from typing import ClassVar

import structlog
from quant_common.types import ExecutionResult, TargetPosition, Tick

_decision_logger = structlog.wrap_logger(
    structlog.PrintLoggerFactory()(),
    processors=[structlog.processors.JSONRenderer()],
)


def _format_order(target_position: TargetPosition | None) -> str | None:
    if target_position is None:
        return None
    side = "BUY" if target_position.native_size > 0 else "SELL"
    return f"{side} {abs(target_position.native_size)} {target_position.instrument_id}"


class Strategy(ABC):
    id: ClassVar[str]
    version: ClassVar[str]
    required_lookback: ClassVar[timedelta]  # declared; data feed must satisfy it (plan.md line 121)

    @abstractmethod
    def on_tick(self, tick: Tick, history: Sequence[Tick]) -> TargetPosition | None:
        """Called on every tick. Returns the requested trade, or None to do nothing.
        Must be pure w.r.t. `history` — no reaching outside it for future data."""
        ...

    def on_execution_result(self, result: ExecutionResult) -> None:
        """Feedback hook (plan.md line 93-94): told what actually happened to its last
        requested trade before the next on_tick call. Default no-op; override to keep
        internal state (e.g. believed position) in sync with reality."""
        return None

    def log_decision(
        self, tick: Tick, target_position: TargetPosition | None, reason: str
    ) -> None:
        """Concrete, not overridden: emits the structured decision-log line
        (plan.md lines 60-67) via structlog on every call, order or not."""
        _decision_logger.info(
            "decision",
            timestamp=tick.timestamp.isoformat(),
            algo=self.id,
            algo_version=self.version,
            reason=reason,
            order=_format_order(target_position),
        )


__all__ = ["Strategy"]
