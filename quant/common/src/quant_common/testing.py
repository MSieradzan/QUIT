"""Factory helpers for building `types.py` dataclasses in tests (design.md
§4). Every module's tests import these instead of constructing dataclasses
by hand, so test data doesn't drift module to module.

Each factory takes `**overrides` so a test can hold everything fixed except
the one field it's actually exercising.
"""

from datetime import UTC, datetime
from decimal import Decimal

from quant_common.enums import InstrumentClass, OrderStatus, Side
from quant_common.types import (
    ExecutionResult,
    Fill,
    Instrument,
    Order,
    Position,
    TargetPosition,
    Tick,
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def make_instrument(**overrides: object) -> Instrument:
    defaults: dict[str, object] = {
        "id": "EUR/USD",
        "instrument_class": InstrumentClass.FX,
        "base_ccy": "EUR",
        "quote_ccy": "USD",
        "tick_size": Decimal("0.00001"),
        "lot_size": Decimal("1000"),
    }
    defaults.update(overrides)
    return Instrument(**defaults)  # type: ignore[arg-type]


def make_tick(**overrides: object) -> Tick:
    defaults: dict[str, object] = {
        "instrument_id": "EUR/USD",
        "timestamp": _utcnow(),
        "bid": Decimal("1.10000"),
        "ask": Decimal("1.10010"),
        "bid_size": Decimal("1000000"),
        "ask_size": Decimal("1000000"),
    }
    defaults.update(overrides)
    return Tick(**defaults)  # type: ignore[arg-type]


def make_target_position(**overrides: object) -> TargetPosition:
    defaults: dict[str, object] = {
        "strategy_id": "ma-vol-eurusd",
        "instrument_id": "EUR/USD",
        "native_size": Decimal("10000"),
        "equity_value_gbp": Decimal("500.00"),
        "timestamp": _utcnow(),
    }
    defaults.update(overrides)
    return TargetPosition(**defaults)  # type: ignore[arg-type]


def make_order(**overrides: object) -> Order:
    now = _utcnow()
    defaults: dict[str, object] = {
        "order_id": "00000000-0000-0000-0000-000000000001",
        "strategy_id": "ma-vol-eurusd",
        "instrument_id": "EUR/USD",
        "side": Side.BUY,
        "requested_qty": Decimal("10000"),
        "status": OrderStatus.PENDING,
        "broker_order_id": None,
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(overrides)
    return Order(**defaults)  # type: ignore[arg-type]


def make_fill(**overrides: object) -> Fill:
    defaults: dict[str, object] = {
        "fill_id": "00000000-0000-0000-0000-000000000002",
        "order_id": "00000000-0000-0000-0000-000000000001",
        "qty": Decimal("10000"),
        "price": Decimal("1.10005"),
        "fill_time": _utcnow(),
    }
    defaults.update(overrides)
    return Fill(**defaults)  # type: ignore[arg-type]


def make_position(**overrides: object) -> Position:
    defaults: dict[str, object] = {
        "strategy_id": "ma-vol-eurusd",
        "instrument_id": "EUR/USD",
        "net_qty": Decimal("10000"),
        "avg_price": Decimal("1.10005"),
        "updated_at": _utcnow(),
    }
    defaults.update(overrides)
    return Position(**defaults)  # type: ignore[arg-type]


def make_execution_result(**overrides: object) -> ExecutionResult:
    defaults: dict[str, object] = {
        "order_id": "00000000-0000-0000-0000-000000000001",
        "status": OrderStatus.FILLED,
        "filled_qty": Decimal("10000"),
        "avg_fill_price": Decimal("1.10005"),
        "rejection_reason": None,
    }
    defaults.update(overrides)
    return ExecutionResult(**defaults)  # type: ignore[arg-type]
