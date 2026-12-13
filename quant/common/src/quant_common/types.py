"""Shared dataclasses (design.md §2.1).

All timestamp fields are UTC, timezone-aware `datetime` (plan.md's time
standardization convention). All money/quantity fields use `Decimal`, never
`float` — this system reconciles against a real broker account and float
drift compounds badly there. A cast to float, if ever needed, happens at a
downstream numeric-library boundary (e.g. handing data to vectorbt), not here.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from quant_common.enums import InstrumentClass, OrderStatus, Side


@dataclass(frozen=True)
class Instrument:
    id: str  # canonical symbol, e.g. "EUR/USD", "BTC/USDT"
    instrument_class: InstrumentClass
    base_ccy: str
    quote_ccy: str
    tick_size: Decimal
    lot_size: Decimal
    # no broker/venue field — symbol mapping per broker lives in
    # broker_symbol_map (schema.py / design.md §2.2); Instrument stays
    # broker-agnostic.


@dataclass(frozen=True)
class Tick:
    instrument_id: str
    timestamp: datetime  # UTC, tz-aware
    bid: Decimal
    ask: Decimal
    bid_size: Decimal | None = None
    ask_size: Decimal | None = None


@dataclass(frozen=True)
class TargetPosition:
    strategy_id: str
    instrument_id: str
    native_size: Decimal  # signed: + long, - short; instrument-native units
    equity_value_gbp: Decimal  # normalized value in the fixed base currency
    timestamp: datetime


@dataclass
class Order:
    order_id: str  # UUID; also the idempotency key
    strategy_id: str
    instrument_id: str
    side: Side
    requested_qty: Decimal
    status: OrderStatus
    # set once broker acknowledges; many order_ids -> one broker_order_id when netted
    broker_order_id: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class Fill:
    fill_id: str
    order_id: str  # which internal order this fill is allocated to
    qty: Decimal
    price: Decimal
    fill_time: datetime


@dataclass
class Position:
    strategy_id: str
    instrument_id: str
    net_qty: Decimal
    avg_price: Decimal
    updated_at: datetime


@dataclass(frozen=True)
class ExecutionResult:
    """The feedback-loop payload (plan.md line 93-94): what actually happened
    to a requested trade, fed back to the strategy before its next on_tick
    call."""

    order_id: str
    status: OrderStatus
    filled_qty: Decimal
    avg_fill_price: Decimal | None
    rejection_reason: str | None  # populated when Portfolio/Risk shrank or rejected the request


__all__ = [
    "Instrument",
    "Tick",
    "TargetPosition",
    "Order",
    "Fill",
    "Position",
    "ExecutionResult",
]
