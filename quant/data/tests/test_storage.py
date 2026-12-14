"""Round-trip + range-filter + timezone correctness for storage.py
(design.md §2.3), against a tmp_path-backed DuckDB connection."""

from datetime import UTC, datetime
from decimal import Decimal

import duckdb
from quant_common.testing import make_tick
from quant_data import storage


def test_ensure_schema_is_idempotent(duckdb_con: duckdb.DuckDBPyConnection) -> None:
    storage.ensure_schema(duckdb_con)
    storage.ensure_schema(duckdb_con)  # no error on second call


def test_write_then_read_round_trips_values(duckdb_con: duckdb.DuckDBPyConnection) -> None:
    tick = make_tick(
        instrument_id="EUR/USD",
        timestamp=datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC),
        bid=Decimal("1.10000"),
        ask=Decimal("1.10010"),
        bid_size=Decimal("1000000"),
        ask_size=Decimal("2000000"),
    )
    storage.write_ticks(duckdb_con, [tick])

    rows = storage.read_ticks(
        duckdb_con,
        "EUR/USD",
        datetime(2026, 1, 1, tzinfo=UTC),
        datetime(2026, 1, 2, tzinfo=UTC),
    )

    assert rows == [tick]


def test_read_ticks_returns_utc_aware_timestamps(duckdb_con: duckdb.DuckDBPyConnection) -> None:
    tick = make_tick(timestamp=datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC))
    storage.write_ticks(duckdb_con, [tick])

    [row] = storage.read_ticks(
        duckdb_con,
        tick.instrument_id,
        datetime(2026, 1, 1, tzinfo=UTC),
        datetime(2026, 1, 2, tzinfo=UTC),
    )

    assert row.timestamp.tzinfo is not None
    assert row.timestamp == tick.timestamp


def test_read_ticks_handles_no_size_fields(duckdb_con: duckdb.DuckDBPyConnection) -> None:
    tick = make_tick(bid_size=None, ask_size=None)
    storage.write_ticks(duckdb_con, [tick])

    [row] = storage.read_ticks(
        duckdb_con,
        tick.instrument_id,
        tick.timestamp.replace(hour=0, minute=0, second=0, microsecond=0),
        tick.timestamp.replace(hour=23, minute=59, second=59),
    )

    assert row.bid_size is None
    assert row.ask_size is None


def test_read_ticks_filters_by_instrument(duckdb_con: duckdb.DuckDBPyConnection) -> None:
    eurusd = make_tick(instrument_id="EUR/USD")
    btcusdt = make_tick(instrument_id="BTC/USDT")
    storage.write_ticks(duckdb_con, [eurusd, btcusdt])

    start = eurusd.timestamp.replace(hour=0, minute=0, second=0, microsecond=0)
    end = eurusd.timestamp.replace(hour=23, minute=59, second=59)

    rows = storage.read_ticks(duckdb_con, "EUR/USD", start, end)

    assert [r.instrument_id for r in rows] == ["EUR/USD"]


def test_read_ticks_filters_by_time_range_and_orders_chronologically(
    duckdb_con: duckdb.DuckDBPyConnection,
) -> None:
    early = make_tick(timestamp=datetime(2026, 1, 1, 9, 0, 0, tzinfo=UTC))
    middle = make_tick(timestamp=datetime(2026, 1, 1, 10, 0, 0, tzinfo=UTC))
    late = make_tick(timestamp=datetime(2026, 1, 1, 11, 0, 0, tzinfo=UTC))
    # Inserted out of order to prove the ORDER BY, not insertion order.
    storage.write_ticks(duckdb_con, [late, early, middle])

    rows = storage.read_ticks(
        duckdb_con,
        "EUR/USD",
        datetime(2026, 1, 1, 9, 30, 0, tzinfo=UTC),
        datetime(2026, 1, 1, 11, 0, 0, tzinfo=UTC),
    )

    # `early` excluded (before start), `late` excluded (end is exclusive).
    assert rows == [middle]
