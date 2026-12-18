"""Fixtures for WP15's `IBKRBroker` fault-tolerance suite (design.md
§4/§4.3). The test double itself lives in `ibkr_fakes.py`, not here, so test
files can import it directly for type hints.
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from ibkr_fakes import FaultyFakeIB
from quant_common.enums import InstrumentClass
from quant_common.schema import broker_symbol_map
from quant_common.schema import instruments as instruments_table
from quant_execution.brokers.ibkr import IBKRBroker, IBKRConfig


@pytest.fixture
def fake_ib() -> FaultyFakeIB:
    return FaultyFakeIB()


@pytest.fixture
def broker_factory(pg_conn: Any) -> Callable[[FaultyFakeIB], IBKRBroker]:
    """Returns a factory building a *fresh* `IBKRBroker` against a given fake
    client — standing in for "the process restarted" or "a new connection
    cycle began," since a fresh instance carries no in-memory history from
    any broker built before it."""

    def _make(fake: FaultyFakeIB) -> IBKRBroker:
        config = IBKRConfig(
            host="127.0.0.1", port=7497, client_id=1, db_conn=pg_conn, ib_factory=lambda: fake
        )
        return IBKRBroker(config)

    return _make


@pytest.fixture
def eurusd_mapping(pg_conn: Any) -> str:
    """Seeds a real `instruments` + `broker_symbol_map` row for `EUR/USD`,
    the same minimal fixture data `test_ibkr.py` seeds per-test, so symbol
    translation is exercised against the real schema here too."""
    instrument_id = "EUR/USD"
    pg_conn.execute(
        instruments_table.insert().values(
            id=instrument_id,
            instrument_class=InstrumentClass.FX.value,
            base_ccy="EUR",
            quote_ccy="USD",
            tick_size=Decimal("0.00001"),
            lot_size=Decimal("1"),
        )
    )
    pg_conn.execute(
        broker_symbol_map.insert().values(
            instrument_id=instrument_id,
            broker_name="ibkr",
            broker_symbol="EURUSD",
        )
    )
    return instrument_id
