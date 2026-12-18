"""`OrderEngine` (design.md §1/§5 WP8, plan.md lines 82-87).

Sits between the (Portfolio/Risk-checked) trade requests the orchestration
loop produces and a `Broker`: idempotent by `order_id`, and nets multiple
strategies' orders on the same instrument into one broker-facing order,
splitting a broker fill back across the contributing internal orders
proportionally to their original requested sizes (plan.md's 1 : 0.5
example — a 30%-filled net order splits into 0.3 and 0.15, not two
independently recomputed 30% fills). Each strategy's own order still ends
up `PARTIAL`/`FILLED` relative to *its own* requested size, which is
correct: if two offsetting strategies net down to a smaller broker order,
neither strategy's full request was actually filled.

In-memory only — persisting `orders`/`fills` rows during live/paper
trading is the orchestration loop's job (WP11, which depends on WP8 and
consumes this class as its in-memory component), not this module's.
"""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal

from quant_common.enums import OrderStatus, Side
from quant_common.types import Fill, Order

from quant_execution.broker import Broker


class OrderEngine:
    def __init__(self, broker: Broker) -> None:
        self._broker = broker
        self._broker.on_fill(self._handle_fill)
        self._seen_order_ids: set[str] = set()
        self._orders: dict[str, Order] = {}
        self._fills: dict[str, list[Fill]] = defaultdict(list)
        self._filled_qty: dict[str, Decimal] = defaultdict(lambda: Decimal(0))
        self._broker_order_members: dict[str, list[str]] = {}
        self._broker_order_weights: dict[str, dict[str, Decimal]] = {}
        self._seen_fill_ids: set[str] = set()

    def submit(self, orders: Sequence[Order]) -> None:
        """Submits `orders`, netting any sharing an `instrument_id` into one
        broker-facing order. Idempotent: an `order_id` already submitted in
        an earlier call is skipped — a duplicate submission (e.g. after a
        retry) is a no-op rather than a second broker order."""
        new_orders = [order for order in orders if order.order_id not in self._seen_order_ids]
        for order in new_orders:
            self._seen_order_ids.add(order.order_id)
            self._orders[order.order_id] = order

        groups: dict[str, list[Order]] = defaultdict(list)
        for order in new_orders:
            groups[order.instrument_id].append(order)

        for instrument_id, group in groups.items():
            self._dispatch_group(instrument_id, group)

    def _dispatch_group(self, instrument_id: str, group: list[Order]) -> None:
        net_qty = sum((self._signed_qty(order) for order in group), Decimal(0))
        now = datetime.now(UTC)
        if net_qty == 0:
            for order in group:
                order.status = OrderStatus.CANCELLED
                order.updated_at = now
            return

        broker_order_id = str(uuid.uuid4())
        broker_order = Order(
            order_id=broker_order_id,
            strategy_id="__netted__",
            instrument_id=instrument_id,
            side=Side.BUY if net_qty > 0 else Side.SELL,
            requested_qty=abs(net_qty),
            status=OrderStatus.PENDING,
            broker_order_id=None,
            created_at=now,
            updated_at=now,
        )
        self._broker_order_members[broker_order_id] = [order.order_id for order in group]
        self._broker_order_weights[broker_order_id] = {
            order.order_id: abs(order.requested_qty) for order in group
        }
        for order in group:
            order.broker_order_id = broker_order_id
        self._broker.place_order(broker_order)

    @staticmethod
    def _signed_qty(order: Order) -> Decimal:
        return order.requested_qty if order.side is Side.BUY else -order.requested_qty

    def _handle_fill(self, fill: Fill) -> None:
        """Registered with the broker via `on_fill`; `fill.order_id` here is
        the broker-facing (netted) order id, not an individual strategy's.
        Idempotent by `fill.fill_id` — for `IBKRBroker` this is the broker's
        own execution id, so a redelivered fill (e.g. after a reconnect) is
        a no-op rather than a double-counted allocation (design.md §4.3's
        duplicate-message fault-tolerance requirement)."""
        if fill.fill_id in self._seen_fill_ids:
            return
        self._seen_fill_ids.add(fill.fill_id)
        members = self._broker_order_members.get(fill.order_id)
        if members is None:
            return
        weights = self._broker_order_weights[fill.order_id]
        total_weight = sum(weights.values(), Decimal(0))
        for order_id in members:
            share = weights[order_id] / total_weight
            allocated_qty = fill.qty * share
            allocated_fill = Fill(
                fill_id=str(uuid.uuid4()),
                order_id=order_id,
                qty=allocated_qty,
                price=fill.price,
                fill_time=fill.fill_time,
            )
            self._fills[order_id].append(allocated_fill)
            self._filled_qty[order_id] += allocated_qty
            order = self._orders[order_id]
            order.status = (
                OrderStatus.FILLED
                if self._filled_qty[order_id] >= order.requested_qty
                else OrderStatus.PARTIAL
            )
            order.updated_at = fill.fill_time

    def get_order(self, order_id: str) -> Order:
        return self._orders[order_id]

    def get_fills(self, order_id: str) -> list[Fill]:
        return list(self._fills.get(order_id, []))


__all__ = ["OrderEngine"]
