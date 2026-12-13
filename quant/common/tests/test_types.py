from dataclasses import FrozenInstanceError
from decimal import Decimal

import pytest
from quant_common.enums import OrderStatus
from quant_common.testing import make_instrument, make_order, make_tick


def test_instrument_defaults() -> None:
    instrument = make_instrument()
    assert instrument.id == "EUR/USD"
    assert isinstance(instrument.tick_size, Decimal)


def test_instrument_override() -> None:
    instrument = make_instrument(id="BTC/USDT", base_ccy="BTC", quote_ccy="USDT")
    assert instrument.id == "BTC/USDT"


def test_instrument_is_frozen() -> None:
    instrument = make_instrument()
    with pytest.raises(FrozenInstanceError):
        instrument.id = "GBP/USD"  # type: ignore[misc]


def test_tick_optional_sizes_default_to_none() -> None:
    tick = make_tick(bid_size=None, ask_size=None)
    assert tick.bid_size is None
    assert tick.ask_size is None


def test_order_is_mutable() -> None:
    # Order is not frozen (its status/broker_order_id/updated_at change over
    # its lifecycle) — unlike the other dataclasses in types.py.
    order = make_order(status=OrderStatus.PENDING)
    order.status = OrderStatus.FILLED
    assert order.status is OrderStatus.FILLED
