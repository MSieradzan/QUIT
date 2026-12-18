"""Duplicate-message fault-tolerance scenarios (design.md §3.9/§4.3, WP15):
`ib_async` can redeliver the same execution report twice (a known IB
behavior around reconnect). `IBKRBroker` itself faithfully relays whatever
the broker sends — dedup is not its job (design.md §3.9: connection/
redelivery handling is internal, but the *fill* dedup boundary is
`OrderEngine`, same as order-submission idempotency already is). This
module proves both halves: the relay is unfiltered, and `OrderEngine`
absorbs the duplicate without double-counting.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import ib_async as ibapi
from ibkr_fakes import FaultyFakeIB
from quant_common.enums import OrderStatus, Side
from quant_common.testing import make_order
from quant_execution.brokers.ibkr import IBKRBroker
from quant_execution.order_engine import OrderEngine


def _emit_exec(fake: FaultyFakeIB, order_ref: str, exec_id: str, qty: Decimal) -> None:
    contract = ibapi.Forex("EURUSD")
    order = ibapi.MarketOrder("BUY", qty, orderRef=order_ref)
    trade = ibapi.Trade(contract=contract, order=order)
    execution = ibapi.Execution(
        execId=exec_id, shares=qty, price=Decimal("1.1"), time=datetime.now(UTC)
    )
    fill = ibapi.Fill(
        contract=contract,
        execution=execution,
        commissionReport=ibapi.CommissionReport(),
        time=datetime.now(UTC),
    )
    fake.execDetailsEvent.emit(trade, fill)


def test_ibkr_broker_relays_a_redelivered_execution_as_is(
    broker_factory: Callable[[FaultyFakeIB], IBKRBroker], fake_ib: FaultyFakeIB
) -> None:
    broker = broker_factory(fake_ib)
    received: list[Any] = []
    broker.on_fill(received.append)

    _emit_exec(fake_ib, "order-1", "exec-dup", Decimal("10000"))
    _emit_exec(fake_ib, "order-1", "exec-dup", Decimal("10000"))

    assert len(received) == 2
    assert received[0].fill_id == received[1].fill_id == "exec-dup"


def test_order_engine_dedupes_a_redelivered_execution_by_broker_fill_id(
    broker_factory: Callable[[FaultyFakeIB], IBKRBroker],
    fake_ib: FaultyFakeIB,
    eurusd_mapping: str,
) -> None:
    broker = broker_factory(fake_ib)
    engine = OrderEngine(broker)
    order = make_order(
        order_id="order-1",
        instrument_id=eurusd_mapping,
        side=Side.BUY,
        requested_qty=Decimal("10000"),
    )

    engine.submit([order])
    # OrderEngine nets strategy orders into a new broker-facing order id —
    # the execution report's `orderRef` is *that* id, not the strategy's.
    _, ib_order = fake_ib.placed[0]
    broker_order_ref = ib_order.orderRef
    _emit_exec(fake_ib, broker_order_ref, "exec-dup", Decimal("10000"))
    _emit_exec(fake_ib, broker_order_ref, "exec-dup", Decimal("10000"))

    fills = engine.get_fills("order-1")
    assert len(fills) == 1
    assert fills[0].qty == Decimal("10000")
    assert engine.get_order("order-1").status is OrderStatus.FILLED
