"""`IBKRBroker` (design.md §1/§3.6/§3.9, plan.md decision 8, task 4.1).

Implements the four `Broker` methods via `ib_async`. Connection lifecycle
(connect/disconnect/reconnect) is internal — not part of the `Broker`
surface, so it never leaks into Portfolio/Risk/loop.py; this class adds no
public method beyond what `Broker` (§3.2) already defines. Symbol
translation goes through `broker_symbol_map` (§2.2), joined with
`instruments` for the instrument class needed to pick a contract type —
never a hardcoded mapping.

The `ib_async.IB` client is accepted via an injectable factory
(`IBKRConfig.ib_factory`), the same constructor-level-injection pattern
`PaperBroker`/`PriceModel` already use for testability — so tests exercise
the real translation/mapping logic against a fake client, never a live IB
Gateway connection (`design.md` §4's "fake transport" testing principle).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Protocol

import ib_async as ibapi
from quant_common.enums import InstrumentClass
from quant_common.schema import broker_symbol_map
from quant_common.schema import instruments as instruments_table
from quant_common.types import Fill, Order, Position
from sqlalchemy import select
from sqlalchemy.engine import Connection

from quant_execution.broker import AccountState, Broker

BROKER_NAME = "ibkr"


class _EventLike(Protocol):
    def __iadd__(self, handler: Callable[..., None]) -> Any: ...


class IBClient(Protocol):
    """The subset of `ib_async.IB`'s surface `IBKRBroker` actually calls —
    lets tests inject a fake without a real IB Gateway connection, the same
    role `PriceModel` plays for `PaperBroker`."""

    execDetailsEvent: _EventLike

    def connect(self, host: str, port: int, clientId: int) -> object: ...
    def isConnected(self) -> bool: ...
    def placeOrder(self, contract: ibapi.Contract, order: ibapi.Order) -> ibapi.Trade: ...
    def cancelOrder(self, order: ibapi.Order) -> object: ...
    def positions(self) -> list[ibapi.Position]: ...
    def accountSummary(self) -> list[ibapi.AccountValue]: ...
    def openTrades(self) -> list[ibapi.Trade]: ...


@dataclass(frozen=True)
class IBKRConfig:
    host: str
    port: int
    client_id: int
    db_conn: Connection
    ib_factory: Callable[[], IBClient] = field(default=ibapi.IB)


class IBKRBroker(Broker):
    def __init__(self, config: IBKRConfig) -> None:
        self._config = config
        self._ib: IBClient = config.ib_factory()
        self._ib.connect(config.host, config.port, clientId=config.client_id)
        self._fill_callbacks: list[Callable[[Fill], None]] = []
        self._ib.execDetailsEvent += self._on_exec_details

    def place_order(self, order: Order) -> None:
        self._ensure_connected()
        if any(trade.order.orderRef == order.order_id for trade in self._ib.openTrades()):
            # Already placed at the broker under this order_id — a replay
            # after a restart/reconnect (design.md §4.3) is a no-op, not a
            # second broker order, the same idempotency `order_engine.py`
            # already gives order submission in-process.
            return
        broker_symbol, instrument_class = self._resolve_broker_symbol(order.instrument_id)
        contract = _build_contract(broker_symbol, instrument_class)
        ib_order = ibapi.MarketOrder(
            order.side.value.upper(), order.requested_qty, orderRef=order.order_id
        )
        self._ib.placeOrder(contract, ib_order)

    def cancel_order(self, order_id: str) -> None:
        self._ensure_connected()
        for trade in self._ib.openTrades():
            if trade.order.orderRef == order_id:
                self._ib.cancelOrder(trade.order)
                return

    def get_positions(self) -> list[Position]:
        self._ensure_connected()
        now = datetime.now(UTC)
        result: list[Position] = []
        for ib_position in self._ib.positions():
            broker_symbol = _contract_broker_symbol(ib_position.contract)
            instrument_id = self._resolve_instrument_id(broker_symbol)
            if instrument_id is None:
                continue
            result.append(
                Position(
                    # Broker-level positions have no per-strategy breakdown
                    # (design.md §2.2's separate, strategy-less
                    # `broker_positions` table) — same documented quirk
                    # PaperBroker.get_positions already carries.
                    strategy_id="",
                    instrument_id=instrument_id,
                    net_qty=(
                        ib_position.position if ib_position.position is not None else Decimal(0)
                    ),
                    avg_price=(
                        ib_position.avgCost if ib_position.avgCost is not None else Decimal(0)
                    ),
                    updated_at=now,
                )
            )
        return result

    def get_account_state(self) -> AccountState:
        self._ensure_connected()
        values = {v.tag: v.value for v in self._ib.accountSummary()}
        return AccountState(
            cash=Decimal(values.get("TotalCashValue", "0")),
            equity=Decimal(values.get("NetLiquidation", "0")),
            margin_used=Decimal(values.get("MaintMarginReq", "0")),
        )

    def on_fill(self, callback: Callable[[Fill], None]) -> None:
        self._fill_callbacks.append(callback)

    def _on_exec_details(self, trade: ibapi.Trade, fill: ibapi.Fill) -> None:
        fill_time = fill.time if fill.time.tzinfo is not None else fill.time.replace(tzinfo=UTC)
        domain_fill = Fill(
            fill_id=fill.execution.execId,
            order_id=trade.order.orderRef,
            qty=fill.execution.shares if fill.execution.shares is not None else Decimal(0),
            price=fill.execution.price if fill.execution.price is not None else Decimal(0),
            fill_time=fill_time,
        )
        for callback in self._fill_callbacks:
            callback(domain_fill)

    def _ensure_connected(self) -> None:
        """Reconnects before an operation if the client has dropped its
        connection (design.md §3.9/§4.3: connection lifecycle, including
        recovery, stays internal to this class, never part of `Broker`'s
        surface). A single reconnect attempt — if the broker is genuinely
        unreachable this still raises, so a caller (the orchestration loop)
        sees the failure rather than a silent no-op."""
        if not self._ib.isConnected():
            self._ib.connect(
                self._config.host, self._config.port, clientId=self._config.client_id
            )

    def _resolve_broker_symbol(self, instrument_id: str) -> tuple[str, InstrumentClass]:
        row = self._config.db_conn.execute(
            select(broker_symbol_map.c.broker_symbol, instruments_table.c.instrument_class)
            .select_from(
                broker_symbol_map.join(
                    instruments_table,
                    broker_symbol_map.c.instrument_id == instruments_table.c.id,
                )
            )
            .where(
                broker_symbol_map.c.instrument_id == instrument_id,
                broker_symbol_map.c.broker_name == BROKER_NAME,
            )
        ).fetchone()
        if row is None:
            raise KeyError(
                f"no broker_symbol_map entry for instrument_id={instrument_id!r}, "
                f"broker_name={BROKER_NAME!r}"
            )
        return row.broker_symbol, InstrumentClass(row.instrument_class)

    def _resolve_instrument_id(self, broker_symbol: str) -> str | None:
        row = self._config.db_conn.execute(
            select(broker_symbol_map.c.instrument_id).where(
                broker_symbol_map.c.broker_symbol == broker_symbol,
                broker_symbol_map.c.broker_name == BROKER_NAME,
            )
        ).fetchone()
        return row.instrument_id if row is not None else None


def _build_contract(broker_symbol: str, instrument_class: InstrumentClass) -> ibapi.Contract:
    if instrument_class is InstrumentClass.FX:
        return ibapi.Forex(broker_symbol)
    base, quote = broker_symbol.split("/")
    return ibapi.Crypto(base, "PAXOS", quote)


def _contract_broker_symbol(contract: ibapi.Contract) -> str:
    if contract.secType == "CASH":
        return f"{contract.symbol}{contract.currency}"
    return f"{contract.symbol}/{contract.currency}"


__all__ = ["IBClient", "IBKRConfig", "IBKRBroker", "BROKER_NAME"]
