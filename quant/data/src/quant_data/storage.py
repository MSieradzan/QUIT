"""DuckLake/Parquet tick storage (design.md §2.3) — a thin mapping layer over
a `ticks` table, mirroring the `Tick` dataclass exactly so backtest and live
reads never diverge from what was ingested.

Column shape matches `scripts/init_ducklake.py` (WP0's infra bootstrap)
exactly; `ensure_schema` here is this module's own idempotent version of
that DDL so tests can point it at a throwaway tmp_path catalog (design.md
§4) without depending on that script having run first.

DuckDB's `TIMESTAMP` column (as WP0 created it) carries no timezone, while
`Tick.timestamp` is always UTC, timezone-aware (plan.md's time convention).
This module is the boundary: timestamps are stored as naive UTC and
re-attached their UTC tzinfo on the way back out, so nothing above this
layer ever sees a naive datetime.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal

import duckdb
from quant_common.types import Tick

DEFAULT_DUCKLAKE_PATH = "./ducklake"

_CREATE_TICKS_TABLE = """
CREATE TABLE IF NOT EXISTS ticks (
    instrument_id VARCHAR NOT NULL,
    ts            TIMESTAMP NOT NULL,
    bid           DECIMAL(18, 8) NOT NULL,
    ask           DECIMAL(18, 8) NOT NULL,
    bid_size      DECIMAL(18, 8),
    ask_size      DECIMAL(18, 8)
);
"""


def connect(ducklake_path: str | None = None) -> duckdb.DuckDBPyConnection:
    """Opens the DuckLake catalog at `ducklake_path` (default: the
    `DUCKLAKE_PATH` env var, else `./ducklake`), creating the directory and
    the `ticks` table if either doesn't exist yet."""
    path = ducklake_path or os.environ.get("DUCKLAKE_PATH", DEFAULT_DUCKLAKE_PATH)
    os.makedirs(path, exist_ok=True)
    con = duckdb.connect(os.path.join(path, "catalog.duckdb"))
    ensure_schema(con)
    return con


def ensure_schema(con: duckdb.DuckDBPyConnection) -> None:
    """Idempotent: creates the `ticks` table if it doesn't already exist."""
    con.execute(_CREATE_TICKS_TABLE)


def write_ticks(con: duckdb.DuckDBPyConnection, ticks: Sequence[Tick]) -> None:
    """Appends `ticks` to the `ticks` table, one row per tick — no
    transformation beyond the `Tick` -> row mapping and the naive-UTC
    timestamp conversion described above."""
    if not ticks:
        return
    con.executemany(
        "INSERT INTO ticks (instrument_id, ts, bid, ask, bid_size, ask_size) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                t.instrument_id,
                t.timestamp.astimezone(UTC).replace(tzinfo=None),
                t.bid,
                t.ask,
                t.bid_size,
                t.ask_size,
            )
            for t in ticks
        ],
    )


def read_ticks(
    con: duckdb.DuckDBPyConnection,
    instrument_id: str,
    start: datetime,
    end: datetime,
) -> list[Tick]:
    """Every tick for `instrument_id` with `start <= timestamp < end`, in
    chronological order."""
    rows = con.execute(
        "SELECT instrument_id, ts, bid, ask, bid_size, ask_size FROM ticks "
        "WHERE instrument_id = ? AND ts >= ? AND ts < ? ORDER BY ts",
        [
            instrument_id,
            start.astimezone(UTC).replace(tzinfo=None),
            end.astimezone(UTC).replace(tzinfo=None),
        ],
    ).fetchall()
    return [
        Tick(
            instrument_id=str(row[0]),
            timestamp=row[1].replace(tzinfo=UTC),
            bid=Decimal(row[2]),
            ask=Decimal(row[3]),
            bid_size=Decimal(row[4]) if row[4] is not None else None,
            ask_size=Decimal(row[5]) if row[5] is not None else None,
        )
        for row in rows
    ]


__all__ = ["connect", "ensure_schema", "write_ticks", "read_ticks", "DEFAULT_DUCKLAKE_PATH"]
