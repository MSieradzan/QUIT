"""Disconnect fault-tolerance scenarios (design.md §3.9/§4.3, WP15):
connection lifecycle (including recovery) stays internal to `IBKRBroker`,
never part of `Broker`'s surface — these tests exercise `_ensure_connected`,
the single-reconnect-attempt guard each of the four `Broker` methods calls.
"""

from collections.abc import Callable
from decimal import Decimal

import ib_async as ibapi
import pytest
from ibkr_fakes import FaultyFakeIB
from quant_execution.brokers.ibkr import IBKRBroker


def test_connect_failure_on_construction_propagates(
    broker_factory: Callable[[FaultyFakeIB], IBKRBroker], fake_ib: FaultyFakeIB
) -> None:
    fake_ib.raise_on_connect = ConnectionError("no route to host")

    with pytest.raises(ConnectionError):
        broker_factory(fake_ib)


def test_operation_reconnects_transparently_after_a_dropped_connection(
    broker_factory: Callable[[FaultyFakeIB], IBKRBroker], fake_ib: FaultyFakeIB
) -> None:
    broker = broker_factory(fake_ib)
    assert len(fake_ib.connect_calls) == 1

    fake_ib.disconnect_now()
    assert not fake_ib.isConnected()
    fake_ib.fake_account_values = [
        ibapi.AccountValue(
            account="U1", tag="NetLiquidation", value="1234.00", currency="GBP", modelCode=""
        )
    ]

    state = broker.get_account_state()

    assert fake_ib.isConnected()
    assert len(fake_ib.connect_calls) == 2
    assert state.equity == Decimal("1234.00")


def test_reconnect_failure_during_an_operation_propagates_not_swallowed(
    broker_factory: Callable[[FaultyFakeIB], IBKRBroker], fake_ib: FaultyFakeIB
) -> None:
    broker = broker_factory(fake_ib)
    fake_ib.disconnect_now()
    fake_ib.raise_on_connect = ConnectionError("broker still unreachable")

    with pytest.raises(ConnectionError):
        broker.get_positions()


def test_cancel_order_also_reconnects_before_acting(
    broker_factory: Callable[[FaultyFakeIB], IBKRBroker], fake_ib: FaultyFakeIB
) -> None:
    fake_ib.seed_open_trade("order-xyz")
    broker = broker_factory(fake_ib)
    fake_ib.disconnect_now()

    broker.cancel_order("order-xyz")

    assert fake_ib.isConnected()
    assert len(fake_ib.cancelled) == 1
