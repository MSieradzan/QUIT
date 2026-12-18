"""Tests for `quant_monitoring.live_eval` (design.md §1/§5, plan.md task 3.9).

Against the real `pg_conn` transactional fixture — this module writes/reads real `fills`/
`orders`/`live_evaluation_metrics` rows, so a fake connection wouldn't exercise it (same
justification WP9/WP10/WP11/WP14 used for their own DB-backed tests).
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from quant_common import schema
from quant_common.enums import Side
from quant_monitoring.live_eval import (
    compute_live_metrics,
    record_live_metrics,
    run_live_evaluation,
)

STRATEGY_ID = "ma-vol-eurusd"
INSTRUMENT_ID = "EUR/USD"
WINDOW_START = datetime(2026, 1, 1, tzinfo=UTC)
WINDOW_END = datetime(2026, 1, 2, tzinfo=UTC)


def _seed_strategy_and_instrument(pg_conn) -> None:
    pg_conn.execute(
        schema.instruments.insert().values(
            id=INSTRUMENT_ID,
            instrument_class="fx",
            base_ccy="EUR",
            quote_ccy="USD",
            tick_size=Decimal("0.00001"),
            lot_size=Decimal("1000"),
        )
    )
    pg_conn.execute(
        schema.strategies.insert().values(
            id=STRATEGY_ID,
            version="1.0.0",
            git_sha="deadbeef",
            approved_hash=None,
            enabled=True,
            stage="test",
        )
    )


def _insert_order(pg_conn, strategy_id: str = STRATEGY_ID) -> str:
    order_id = str(uuid.uuid4())
    now = datetime.now(UTC)
    pg_conn.execute(
        schema.orders.insert().values(
            order_id=order_id,
            strategy_id=strategy_id,
            instrument_id=INSTRUMENT_ID,
            side=Side.BUY.value,
            requested_qty=Decimal("10000"),
            status="filled",
            broker_order_id=None,
            created_at=now,
            updated_at=now,
        )
    )
    return order_id


def _insert_fill(pg_conn, order_id: str, price: Decimal, fill_time: datetime) -> None:
    pg_conn.execute(
        schema.fills.insert().values(
            fill_id=str(uuid.uuid4()),
            order_id=order_id,
            broker_fill_id=None,
            qty=Decimal("10000"),
            price=price,
            fill_time=fill_time,
        )
    )


def _round_trip(pg_conn, entry_price: Decimal, exit_price: Decimal, at: datetime) -> None:
    """Seeds one round-trip (two fills on two orders) for `STRATEGY_ID`, `at` and `at` + 1
    minute, inside the default test window."""
    entry_order = _insert_order(pg_conn)
    exit_order = _insert_order(pg_conn)
    _insert_fill(pg_conn, entry_order, entry_price, at)
    _insert_fill(pg_conn, exit_order, exit_price, at + timedelta(minutes=1))


def test_compute_live_metrics_empty_window_is_all_zero(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)

    metrics = compute_live_metrics(pg_conn, STRATEGY_ID, WINDOW_START, WINDOW_END)

    assert metrics.pnl == Decimal(0)
    assert metrics.sharpe == 0.0
    assert metrics.sortino == 0.0
    assert metrics.max_drawdown == Decimal(0)
    assert metrics.win_rate == 0.0
    assert metrics.markouts is None


def test_compute_live_metrics_profitable_round_trip(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    _round_trip(
        pg_conn,
        entry_price=Decimal("1.10000"),
        exit_price=Decimal("1.10100"),
        at=WINDOW_START + timedelta(hours=1),
    )

    metrics = compute_live_metrics(pg_conn, STRATEGY_ID, WINDOW_START, WINDOW_END)

    assert metrics.pnl == Decimal("10") == (Decimal("1.10100") - Decimal("1.10000")) * Decimal(
        "10000"
    )
    assert metrics.win_rate == 1.0


def test_compute_live_metrics_excludes_fills_outside_window(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    # Entirely before the window.
    _round_trip(
        pg_conn,
        entry_price=Decimal("1.10000"),
        exit_price=Decimal("1.20000"),
        at=WINDOW_START - timedelta(hours=1),
    )
    # Starts exactly at window_end (exclusive) -> excluded.
    _round_trip(
        pg_conn,
        entry_price=Decimal("1.10000"),
        exit_price=Decimal("1.30000"),
        at=WINDOW_END,
    )

    metrics = compute_live_metrics(pg_conn, STRATEGY_ID, WINDOW_START, WINDOW_END)

    assert metrics.pnl == Decimal(0)


def test_compute_live_metrics_window_start_is_inclusive(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    _round_trip(
        pg_conn,
        entry_price=Decimal("1.10000"),
        exit_price=Decimal("1.10050"),
        at=WINDOW_START,
    )

    metrics = compute_live_metrics(pg_conn, STRATEGY_ID, WINDOW_START, WINDOW_END)

    assert metrics.pnl == Decimal("5")


def test_record_live_metrics_round_trips(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    metrics = compute_live_metrics(pg_conn, STRATEGY_ID, WINDOW_START, WINDOW_END)
    computed_at = datetime.now(UTC)

    row_id = record_live_metrics(
        pg_conn, STRATEGY_ID, WINDOW_START, WINDOW_END, metrics, computed_at
    )

    row = pg_conn.execute(
        schema.live_evaluation_metrics.select().where(
            schema.live_evaluation_metrics.c.id == row_id
        )
    ).fetchone()
    assert row is not None
    assert row.strategy_id == STRATEGY_ID
    assert row.window_start == WINDOW_START
    assert row.window_end == WINDOW_END
    assert Decimal(row.pnl) == metrics.pnl


def test_run_live_evaluation_end_to_end(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    _round_trip(
        pg_conn,
        entry_price=Decimal("1.10000"),
        exit_price=Decimal("1.10200"),
        at=WINDOW_START + timedelta(hours=2),
    )

    row_id = run_live_evaluation(pg_conn, STRATEGY_ID, WINDOW_START, WINDOW_END)

    row = pg_conn.execute(
        schema.live_evaluation_metrics.select().where(
            schema.live_evaluation_metrics.c.id == row_id
        )
    ).fetchone()
    assert row is not None
    assert Decimal(row.pnl) == Decimal("20")
