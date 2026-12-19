"""Postgres-backed instrument registry tests (design.md §2.2), against the
root `pg_conn` transactional fixture."""

from decimal import Decimal

from quant_common.enums import InstrumentClass
from quant_common.testing import make_instrument
from quant_data import registry


def test_get_instrument_returns_none_when_missing(pg_conn) -> None:
    assert registry.get_instrument(pg_conn, "DOES/NOTEXIST") is None


def test_upsert_then_get_round_trips(pg_conn) -> None:
    instrument = make_instrument(id="GBP/USD", base_ccy="GBP")

    registry.upsert_instrument(pg_conn, instrument)
    fetched = registry.get_instrument(pg_conn, "GBP/USD")

    assert fetched == instrument


def test_upsert_updates_existing_row_in_place(pg_conn) -> None:
    original = make_instrument(id="GBP/USD", base_ccy="GBP", tick_size=Decimal("0.00001"))
    registry.upsert_instrument(pg_conn, original)

    updated = make_instrument(id="GBP/USD", base_ccy="GBP", tick_size=Decimal("0.0001"))
    registry.upsert_instrument(pg_conn, updated)

    assert registry.get_instrument(pg_conn, "GBP/USD") == updated
    assert len(registry.list_instruments(pg_conn)) == 1


def test_list_instruments_returns_every_registered_instrument(pg_conn) -> None:
    fx = make_instrument(id="GBP/USD", base_ccy="GBP")
    crypto = make_instrument(
        id="ETH/USDT", instrument_class=InstrumentClass.CRYPTO, base_ccy="ETH", quote_ccy="USDT"
    )
    registry.upsert_instrument(pg_conn, fx)
    registry.upsert_instrument(pg_conn, crypto)

    ids = {i.id for i in registry.list_instruments(pg_conn)}

    assert ids == {"GBP/USD", "ETH/USDT"}


def test_seed_default_instruments_registers_fx_and_crypto(pg_conn) -> None:
    registry.seed_default_instruments(pg_conn)

    instruments = {i.id: i for i in registry.list_instruments(pg_conn)}

    assert instruments["EUR/USD"].instrument_class is InstrumentClass.FX
    assert instruments["BTC/USDT"].instrument_class is InstrumentClass.CRYPTO


def test_seed_default_instruments_includes_wp20_scale_out_additions(pg_conn) -> None:
    registry.seed_default_instruments(pg_conn)

    instruments = {i.id: i for i in registry.list_instruments(pg_conn)}

    assert instruments["GBP/USD"].instrument_class is InstrumentClass.FX
    assert instruments["ETH/USDT"].instrument_class is InstrumentClass.CRYPTO
