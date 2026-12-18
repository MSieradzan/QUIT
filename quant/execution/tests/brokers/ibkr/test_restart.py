"""Restart fault-tolerance scenarios (design.md §4.3, WP15): the process
restarts (new `IBKRBroker` instance, no in-memory history) while the broker
itself still holds state from before the restart — positions, open orders.
"""

from collections.abc import Callable
from decimal import Decimal

import ib_async as ibapi
from ibkr_fakes import FaultyFakeIB
from quant_common.enums import Side
from quant_common.testing import make_order, make_position
from quant_execution.brokers.ibkr import IBKRBroker
from quant_execution.reconciliation import higher_risk_figure, reconcile


def test_positions_and_account_state_reflect_broker_truth_after_restart(
    broker_factory: Callable[[FaultyFakeIB], IBKRBroker],
    fake_ib: FaultyFakeIB,
    eurusd_mapping: str,
) -> None:
    fake_ib.fake_positions = [
        ibapi.Position(
            account="U1",
            contract=ibapi.Forex("EURUSD"),
            position=Decimal("5000"),
            avgCost=Decimal("1.1"),
        )
    ]
    fake_ib.fake_account_values = [
        ibapi.AccountValue(
            account="U1", tag="NetLiquidation", value="2000.75", currency="GBP", modelCode=""
        )
    ]

    broker = broker_factory(fake_ib)

    positions = broker.get_positions()
    assert len(positions) == 1
    assert positions[0].instrument_id == eurusd_mapping
    assert positions[0].net_qty == Decimal("5000")
    assert broker.get_account_state().equity == Decimal("2000.75")


def test_previously_open_order_is_still_cancellable_after_restart(
    broker_factory: Callable[[FaultyFakeIB], IBKRBroker], fake_ib: FaultyFakeIB
) -> None:
    fake_ib.seed_open_trade("order-before-restart")

    broker = broker_factory(fake_ib)
    broker.cancel_order("order-before-restart")

    assert len(fake_ib.cancelled) == 1
    assert fake_ib.openTrades() == []


def test_replaying_an_already_placed_order_after_restart_is_idempotent(
    broker_factory: Callable[[FaultyFakeIB], IBKRBroker], fake_ib: FaultyFakeIB, eurusd_mapping: str
) -> None:
    # Broker already has this order open from before the restart; the
    # orchestration loop, having no in-memory record of that, replays its
    # last-known-pending orders from Postgres and calls place_order again.
    fake_ib.seed_open_trade("order-already-placed")
    broker = broker_factory(fake_ib)
    order = make_order(
        order_id="order-already-placed", instrument_id=eurusd_mapping, side=Side.BUY
    )

    broker.place_order(order)

    assert fake_ib.placed == []


def test_reconciliation_detects_discrepancy_surviving_a_restart(
    broker_factory: Callable[[FaultyFakeIB], IBKRBroker],
    fake_ib: FaultyFakeIB,
    eurusd_mapping: str,
) -> None:
    fake_ib.fake_positions = [
        ibapi.Position(
            account="U1",
            contract=ibapi.Forex("EURUSD"),
            position=Decimal("5000"),
            avgCost=Decimal("1.1"),
        )
    ]
    broker = broker_factory(fake_ib)
    broker_positions = broker.get_positions()
    postgres_positions = [make_position(instrument_id=eurusd_mapping, net_qty=Decimal("4800"))]

    discrepancies = reconcile(postgres_positions, broker_positions)

    assert len(discrepancies) == 1
    discrepancy = discrepancies[0]
    assert discrepancy.instrument_id == eurusd_mapping
    assert discrepancy.postgres_qty == Decimal("4800")
    assert discrepancy.broker_qty == Decimal("5000")
    assert higher_risk_figure(discrepancy, Side.BUY) == Decimal("5000")
    assert higher_risk_figure(discrepancy, Side.SELL) == Decimal("4800")
