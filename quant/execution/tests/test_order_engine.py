from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

from quant_common.enums import OrderStatus, Side
from quant_common.testing import make_order
from quant_common.types import Fill, Order, Position
from quant_execution.broker import AccountState, Broker
from quant_execution.order_engine import OrderEngine


class FakeBroker(Broker):
    """A broker test double that never auto-fills — unlike `PaperBroker`,
    this lets tests drive partial/delayed fills explicitly to exercise
    `OrderEngine`'s netting/allocation logic in isolation."""

    def __init__(self) -> None:
        self.placed: list[Order] = []
        self.cancelled: list[str] = []
        self._callback: Callable[[Fill], None] | None = None

    def place_order(self, order: Order) -> None:
        self.placed.append(order)

    def cancel_order(self, order_id: str) -> None:
        self.cancelled.append(order_id)

    def get_positions(self) -> list[Position]:
        return []

    def get_account_state(self) -> AccountState:
        return AccountState(cash=Decimal(0), equity=Decimal(0), margin_used=Decimal(0))

    def on_fill(self, callback: Callable[[Fill], None]) -> None:
        self._callback = callback

    def emit_fill(self, fill: Fill) -> None:
        assert self._callback is not None
        self._callback(fill)


def test_idempotent_resubmit_does_not_place_a_second_broker_order() -> None:
    broker = FakeBroker()
    engine = OrderEngine(broker)
    order = make_order(order_id="dup-1")

    engine.submit([order])
    engine.submit([order])

    assert len(broker.placed) == 1


def test_nets_offsetting_orders_on_the_same_instrument() -> None:
    broker = FakeBroker()
    engine = OrderEngine(broker)
    order_a = make_order(order_id="a", side=Side.BUY, requested_qty=Decimal("1"))
    order_b = make_order(order_id="b", side=Side.SELL, requested_qty=Decimal("0.6"))

    engine.submit([order_a, order_b])

    assert len(broker.placed) == 1
    netted = broker.placed[0]
    assert netted.side is Side.BUY
    assert netted.requested_qty == Decimal("0.4")
    assert order_a.broker_order_id == netted.order_id
    assert order_b.broker_order_id == netted.order_id


def test_net_to_zero_cancels_without_dispatch_to_broker() -> None:
    broker = FakeBroker()
    engine = OrderEngine(broker)
    order_a = make_order(order_id="a", side=Side.BUY, requested_qty=Decimal("1"))
    order_b = make_order(order_id="b", side=Side.SELL, requested_qty=Decimal("1"))

    engine.submit([order_a, order_b])

    assert broker.placed == []
    assert order_a.status is OrderStatus.CANCELLED
    assert order_b.status is OrderStatus.CANCELLED


def test_partial_fill_splits_proportionally_to_requested_size() -> None:
    broker = FakeBroker()
    engine = OrderEngine(broker)
    order_a = make_order(order_id="a", side=Side.BUY, requested_qty=Decimal("1"))
    order_b = make_order(order_id="b", side=Side.BUY, requested_qty=Decimal("0.5"))

    engine.submit([order_a, order_b])
    netted = broker.placed[0]
    assert netted.requested_qty == Decimal("1.5")

    broker.emit_fill(
        Fill(
            fill_id="f1",
            order_id=netted.order_id,
            qty=Decimal("0.45"),
            price=Decimal("1.1"),
            fill_time=datetime.now(UTC),
        )
    )

    [fill_a] = engine.get_fills("a")
    [fill_b] = engine.get_fills("b")
    assert fill_a.qty == Decimal("0.3")
    assert fill_b.qty == Decimal("0.15")
    assert order_a.status is OrderStatus.PARTIAL
    assert order_b.status is OrderStatus.PARTIAL


def test_full_fill_marks_contributing_orders_filled() -> None:
    broker = FakeBroker()
    engine = OrderEngine(broker)
    order = make_order(order_id="solo", side=Side.BUY, requested_qty=Decimal("1"))

    engine.submit([order])
    netted = broker.placed[0]
    broker.emit_fill(
        Fill(
            fill_id="f1",
            order_id=netted.order_id,
            qty=Decimal("1"),
            price=Decimal("1.1"),
            fill_time=datetime.now(UTC),
        )
    )

    assert order.status is OrderStatus.FILLED
    assert engine.get_order("solo").status is OrderStatus.FILLED
