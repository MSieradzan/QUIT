"""`Broker` abstract interface + `AccountState` (design.md §3.2, plan.md
decision 8).

Used unmodified by `PaperBroker` (Phase 3, brokers/paper.py) and later
`IBKRBroker` (Phase 4, brokers/ibkr.py — WP13). Broker-specific quirks
(injectable noise/delay, independent price modelling, connection
lifecycle) stay in each concrete class's own constructor, never here.
"""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from quant_common.types import Fill, Order, Position


class Broker(ABC):
    @abstractmethod
    def place_order(self, order: Order) -> None: ...

    @abstractmethod
    def cancel_order(self, order_id: str) -> None: ...

    @abstractmethod
    def get_positions(self) -> list[Position]: ...

    @abstractmethod
    def get_account_state(self) -> "AccountState": ...

    @abstractmethod
    def on_fill(self, callback: Callable[[Fill], None]) -> None:
        """Registers a callback invoked whenever a fill is received."""
        ...


@dataclass(frozen=True)
class AccountState:
    cash: Decimal
    equity: Decimal
    margin_used: Decimal


__all__ = ["Broker", "AccountState"]
