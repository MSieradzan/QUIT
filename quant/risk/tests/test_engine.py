"""Risk engine tests (design.md §3.3), against the root `pg_conn` transactional fixture —
this module reads real `positions`/`strategy_ledgers` rows and writes `risk_events`, so a
fake/in-memory double wouldn't exercise the real thing.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from quant_common import schema
from quant_common.testing import make_target_position
from quant_risk.engine import Risk

STRATEGY_ID = "ma-vol-eurusd"
INSTRUMENT_ID = "EUR/USD"


def _seed_strategy_and_instrument(
    pg_conn, strategy_id: str = STRATEGY_ID, instrument_id: str = INSTRUMENT_ID
) -> None:
    pg_conn.execute(
        schema.instruments.insert().values(
            id=instrument_id,
            instrument_class="fx",
            base_ccy="EUR",
            quote_ccy="USD",
            tick_size=Decimal("0.00001"),
            lot_size=Decimal("1000"),
        )
    )
    pg_conn.execute(
        schema.strategies.insert().values(
            id=strategy_id,
            version="1.0.0",
            git_sha="deadbeef",
            approved_hash=None,
            enabled=True,
            stage="test",
        )
    )


def _seed_position(
    pg_conn,
    net_qty: Decimal,
    avg_price: Decimal,
    strategy_id: str = STRATEGY_ID,
    instrument_id: str = INSTRUMENT_ID,
) -> None:
    pg_conn.execute(
        schema.positions.insert().values(
            strategy_id=strategy_id,
            instrument_id=instrument_id,
            net_qty=net_qty,
            avg_price=avg_price,
            updated_at=datetime.now(UTC),
        )
    )


def _seed_ledger(
    pg_conn,
    strategy_id: str,
    cash_gbp: Decimal,
    realized_pnl_gbp: Decimal,
    unrealized_pnl_gbp: Decimal = Decimal("0"),
    reinvestment_factor: Decimal = Decimal("0.5"),
) -> None:
    pg_conn.execute(
        schema.strategy_ledgers.insert().values(
            strategy_id=strategy_id,
            cash_gbp=cash_gbp,
            realized_pnl_gbp=realized_pnl_gbp,
            unrealized_pnl_gbp=unrealized_pnl_gbp,
            reinvestment_factor=reinvestment_factor,
            updated_at=datetime.now(UTC),
        )
    )


def _open_risk_events_count(pg_conn) -> int:
    rows = pg_conn.execute(
        schema.risk_events.select().where(schema.risk_events.c.cleared_at.is_(None))
    ).fetchall()
    return len(rows)


def test_check_passes_through_well_within_limits(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("10000"), max_drawdown_pct=Decimal("0.5"))

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("100"), equity_value_gbp=Decimal("100")
    )
    result = risk.check(STRATEGY_ID, target)

    assert result == target
    assert not risk.is_halted()


def test_check_clamps_exposure_proportionally_never_scales_up(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn, strategy_id="other-strat", instrument_id="GBP/USD")
    _seed_position(
        pg_conn, Decimal("800"), Decimal("1"), strategy_id="other-strat", instrument_id="GBP/USD"
    )
    _seed_strategy_and_instrument(pg_conn)
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("1000"), max_drawdown_pct=Decimal("0.5"))

    # existing exposure = 800; headroom = 200; requesting 400 -> scale 0.5
    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("400"), equity_value_gbp=Decimal("400")
    )
    result = risk.check(STRATEGY_ID, target)

    assert result.equity_value_gbp == Decimal("200")
    assert result.native_size == Decimal("200")


def test_check_preserves_short_sign_when_clamping_exposure(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn, strategy_id="other-strat", instrument_id="GBP/USD")
    _seed_position(
        pg_conn, Decimal("800"), Decimal("1"), strategy_id="other-strat", instrument_id="GBP/USD"
    )
    _seed_strategy_and_instrument(pg_conn)
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("1000"), max_drawdown_pct=Decimal("0.5"))

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("-400"), equity_value_gbp=Decimal("-400")
    )
    result = risk.check(STRATEGY_ID, target)

    assert result.equity_value_gbp == Decimal("-200")
    assert result.native_size == Decimal("-200")


def test_check_scales_to_zero_when_headroom_already_exhausted(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn, strategy_id="other-strat", instrument_id="GBP/USD")
    _seed_position(
        pg_conn, Decimal("1200"), Decimal("1"), strategy_id="other-strat", instrument_id="GBP/USD"
    )
    _seed_strategy_and_instrument(pg_conn)
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("1000"), max_drawdown_pct=Decimal("0.5"))

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("100"), equity_value_gbp=Decimal("100")
    )
    result = risk.check(STRATEGY_ID, target)

    assert result.equity_value_gbp == Decimal("0")
    assert result.native_size == Decimal("0")


def test_check_never_scales_up_when_well_under_cap(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("1000000"), max_drawdown_pct=Decimal("0.5"))

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("10"), equity_value_gbp=Decimal("10")
    )
    result = risk.check(STRATEGY_ID, target)

    assert result == target


def test_check_detects_drawdown_breach_and_opens_risk_event(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    # initial_allocation = 1000 - (-600) = 1600; current = 1000 + 0 = 1000
    # drawdown = (1600 - 1000) / 1600 = 0.375 >= 0.3 threshold
    _seed_ledger(pg_conn, STRATEGY_ID, cash_gbp=Decimal("1000"), realized_pnl_gbp=Decimal("-600"))
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("10000"), max_drawdown_pct=Decimal("0.3"))

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("100"), equity_value_gbp=Decimal("100")
    )
    result = risk.check(STRATEGY_ID, target)

    assert result.equity_value_gbp == Decimal("0")
    assert result.native_size == Decimal("0")
    assert risk.is_halted()
    assert _open_risk_events_count(pg_conn) == 1

    row = pg_conn.execute(schema.risk_events.select()).fetchone()
    assert row.scope == "global"
    assert row.reason == "drawdown_breach"
    assert row.action == "halt_new_orders"
    assert row.cleared_at is None


def test_check_drawdown_breach_is_idempotent_no_duplicate_event(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    _seed_ledger(pg_conn, STRATEGY_ID, cash_gbp=Decimal("1000"), realized_pnl_gbp=Decimal("-600"))
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("10000"), max_drawdown_pct=Decimal("0.3"))

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("100"), equity_value_gbp=Decimal("100")
    )
    risk.check(STRATEGY_ID, target)
    risk.check(STRATEGY_ID, target)

    assert _open_risk_events_count(pg_conn) == 1


def test_is_halted_false_with_no_risk_events(pg_conn) -> None:
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("10000"), max_drawdown_pct=Decimal("0.5"))
    assert not risk.is_halted()


def test_manual_halt_row_also_trips_is_halted_and_zeroes_check(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    pg_conn.execute(
        schema.risk_events.insert().values(
            id=str(uuid.uuid4()),
            scope="global",
            reason="manual",
            action="halt_new_orders",
            triggered_at=datetime.now(UTC),
            cleared_at=None,
        )
    )
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("10000"), max_drawdown_pct=Decimal("0.5"))

    assert risk.is_halted()

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("100"), equity_value_gbp=Decimal("100")
    )
    result = risk.check(STRATEGY_ID, target)

    assert result.equity_value_gbp == Decimal("0")
    assert result.native_size == Decimal("0")


def test_strategy_scoped_risk_event_does_not_trip_global_is_halted(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    pg_conn.execute(
        schema.risk_events.insert().values(
            id=str(uuid.uuid4()),
            scope="strategy",
            reason="manual",
            action="halt_new_orders",
            triggered_at=datetime.now(UTC),
            cleared_at=None,
        )
    )
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("10000"), max_drawdown_pct=Decimal("0.5"))

    assert not risk.is_halted()


def test_cleared_risk_event_does_not_trip_is_halted(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    pg_conn.execute(
        schema.risk_events.insert().values(
            id=str(uuid.uuid4()),
            scope="global",
            reason="manual",
            action="halt_new_orders",
            triggered_at=datetime.now(UTC),
            cleared_at=datetime.now(UTC),
        )
    )
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("10000"), max_drawdown_pct=Decimal("0.5"))

    assert not risk.is_halted()
