"""Tick ingestion into the canonical `Tick` shape (design.md §2.1, §2.3).

**Vendor decision still open** (plan.md line 138; design.md §1 "Still
open"): which live tick-data feed backs real ingestion isn't chosen yet.
This module's public API is deliberately vendor-agnostic so that open
decision doesn't block Phase 1-3 work: `normalize_tick_row` maps one raw
per-vendor record (a plain string-keyed mapping — whatever shape any
vendor's client produces) into a `Tick`. Once a vendor is chosen, its
client only needs to produce rows matching `TickRow` below; nothing else in
`data/` or downstream (`storage.py`, `replay.py`, the backtesters) changes.

`ingest_csv` is the one concrete source implemented now: a vendor-neutral
CSV reader, usable today for backtesting against historical dumps
regardless of which live vendor is eventually picked.
"""

from __future__ import annotations

import csv
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import duckdb
from quant_common.types import Tick

from quant_data import storage

TickRow = Mapping[str, str | None]


def normalize_tick_row(row: TickRow, instrument_id: str) -> Tick:
    """Maps one raw tick record into the canonical `Tick` shape.

    `row` must carry `timestamp` (ISO-8601; a naive timestamp is assumed to
    already be UTC), `bid`, `ask`, and optionally `bid_size`/`ask_size`.
    """
    timestamp_raw = row["timestamp"]
    bid_raw = row["bid"]
    ask_raw = row["ask"]
    assert timestamp_raw is not None
    assert bid_raw is not None
    assert ask_raw is not None
    bid_size_raw = row.get("bid_size")
    ask_size_raw = row.get("ask_size")
    return Tick(
        instrument_id=instrument_id,
        timestamp=_parse_timestamp(timestamp_raw),
        bid=Decimal(bid_raw),
        ask=Decimal(ask_raw),
        bid_size=Decimal(bid_size_raw) if bid_size_raw else None,
        ask_size=Decimal(ask_size_raw) if ask_size_raw else None,
    )


def _parse_timestamp(raw: str) -> datetime:
    ts = datetime.fromisoformat(raw)
    return ts if ts.tzinfo is not None else ts.replace(tzinfo=UTC)


def ingest_csv(path: Path, instrument_id: str) -> Iterator[Tick]:
    """Reads a CSV of tick rows (`timestamp,bid,ask[,bid_size,ask_size]`)
    and yields each as a `Tick`, normalized via `normalize_tick_row`."""
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            yield normalize_tick_row(row, instrument_id)


def ingest_csv_to_storage(
    con: duckdb.DuckDBPyConnection, path: Path, instrument_id: str
) -> int:
    """Reads `path` via `ingest_csv` and writes every tick to `storage`,
    returning the number of ticks written."""
    ticks = list(ingest_csv(path, instrument_id))
    storage.write_ticks(con, ticks)
    return len(ticks)


__all__ = ["TickRow", "normalize_tick_row", "ingest_csv", "ingest_csv_to_storage"]
