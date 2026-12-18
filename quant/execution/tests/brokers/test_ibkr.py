"""`IBKRBroker` tests (design.md §1/§3.6) — exercised against a `FakeIB`
test double (no real IB Gateway, matching `design.md` §4's "fake transport"
testing principle for brokers) and the real `broker_symbol_map`/
`instruments` tables via the `pg_conn` fixture, so symbol translation is
tested against the real schema, not a mock of it.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import ib_async as ibapi
import pytest
from quant_common.enums import InstrumentClass, Side
from quant_common.schema import broker_symbol_map
from quant_common.schema import instruments as instruments_table
from quant_common.testing import make_order
from quant_execution.broker import AccountState
from quant_execution.brokers.ibkr import IBKRBroker, IBKRConfig


class _FakeEvent:
    def __init__(self) -> None:
        self._handlers: list[Callable[..., None]] = []

    def __iadd__(self, handler: Callable[..., None]) -> "_FakeEvent":
        self._handlers.append(handler)
        return self

    def emit(self, *args: Any) -> None:
        for handler in self._handlers:
            handler(*args)


class FakeIB:
    """`IBClient` test double: records calls, never touches the network."""

    def __init__(self) -> None:
        self.execDetailsEvent = _FakeEvent()
        self.connected_with: tuple[str, int, int] | None = None
        self.placed: list[tuple[ibapi.Contract, ibapi.Order]] = []
        self.cancelled: list[ibapi.Order] = []
        self._open_trades: list[ibapi.Trade] = []
        self.fake_positions: list[ibapi.Position] = []
        self.fake_account_values: list[ibapi.AccountValue] = []
        self._connected = False

    def connect(self, host: str, port: int, clientId: int) -> None:
        self.connected_with = (host, port, clientId)
        self._connected = True

    def isConnected(self) -> bool:
        return self._connected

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


def _seed_instrument(pg_conn: Any, instrument_id: str, instrument_class: InstrumentClass) -> None:
    pg_conn.execute(
        instruments_table.insert().values(
            id=instrument_id,
            instrument_class=instrument_class.value,
            base_ccy=instrument_id.split("/")[0],
            quote_ccy=instrument_id.split("/")[1],
            tick_size=Decimal("0.00001"),
            lot_size=Decimal("1"),
        )
    )


def _seed_mapping(pg_conn: Any, instrument_id: str, broker_symbol: str) -> None:
    pg_conn.execute(
        broker_symbol_map.insert().values(
            instrument_id=instrument_id,
            broker_name="ibkr",
            broker_symbol=broker_symbol,
        )
    )


def _broker(pg_conn: Any, fake: FakeIB) -> IBKRBroker:
    config = IBKRConfig(
        host="127.0.0.1", port=7497, client_id=1, db_conn=pg_conn, ib_factory=lambda: fake
    )
    return IBKRBroker(config)


def test_connects_on_construction(pg_conn: Any) -> None:
    fake = FakeIB()
    _broker(pg_conn, fake)
    assert fake.connected_with == ("127.0.0.1", 7497, 1)


def test_place_order_resolves_fx_contract_and_stamps_order_ref(pg_conn: Any) -> None:
    _seed_instrument(pg_conn, "EUR/USD", InstrumentClass.FX)
    _seed_mapping(pg_conn, "EUR/USD", "EURUSD")
    fake = FakeIB()
    broker = _broker(pg_conn, fake)
    order = make_order(instrument_id="EUR/USD", side=Side.BUY, requested_qty=Decimal("10000"))

    broker.place_order(order)

    assert len(fake.placed) == 1
    contract, ib_order = fake.placed[0]
    assert contract.secType == "CASH"
    assert contract.symbol == "EUR"
    assert contract.currency == "USD"
    assert ib_order.action == "BUY"
    assert ib_order.totalQuantity == Decimal("10000")
    assert ib_order.orderRef == order.order_id


def test_place_order_resolves_crypto_contract(pg_conn: Any) -> None:
    _seed_instrument(pg_conn, "BTC/USDT", InstrumentClass.CRYPTO)
    _seed_mapping(pg_conn, "BTC/USDT", "BTC/USDT")
    fake = FakeIB()
    broker = _broker(pg_conn, fake)
    order = make_order(instrument_id="BTC/USDT", side=Side.SELL, requested_qty=Decimal("0.5"))

    broker.place_order(order)

    contract, ib_order = fake.placed[0]
    assert contract.secType == "CRYPTO"
    assert contract.symbol == "BTC"
    assert contract.currency == "USDT"
    assert ib_order.action == "SELL"


def test_place_order_raises_without_mapping(pg_conn: Any) -> None:
    _seed_instrument(pg_conn, "EUR/USD", InstrumentClass.FX)
    fake = FakeIB()
    broker = _broker(pg_conn, fake)
    order = make_order(instrument_id="EUR/USD")

    with pytest.raises(KeyError):
        broker.place_order(order)


def test_cancel_order_cancels_matching_open_trade_and_noops_otherwise(pg_conn: Any) -> None:
    _seed_instrument(pg_conn, "EUR/USD", InstrumentClass.FX)
    _seed_mapping(pg_conn, "EUR/USD", "EURUSD")
    fake = FakeIB()
    broker = _broker(pg_conn, fake)
    order = make_order(instrument_id="EUR/USD")
    broker.place_order(order)

    broker.cancel_order("no-such-order-id")
    assert fake.cancelled == []

    broker.cancel_order(order.order_id)
    assert len(fake.cancelled) == 1
    assert fake.openTrades() == []


def test_get_positions_maps_known_symbol_and_skips_unknown(pg_conn: Any) -> None:
    _seed_instrument(pg_conn, "EUR/USD", InstrumentClass.FX)
    _seed_mapping(pg_conn, "EUR/USD", "EURUSD")
    fake = FakeIB()
    fake.fake_positions = [
        ibapi.Position(
            account="U1",
            contract=ibapi.Forex("EURUSD"),
            position=Decimal("5000"),
            avgCost=Decimal("1.10000"),
        ),
        ibapi.Position(
            account="U1",
            contract=ibapi.Forex("GBPUSD"),
            position=Decimal("100"),
            avgCost=Decimal("1.30000"),
        ),
    ]
    broker = _broker(pg_conn, fake)

    positions = broker.get_positions()

    assert len(positions) == 1
    assert positions[0].instrument_id == "EUR/USD"
    assert positions[0].net_qty == Decimal("5000")
    assert positions[0].avg_price == Decimal("1.10000")
    assert positions[0].strategy_id == ""


def test_get_account_state_maps_tags(pg_conn: Any) -> None:
    fake = FakeIB()
    fake.fake_account_values = [
        ibapi.AccountValue(
            account="U1", tag="TotalCashValue", value="1000.50", currency="GBP", modelCode=""
        ),
        ibapi.AccountValue(
            account="U1", tag="NetLiquidation", value="2000.75", currency="GBP", modelCode=""
        ),
        ibapi.AccountValue(
            account="U1", tag="MaintMarginReq", value="50.00", currency="GBP", modelCode=""
        ),
    ]
    broker = _broker(pg_conn, fake)

    state = broker.get_account_state()

    assert state == AccountState(
        cash=Decimal("1000.50"), equity=Decimal("2000.75"), margin_used=Decimal("50.00")
    )


def test_on_fill_receives_mapped_fill(pg_conn: Any) -> None:
    fake = FakeIB()
    broker = _broker(pg_conn, fake)
    received: list[Any] = []
    broker.on_fill(received.append)

    contract = ibapi.Forex("EURUSD")
    order = ibapi.MarketOrder("BUY", Decimal("10000"), orderRef="order-xyz")
    trade = ibapi.Trade(contract=contract, order=order)
    execution = ibapi.Execution(
        execId="exec-1",
        shares=Decimal("10000"),
        price=Decimal("1.10050"),
        time=datetime.now(UTC),
    )
    fill = ibapi.Fill(
        contract=contract,
        execution=execution,
        commissionReport=ibapi.CommissionReport(),
        time=datetime.now(UTC),
    )

    fake.execDetailsEvent.emit(trade, fill)

    assert len(received) == 1
    assert received[0].order_id == "order-xyz"
    assert received[0].qty == Decimal("10000")
    assert received[0].price == Decimal("1.10050")
    assert received[0].fill_time.tzinfo is not None
