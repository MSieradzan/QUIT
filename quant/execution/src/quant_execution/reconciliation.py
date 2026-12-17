"""Postgres-vs-broker position reconciliation (design.md §3.6, plan.md decision 8).

Free functions, not a class — matching the shape design.md §3.6 actually shows (unlike
`Portfolio`/`Risk` in §3.3, this block has no `self`). `reconcile`/`higher_risk_figure` are
pure and DB-free; `record_discrepancies`/`get_open_discrepancies`/`resolve` need Postgres
access to persist into `reconciliation_log` (already created by WP0's
`0001_initial_schema` migration — no new migration needed here), so they take a leading
`conn: Connection`, the same convention `quant_data/registry.py`'s free functions already
use for DB-touching operations design.md's abbreviated signatures don't show.

Wiring this into the live orchestration loop (calling `reconcile` periodically against
real `positions`/broker state, or feeding `higher_risk_figure` into the risk engine's own
`check()`) is deliberately out of scope here — that's WP11/WP19's job, the same way WP8
left persisting `orders`/`fills` rows to the orchestration loop rather than building it
into `order_engine.py` itself.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from quant_common.enums import Side
from quant_common.schema import reconciliation_log
from quant_common.types import Position
from sqlalchemy.engine import Connection


@dataclass(frozen=True)
class Discrepancy:
    instrument_id: str
    postgres_qty: Decimal
    broker_qty: Decimal


def reconcile(positions: list[Position], broker_positions: list[Position]) -> list[Discrepancy]:
    """Sums `positions` (virtual, per-strategy — several rows may share an
    `instrument_id` across strategies) by instrument to get one Postgres-side figure,
    compares it against `broker_positions` (the broker's own strategy-less positions, one
    row per instrument). An instrument missing from either side is compared against an
    implicit zero on that side. Exact `Decimal` inequality — both figures are
    ledger-derived, not noisy measurements, so no tolerance band."""
    postgres_by_instrument: dict[str, Decimal] = defaultdict(lambda: Decimal(0))
    for position in positions:
        postgres_by_instrument[position.instrument_id] += position.net_qty

    broker_by_instrument: dict[str, Decimal] = {
        position.instrument_id: position.net_qty for position in broker_positions
    }

    instrument_ids = set(postgres_by_instrument) | set(broker_by_instrument)
    discrepancies = []
    for instrument_id in sorted(instrument_ids):
        postgres_qty = postgres_by_instrument.get(instrument_id, Decimal(0))
        broker_qty = broker_by_instrument.get(instrument_id, Decimal(0))
        if postgres_qty != broker_qty:
            discrepancies.append(
                Discrepancy(
                    instrument_id=instrument_id,
                    postgres_qty=postgres_qty,
                    broker_qty=broker_qty,
                )
            )
    return discrepancies


def higher_risk_figure(discrepancy: Discrepancy, side: Side) -> Decimal:
    """Returns whichever of postgres_qty/broker_qty implies the larger exposure on the
    given side — the figure risk/sizing code must use while unresolved (plan.md decision
    8, line 280). `side` is the side of the order being sized: BUY takes the more-long
    (larger) figure, since that's the one that makes a new buy look riskiest against a
    long exposure cap; SELL takes the more-short (smaller) figure, symmetrically."""
    if side is Side.BUY:
        return max(discrepancy.postgres_qty, discrepancy.broker_qty)
    return min(discrepancy.postgres_qty, discrepancy.broker_qty)


def record_discrepancies(
    conn: Connection, discrepancies: Sequence[Discrepancy], detected_at: datetime
) -> list[str]:
    """Inserts one new `reconciliation_log` row per discrepancy, unresolved. Returns the
    generated ids, in the same order as `discrepancies`."""
    ids: list[str] = []
    for discrepancy in discrepancies:
        discrepancy_id = str(uuid4())
        ids.append(discrepancy_id)
        conn.execute(
            reconciliation_log.insert().values(
                id=discrepancy_id,
                instrument_id=discrepancy.instrument_id,
                postgres_qty=discrepancy.postgres_qty,
                broker_qty=discrepancy.broker_qty,
                discrepancy=discrepancy.broker_qty - discrepancy.postgres_qty,
                resolved=False,
                detected_at=detected_at,
                resolved_at=None,
            )
        )
    return ids


def get_open_discrepancies(conn: Connection) -> list[tuple[str, Discrepancy]]:
    """Reads every unresolved `reconciliation_log` row, returning `(id, Discrepancy)`
    pairs — the id is what a caller later passes to `resolve`."""
    rows = conn.execute(
        reconciliation_log.select().where(reconciliation_log.c.resolved.is_(False))
    ).fetchall()
    return [(row.id, _row_to_discrepancy(row)) for row in rows]


def resolve(conn: Connection, discrepancy_id: str) -> None:
    """Marks `reconciliation_log.resolved = true` and stamps `resolved_at` for the given
    row (design.md §3.6)."""
    conn.execute(
        reconciliation_log.update()
        .where(reconciliation_log.c.id == discrepancy_id)
        .values(resolved=True, resolved_at=datetime.now(UTC))
    )


def _row_to_discrepancy(row: Any) -> Discrepancy:
    return Discrepancy(
        instrument_id=row.instrument_id,
        postgres_qty=Decimal(row.postgres_qty),
        broker_qty=Decimal(row.broker_qty),
    )


__all__ = [
    "Discrepancy",
    "reconcile",
    "higher_risk_figure",
    "record_discrepancies",
    "get_open_discrepancies",
    "resolve",
]
