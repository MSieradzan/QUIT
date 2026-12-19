"""Postgres-backed instrument registry (design.md §2.2 `instruments` table,
plan.md task 2.2).

A thin mapping layer over `quant_common.schema.instruments` — reads/writes
go through a `Connection` the caller provides (same pattern as the
`pg_conn` test fixture), so this module never owns connection lifecycle
itself.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from quant_common.enums import InstrumentClass
from quant_common.schema import instruments
from quant_common.types import Instrument
from sqlalchemy.engine import Connection


def upsert_instrument(conn: Connection, instrument: Instrument) -> None:
    """Inserts `instrument`, or updates it in place if its id already exists."""
    values = {
        "id": instrument.id,
        "instrument_class": instrument.instrument_class.value,
        "base_ccy": instrument.base_ccy,
        "quote_ccy": instrument.quote_ccy,
        "tick_size": instrument.tick_size,
        "lot_size": instrument.lot_size,
    }
    if get_instrument(conn, instrument.id) is None:
        conn.execute(instruments.insert().values(**values))
    else:
        conn.execute(instruments.update().where(instruments.c.id == instrument.id).values(**values))


def get_instrument(conn: Connection, instrument_id: str) -> Instrument | None:
    row = conn.execute(instruments.select().where(instruments.c.id == instrument_id)).fetchone()
    return _row_to_instrument(row) if row is not None else None


def list_instruments(conn: Connection) -> list[Instrument]:
    rows = conn.execute(instruments.select()).fetchall()
    return [_row_to_instrument(row) for row in rows]


def _row_to_instrument(row: Any) -> Instrument:
    return Instrument(
        id=row.id,
        instrument_class=InstrumentClass(row.instrument_class),
        base_ccy=row.base_ccy,
        quote_ccy=row.quote_ccy,
        tick_size=Decimal(row.tick_size),
        lot_size=Decimal(row.lot_size),
    )


DEFAULT_INSTRUMENTS: tuple[Instrument, ...] = (
    Instrument(
        id="EUR/USD",
        instrument_class=InstrumentClass.FX,
        base_ccy="EUR",
        quote_ccy="USD",
        tick_size=Decimal("0.00001"),
        lot_size=Decimal("1000"),
    ),
    Instrument(
        id="BTC/USDT",
        instrument_class=InstrumentClass.CRYPTO,
        base_ccy="BTC",
        quote_ccy="USDT",
        tick_size=Decimal("0.01"),
        lot_size=Decimal("0.0001"),
    ),
    Instrument(
        id="GBP/USD",
        instrument_class=InstrumentClass.FX,
        base_ccy="GBP",
        quote_ccy="USD",
        tick_size=Decimal("0.00001"),
        lot_size=Decimal("1000"),
    ),
    Instrument(
        id="ETH/USDT",
        instrument_class=InstrumentClass.CRYPTO,
        base_ccy="ETH",
        quote_ccy="USDT",
        tick_size=Decimal("0.01"),
        lot_size=Decimal("0.001"),
    ),
)


def seed_default_instruments(conn: Connection) -> None:
    """Registers the baseline + scale-out FX/crypto instruments (plan.md
    task 2.2's "at least one FX pair + one crypto instrument", extended by
    WP20's "more instruments", design.md §5)."""
    for instrument in DEFAULT_INSTRUMENTS:
        upsert_instrument(conn, instrument)


__all__ = [
    "upsert_instrument",
    "get_instrument",
    "list_instruments",
    "DEFAULT_INSTRUMENTS",
    "seed_default_instruments",
]
