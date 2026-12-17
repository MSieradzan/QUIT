"""`PaperBroker` (design.md §1/§3.2, plan.md decision 8, task 3.2).

Implements the four `Broker` methods exactly; injectable noise/delay and an
independent price model live here, in this class's own constructor, not in
the `Broker` interface — so `IBKRBroker` (WP13) implements the same
interface without them.

Fills are synchronous and full: `place_order` immediately computes a fill
price from the injected `PriceModel` plus noise, stamps
`fill_time = order.created_at + fill_delay`, and invokes every registered
`on_fill` callback before returning. No partial fills, no real waiting —
this mirrors how the event backtester (WP4) simulates fills without an
event loop, and keeps `PaperBroker` deterministic under an injected
`random.Random` for tests.
"""

import uuid
from collections.abc import Callable, Mapping
from datetime import timedelta
from decimal import Decimal
from random import Random
from typing import Protocol

from quant_common.enums import OrderStatus, Side
from quant_common.types import Fill, Order, Position

from quant_execution.broker import AccountState, Broker


class PriceModel(Protocol):
    def quote(self, instrument_id: str) -> tuple[Decimal, Decimal]:
        """Returns (bid, ask) for `instrument_id`. Independent of any real
        replay/live feed — PaperBroker's own simulated market, per
        plan.md decision 8."""
        ...


class ConstantPriceModel:
    """Simplest `PriceModel`: a fixed (bid, ask) per instrument, set at
    construction. Enough for tests and for a first paper-trading pass;
    a richer (e.g. random-walk) model can be swapped in later without
    touching `PaperBroker` itself."""

    def __init__(self, quotes: Mapping[str, tuple[Decimal, Decimal]]) -> None:
        self._quotes = dict(quotes)

    def quote(self, instrument_id: str) -> tuple[Decimal, Decimal]:
        return self._quotes[instrument_id]


class PaperBroker(Broker):
    def __init__(
        self,
        price_model: PriceModel,
        initial_cash: Decimal,
        slippage: Decimal = Decimal(0),
        fill_delay: timedelta = timedelta(0),
        rng: Random | None = None,
    ) -> None:
        self._price_model = price_model
        self._cash = initial_cash
        self._slippage = slippage
        self._fill_delay = fill_delay
        self._rng = rng if rng is not None else Random()
        self._fill_callbacks: list[Callable[[Fill], None]] = []
        self._orders: dict[str, Order] = {}
        self._positions: dict[str, Position] = {}

    def place_order(self, order: Order) -> None:
        self._orders[order.order_id] = order
        bid, ask = self._price_model.quote(order.instrument_id)
        base_price = ask if order.side is Side.BUY else bid
        noise = base_price * self._slippage * Decimal(str(self._rng.uniform(-1, 1)))
        fill_price = base_price + noise
        fill_time = order.created_at + self._fill_delay
        fill = Fill(
            fill_id=str(uuid.uuid4()),
            order_id=order.order_id,
            qty=order.requested_qty,
            price=fill_price,
            fill_time=fill_time,
        )
        order.status = OrderStatus.FILLED
        order.updated_at = fill_time
        self._apply_fill(order, fill)
        for callback in self._fill_callbacks:
            callback(fill)

    def _apply_fill(self, order: Order, fill: Fill) -> None:
        signed_qty = fill.qty if order.side is Side.BUY else -fill.qty
        self._cash -= signed_qty * fill.price
        existing = self._positions.get(order.instrument_id)
        if existing is None:
            self._positions[order.instrument_id] = Position(
                # Broker-level positions have no strategy — see design.md §2.2's
                # separate strategy-less `broker_positions` table; `Position` is
                # reused here only because it's the frozen §3.2 return type.
                strategy_id="",
                instrument_id=order.instrument_id,
                net_qty=signed_qty,
                avg_price=fill.price,
                updated_at=fill.fill_time,
            )
            return
        new_net_qty = existing.net_qty + signed_qty
        if new_net_qty == 0:
            new_avg_price = existing.avg_price
        elif existing.net_qty == 0 or (existing.net_qty > 0) != (new_net_qty > 0):
            new_avg_price = fill.price
        elif (existing.net_qty > 0) == (signed_qty > 0):
            new_avg_price = (
                existing.avg_price * abs(existing.net_qty) + fill.price * abs(signed_qty)
            ) / abs(new_net_qty)
        else:
            new_avg_price = existing.avg_price
        self._positions[order.instrument_id] = Position(
            strategy_id="",
            instrument_id=order.instrument_id,
            net_qty=new_net_qty,
            avg_price=new_avg_price,
            updated_at=fill.fill_time,
        )

    def cancel_order(self, order_id: str) -> None:
        order = self._orders.get(order_id)
        if order is None or order.status is not OrderStatus.PENDING:
            return
        order.status = OrderStatus.CANCELLED

    def get_positions(self) -> list[Position]:
        return list(self._positions.values())

    def get_account_state(self) -> AccountState:
        mark_to_market = Decimal(0)
        for position in self._positions.values():
            bid, ask = self._price_model.quote(position.instrument_id)
            mid = (bid + ask) / 2
            mark_to_market += position.net_qty * mid
        return AccountState(
            cash=self._cash,
            equity=self._cash + mark_to_market,
            margin_used=Decimal(0),
        )

    def on_fill(self, callback: Callable[[Fill], None]) -> None:
        self._fill_callbacks.append(callback)


__all__ = ["PriceModel", "ConstantPriceModel", "PaperBroker"]
