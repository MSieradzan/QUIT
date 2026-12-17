from datetime import timedelta
from decimal import Decimal
from random import Random

from quant_common.enums import OrderStatus, Side
from quant_common.testing import make_order
from quant_execution.brokers.paper import ConstantPriceModel, PaperBroker

QUOTES = {"EUR/USD": (Decimal("1.10000"), Decimal("1.10010"))}


def _broker(**kwargs: object) -> PaperBroker:
    defaults: dict[str, object] = {
        "price_model": ConstantPriceModel(QUOTES),
        "initial_cash": Decimal("100000"),
    }
    defaults.update(kwargs)
    return PaperBroker(**defaults)  # type: ignore[arg-type]


def test_buy_fills_at_ask_with_no_slippage() -> None:
    broker = _broker()
    fills = []
    broker.on_fill(fills.append)
    order = make_order(side=Side.BUY, requested_qty=Decimal("10000"))

    broker.place_order(order)

    assert len(fills) == 1
    assert fills[0].price == Decimal("1.10010")
    assert fills[0].qty == Decimal("10000")
    assert order.status is OrderStatus.FILLED

    [position] = broker.get_positions()
    assert position.net_qty == Decimal("10000")
    assert position.avg_price == Decimal("1.10010")

    state = broker.get_account_state()
    assert state.cash == Decimal("100000") - Decimal("10000") * Decimal("1.10010")


def test_sell_fills_at_bid_and_reduces_cash_position_inversely() -> None:
    broker = _broker()
    order = make_order(side=Side.SELL, requested_qty=Decimal("5000"))

    broker.place_order(order)

    [position] = broker.get_positions()
    assert position.net_qty == Decimal("-5000")
    state = broker.get_account_state()
    assert state.cash == Decimal("100000") + Decimal("5000") * Decimal("1.10000")


def test_fill_delay_offsets_fill_time_from_order_creation() -> None:
    broker = _broker(fill_delay=timedelta(seconds=30))
    fills = []
    broker.on_fill(fills.append)
    order = make_order()

    broker.place_order(order)

    assert fills[0].fill_time == order.created_at + timedelta(seconds=30)


def test_slippage_is_deterministic_under_a_seeded_rng() -> None:
    broker_a = _broker(slippage=Decimal("0.001"), rng=Random(42))
    broker_b = _broker(slippage=Decimal("0.001"), rng=Random(42))
    fills_a: list = []
    fills_b: list = []
    broker_a.on_fill(fills_a.append)
    broker_b.on_fill(fills_b.append)
    order_a = make_order()
    order_b = make_order()

    broker_a.place_order(order_a)
    broker_b.place_order(order_b)

    assert fills_a[0].price == fills_b[0].price
    assert fills_a[0].price != Decimal("1.10010")  # noise was actually applied


def test_cancel_order_is_a_no_op_once_already_filled() -> None:
    broker = _broker()
    order = make_order()

    broker.place_order(order)
    broker.cancel_order(order.order_id)

    assert order.status is OrderStatus.FILLED


def test_account_state_equity_includes_mark_to_market() -> None:
    broker = _broker()
    order = make_order(side=Side.BUY, requested_qty=Decimal("10000"))

    broker.place_order(order)
    state = broker.get_account_state()

    mid = (Decimal("1.10000") + Decimal("1.10010")) / 2
    expected_cash = Decimal("100000") - Decimal("10000") * Decimal("1.10010")
    assert state.equity == expected_cash + Decimal("10000") * mid
