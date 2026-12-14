"""Shared replay interface (design.md §1; plan.md task 2.3): "give me ticks
for instrument X between T0 and T1," used identically by the event
backtester (WP4, tick-by-tick) and the vector backtester (WP5, bulk).

This is the interface WP4/WP5 build against (per `design.md` §1's note that
WP1's replay shape must satisfy both before WP1 is marked complete — see
`PROGRESS.md`). `Replay.get_ticks` returns a plain `list[Tick]` in
chronological order: the event backtester can iterate it tick-by-tick as-is,
and the vector backtester can bulk-convert it to arrays itself, so one
shape serves both without either needing a different method.

A thin wrapper over `storage.read_ticks` — no behaviour of its own beyond
that query, so both backtesters are guaranteed to see exactly what was
ingested, in the same order.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import duckdb
from quant_common.types import Tick

from quant_data import storage


@dataclass
class Replay:
    con: duckdb.DuckDBPyConnection

    def get_ticks(self, instrument_id: str, start: datetime, end: datetime) -> list[Tick]:
        """Ticks for `instrument_id` with `start <= timestamp < end`, in
        chronological order."""
        return storage.read_ticks(self.con, instrument_id, start, end)


__all__ = ["Replay"]
