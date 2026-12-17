"""Portfolio virtual-ledger tests (design.md §3.3), against the root `pg_conn`
transactional fixture — this module persists to real `strategy_ledgers`/`positions`
tables and reads `orders`, so a fake/in-memory double wouldn't exercise the real thing.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from quant_common import schema
from quant_common.enums import OrderStatus, Side
from quant_common.testing import make_fill, make_target_position
from quant_portfolio.ledger import Portfolio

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


def _insert_order(
    pg_conn,
    side: Side,
    requested_qty: Decimal,
    strategy_id: str = STRATEGY_ID,
    instrument_id: str = INSTRUMENT_ID,
) -> str:
    order_id = str(uuid.uuid4())
    now = datetime.now(UTC)
    pg_conn.execute(
        schema.orders.insert().values(
            order_id=order_id,
            strategy_id=strategy_id,
            instrument_id=instrument_id,
            side=side.value,
            requested_qty=requested_qty,
            status=OrderStatus.FILLED.value,
            broker_order_id=None,
            created_at=now,
            updated_at=now,
        )
    )
    return order_id


def _fill_via_order(
    pg_conn,
    portfolio: Portfolio,
    side: Side,
    qty: Decimal,
    price: Decimal,
    strategy_id: str = STRATEGY_ID,
    instrument_id: str = INSTRUMENT_ID,
) -> None:
    order_id = _insert_order(
        pg_conn, side=side, requested_qty=qty, strategy_id=strategy_id, instrument_id=instrument_id
    )
    fill = make_fill(fill_id=str(uuid.uuid4()), order_id=order_id, qty=qty, price=price)
    portfolio.record_fill(fill)


def _position_row(pg_conn, strategy_id: str = STRATEGY_ID, instrument_id: str = INSTRUMENT_ID):
    return pg_conn.execute(
        schema.positions.select().where(
            schema.positions.c.strategy_id == strategy_id,
            schema.positions.c.instrument_id == instrument_id,
        )
    ).fetchone()


def test_create_ledger_then_get_ledger_round_trips(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)

    created = portfolio.create_ledger(STRATEGY_ID, Decimal("1000"), Decimal("0.5"))
    fetched = portfolio.get_ledger(STRATEGY_ID)

    assert fetched.strategy_id == STRATEGY_ID
    assert fetched.cash_gbp == Decimal("1000")
    assert fetched.realized_pnl_gbp == Decimal("0")
    assert fetched.unrealized_pnl_gbp == Decimal("0")
    assert fetched.reinvestment_factor == Decimal("0.5")
    assert fetched == created


def test_get_ledger_raises_when_missing(pg_conn) -> None:
    portfolio = Portfolio(pg_conn)
    with pytest.raises(ValueError):
        portfolio.get_ledger("does-not-exist")


def test_record_fill_raises_when_order_missing(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger(STRATEGY_ID, Decimal("1000"), Decimal("0.5"))
    fill = make_fill(order_id="no-such-order")

    with pytest.raises(ValueError):
        portfolio.record_fill(fill)


def test_record_fill_opens_a_new_position(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger(STRATEGY_ID, Decimal("1000"), Decimal("0.5"))

    _fill_via_order(pg_conn, portfolio, Side.BUY, Decimal("100"), Decimal("10"))

    position = _position_row(pg_conn)
    assert position.net_qty == Decimal("100")
    assert position.avg_price == Decimal("10")

    ledger = portfolio.get_ledger(STRATEGY_ID)
    assert ledger.cash_gbp == Decimal("1000")
    assert ledger.realized_pnl_gbp == Decimal("0")
    assert ledger.unrealized_pnl_gbp == Decimal("0")


def test_record_fill_same_direction_add_updates_weighted_avg_price(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger(STRATEGY_ID, Decimal("1000"), Decimal("0.5"))

    _fill_via_order(pg_conn, portfolio, Side.BUY, Decimal("100"), Decimal("1"))
    _fill_via_order(pg_conn, portfolio, Side.BUY, Decimal("100"), Decimal("2"))

    position = _position_row(pg_conn)
    assert position.net_qty == Decimal("200")
    assert position.avg_price == Decimal("1.5")

    ledger = portfolio.get_ledger(STRATEGY_ID)
    assert ledger.realized_pnl_gbp == Decimal("0")
    assert ledger.unrealized_pnl_gbp == Decimal("100")  # (2 - 1.5) * 200


def test_record_fill_opposite_direction_partial_close_realizes_pnl(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger(STRATEGY_ID, Decimal("1000"), Decimal("0.5"))

    _fill_via_order(pg_conn, portfolio, Side.BUY, Decimal("100"), Decimal("10"))
    _fill_via_order(pg_conn, portfolio, Side.SELL, Decimal("40"), Decimal("12"))

    position = _position_row(pg_conn)
    assert position.net_qty == Decimal("60")
    assert position.avg_price == Decimal("10")  # cost basis of what's left is unchanged

    ledger = portfolio.get_ledger(STRATEGY_ID)
    assert ledger.realized_pnl_gbp == Decimal("80")  # 40 * (12 - 10)
    assert ledger.cash_gbp == Decimal("1080")
    assert ledger.unrealized_pnl_gbp == Decimal("120")  # (12 - 10) * 60


def test_record_fill_opposite_direction_fully_closes_position(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger(STRATEGY_ID, Decimal("1000"), Decimal("0.5"))

    _fill_via_order(pg_conn, portfolio, Side.BUY, Decimal("100"), Decimal("10"))
    _fill_via_order(pg_conn, portfolio, Side.SELL, Decimal("100"), Decimal("12"))

    position = _position_row(pg_conn)
    assert position.net_qty == Decimal("0")

    ledger = portfolio.get_ledger(STRATEGY_ID)
    assert ledger.realized_pnl_gbp == Decimal("200")
    assert ledger.unrealized_pnl_gbp == Decimal("0")


def test_record_fill_flips_position_through_zero(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger(STRATEGY_ID, Decimal("1000"), Decimal("0.5"))

    _fill_via_order(pg_conn, portfolio, Side.BUY, Decimal("100"), Decimal("10"))
    _fill_via_order(pg_conn, portfolio, Side.SELL, Decimal("150"), Decimal("12"))

    position = _position_row(pg_conn)
    assert position.net_qty == Decimal("-50")
    assert position.avg_price == Decimal("12")  # leftover short leg opened fresh at the fill

    ledger = portfolio.get_ledger(STRATEGY_ID)
    assert ledger.realized_pnl_gbp == Decimal("200")  # only the 100 closed is realized
    assert ledger.unrealized_pnl_gbp == Decimal("0")  # freshly opened at its own mark


def test_check_feasibility_passes_through_request_within_pot(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger(STRATEGY_ID, Decimal("1000"), Decimal("0.5"))

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("500"), equity_value_gbp=Decimal("500")
    )

    result = portfolio.check_feasibility(STRATEGY_ID, target)

    assert result == target


def test_check_feasibility_never_scales_up(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger(STRATEGY_ID, Decimal("1000000"), Decimal("0.5"))

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("10"), equity_value_gbp=Decimal("10")
    )

    result = portfolio.check_feasibility(STRATEGY_ID, target)

    assert result == target


def test_check_feasibility_clamps_down_proportionally(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger(STRATEGY_ID, Decimal("1000"), Decimal("0.5"))

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("2000"), equity_value_gbp=Decimal("2000")
    )

    result = portfolio.check_feasibility(STRATEGY_ID, target)

    assert result.equity_value_gbp == Decimal("1000")
    assert result.native_size == Decimal("1000")  # same 0.5 scale factor applied


def test_check_feasibility_preserves_short_sign_when_clamping(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger(STRATEGY_ID, Decimal("1000"), Decimal("0.5"))

    target = make_target_position(
        strategy_id=STRATEGY_ID, native_size=Decimal("-2000"), equity_value_gbp=Decimal("-2000")
    )

    result = portfolio.check_feasibility(STRATEGY_ID, target)

    assert result.equity_value_gbp == Decimal("-1000")
    assert result.native_size == Decimal("-1000")


def test_reinvestment_factor_applies_only_to_profit_not_loss(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn, strategy_id="profit-strat", instrument_id="EUR/USD")
    _seed_strategy_and_instrument(pg_conn, strategy_id="loss-strat", instrument_id="GBP/USD")
    portfolio = Portfolio(pg_conn)
    portfolio.create_ledger("profit-strat", Decimal("1000"), Decimal("0.5"))
    portfolio.create_ledger("loss-strat", Decimal("1000"), Decimal("0.5"))

    # profit-strat: +200 realized P&L via a round trip.
    _fill_via_order(
        pg_conn, portfolio, Side.BUY, Decimal("100"), Decimal("10"),
        strategy_id="profit-strat", instrument_id="EUR/USD",
    )
    _fill_via_order(
        pg_conn, portfolio, Side.SELL, Decimal("100"), Decimal("12"),
        strategy_id="profit-strat", instrument_id="EUR/USD",
    )

    # loss-strat: -300 realized P&L via a round trip.
    _fill_via_order(
        pg_conn, portfolio, Side.BUY, Decimal("100"), Decimal("10"),
        strategy_id="loss-strat", instrument_id="GBP/USD",
    )
    _fill_via_order(
        pg_conn, portfolio, Side.SELL, Decimal("100"), Decimal("7"),
        strategy_id="loss-strat", instrument_id="GBP/USD",
    )

    profit_ledger = portfolio.get_ledger("profit-strat")
    loss_ledger = portfolio.get_ledger("loss-strat")
    assert profit_ledger.realized_pnl_gbp == Decimal("200")
    assert profit_ledger.cash_gbp == Decimal("1200")
    assert loss_ledger.realized_pnl_gbp == Decimal("-300")
    assert loss_ledger.cash_gbp == Decimal("700")

    # Available pot: profit case only counts half the gain (1000 + 0.5*200 = 1100);
    # loss case passes the full loss through (1000 + (-300) = 700, i.e. == cash_gbp exactly).
    profit_target = make_target_position(
        strategy_id="profit-strat", native_size=Decimal("2000"), equity_value_gbp=Decimal("2000")
    )
    loss_target = make_target_position(
        strategy_id="loss-strat", native_size=Decimal("2000"), equity_value_gbp=Decimal("2000")
    )

    profit_result = portfolio.check_feasibility("profit-strat", profit_target)
    loss_result = portfolio.check_feasibility("loss-strat", loss_target)

    assert profit_result.equity_value_gbp == Decimal("1100")
    assert loss_result.equity_value_gbp == Decimal("700")
