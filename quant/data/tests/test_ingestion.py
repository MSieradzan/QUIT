"""Vendor-agnostic normalization tests for ingestion.py (design.md §2.1)."""

from datetime import UTC, datetime
from decimal import Decimal

import duckdb
from quant_data import ingestion, storage


def test_normalize_tick_row_maps_every_field() -> None:
    row = {
        "timestamp": "2026-01-01T12:00:00+00:00",
        "bid": "1.10000",
        "ask": "1.10010",
        "bid_size": "1000000",
        "ask_size": "2000000",
    }

    tick = ingestion.normalize_tick_row(row, "EUR/USD")

    assert tick.instrument_id == "EUR/USD"
    assert tick.timestamp == datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    assert tick.bid == Decimal("1.10000")
    assert tick.ask == Decimal("1.10010")
    assert tick.bid_size == Decimal("1000000")
    assert tick.ask_size == Decimal("2000000")


def test_normalize_tick_row_assumes_naive_timestamp_is_utc() -> None:
    row = {"timestamp": "2026-01-01T12:00:00", "bid": "1.1", "ask": "1.2"}

    tick = ingestion.normalize_tick_row(row, "EUR/USD")

    assert tick.timestamp == datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def test_normalize_tick_row_defaults_missing_sizes_to_none() -> None:
    row = {"timestamp": "2026-01-01T12:00:00+00:00", "bid": "1.1", "ask": "1.2"}

    tick = ingestion.normalize_tick_row(row, "EUR/USD")

    assert tick.bid_size is None
    assert tick.ask_size is None


def test_ingest_csv_yields_normalized_ticks(tmp_path) -> None:
    csv_path = tmp_path / "ticks.csv"
    csv_path.write_text(
        "timestamp,bid,ask,bid_size,ask_size\n"
        "2026-01-01T12:00:00+00:00,1.10000,1.10010,1000000,2000000\n"
        "2026-01-01T12:00:01+00:00,1.10001,1.10011,1000000,2000000\n"
    )

    ticks = list(ingestion.ingest_csv(csv_path, "EUR/USD"))

    assert len(ticks) == 2
    assert ticks[0].instrument_id == "EUR/USD"
    assert ticks[0].bid == Decimal("1.10000")
    assert ticks[1].timestamp == datetime(2026, 1, 1, 12, 0, 1, tzinfo=UTC)


def test_ingest_csv_to_storage_writes_every_row(
    tmp_path, duckdb_con: duckdb.DuckDBPyConnection
) -> None:
    csv_path = tmp_path / "ticks.csv"
    csv_path.write_text(
        "timestamp,bid,ask\n"
        "2026-01-01T12:00:00+00:00,1.10000,1.10010\n"
        "2026-01-01T12:00:01+00:00,1.10001,1.10011\n"
    )

    written = ingestion.ingest_csv_to_storage(duckdb_con, csv_path, "EUR/USD")

    assert written == 2
    rows = storage.read_ticks(
        duckdb_con,
        "EUR/USD",
        datetime(2026, 1, 1, tzinfo=UTC),
        datetime(2026, 1, 2, tzinfo=UTC),
    )
    assert len(rows) == 2
