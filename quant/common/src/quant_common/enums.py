"""Shared enums (design.md §2.1)."""

from enum import Enum


class InstrumentClass(Enum):
    FX = "fx"
    CRYPTO = "crypto"


class Side(Enum):
    BUY = "buy"
    SELL = "sell"


class OrderStatus(Enum):
    PENDING = "pending"
    PARTIAL = "partial"
    FILLED = "filled"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
