"""`IBClient` fault-injection test double for WP15's `IBKRBroker`
fault-tolerance suite (design.md §4/§4.3). A plain module (not `conftest.py`)
so test files can import `FaultyFakeIB` directly for type hints without
relying on pytest's fixture-injection machinery; the fixtures that wrap it
live in `conftest.py`. Self-contained — not imported from WP13's
`test_ibkr.py` — so this suite has no cross-file coupling to that module's
own test double.
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import ib_async as ibapi


class _FakeEvent:
    def __init__(self) -> None:
        self._handlers: list[Callable[..., None]] = []

    def __iadd__(self, handler: Callable[..., None]) -> _FakeEvent:
        self._handlers.append(handler)
        return self

    def emit(self, *args: Any) -> None:
        for handler in self._handlers:
            handler(*args)


class FaultyFakeIB:
    """`IBClient` double with connection-fault injection: `raise_on_connect`
    simulates a broker that refuses a (re)connect attempt; `disconnect_now`
    simulates a connection drop without an explicit broker-side signal, the
    way a real network blip would just leave `isConnected()` false."""

    def __init__(self) -> None:
        self.execDetailsEvent = _FakeEvent()
        self.connect_calls: list[tuple[str, int, int]] = []
        self.raise_on_connect: Exception | None = None
        self._connected = False
        self.placed: list[tuple[ibapi.Contract, ibapi.Order]] = []
        self.cancelled: list[ibapi.Order] = []
        self._open_trades: list[ibapi.Trade] = []
        self.fake_positions: list[ibapi.Position] = []
        self.fake_account_values: list[ibapi.AccountValue] = []

    def seed_open_trade(self, order_ref: str) -> None:
        contract = ibapi.Forex("EURUSD")
        order = ibapi.MarketOrder("BUY", Decimal("1"), orderRef=order_ref)
        self._open_trades.append(ibapi.Trade(contract=contract, order=order))

    def connect(self, host: str, port: int, clientId: int) -> None:
        if self.raise_on_connect is not None:
            raise self.raise_on_connect
        self.connect_calls.append((host, port, clientId))
        self._connected = True

    def isConnected(self) -> bool:
        return self._connected

    def disconnect_now(self) -> None:
        """Test helper, not part of `IBClient`: flips the connection state
        without going through `connect`/`disconnect`."""
        self._connected = False

    def placeOrder(self, contract: ibapi.Contract, order: ibapi.Order) -> ibapi.Trade:
        self.placed.append((contract, order))
        trade = ibapi.Trade(contract=contract, order=order)
        self._open_trades.append(trade)
        return trade

    def cancelOrder(self, order: ibapi.Order) -> None:
        self.cancelled.append(order)
        self._open_trades = [t for t in self._open_trades if t.order is not order]

    def positions(self) -> list[ibapi.Position]:
        return self.fake_positions

    def accountSummary(self) -> list[ibapi.AccountValue]:
        return self.fake_account_values

    def openTrades(self) -> list[ibapi.Trade]:
        return self._open_trades
