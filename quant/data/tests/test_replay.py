"""Replay interface tests (design.md §1) — the shape WP4/WP5 build against."""

from datetime import UTC, datetime

import duckdb
from quant_common.testing import make_tick
from quant_data import storage
from quant_data.replay import Replay


def test_get_ticks_returns_chronological_order_for_one_instrument(
    duckdb_con: duckdb.DuckDBPyConnection,
) -> None:
    early = make_tick(instrument_id="EUR/USD", timestamp=datetime(2026, 1, 1, 9, 0, tzinfo=UTC))
    middle = make_tick(instrument_id="EUR/USD", timestamp=datetime(2026, 1, 1, 10, 0, tzinfo=UTC))
    late = make_tick(instrument_id="EUR/USD", timestamp=datetime(2026, 1, 1, 11, 0, tzinfo=UTC))
    other_instrument = make_tick(
        instrument_id="BTC/USDT", timestamp=datetime(2026, 1, 1, 9, 30, tzinfo=UTC)
    )
    storage.write_ticks(duckdb_con, [late, other_instrument, early, middle])

    replay = Replay(duckdb_con)
    ticks = replay.get_ticks(
        "EUR/USD",
        datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
        datetime(2026, 1, 2, 0, 0, tzinfo=UTC),
    )

    assert ticks == [early, middle, late]


def test_get_ticks_excludes_ticks_outside_the_requested_range(
    duckdb_con: duckdb.DuckDBPyConnection,
) -> None:
    before = make_tick(instrument_id="EUR/USD", timestamp=datetime(2026, 1, 1, 8, 59, tzinfo=UTC))
    inside = make_tick(instrument_id="EUR/USD", timestamp=datetime(2026, 1, 1, 9, 30, tzinfo=UTC))
    at_end = make_tick(instrument_id="EUR/USD", timestamp=datetime(2026, 1, 1, 10, 0, tzinfo=UTC))
    storage.write_ticks(duckdb_con, [before, inside, at_end])

    replay = Replay(duckdb_con)
    ticks = replay.get_ticks(
        "EUR/USD",
        datetime(2026, 1, 1, 9, 0, tzinfo=UTC),
        datetime(2026, 1, 1, 10, 0, tzinfo=UTC),
    )

    assert ticks == [inside]
