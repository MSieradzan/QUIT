"""Read-only FastAPI routes (design.md §3.7, plan.md decision 9, line 133).

Exactly the 6 routes `design.md` §3.7 freezes, no write routes — "monitoring never calls into
the trading engine" (`plan.md` line 133) means emergency controls stay a CLI surface (WP18),
never a dashboard endpoint. Each route is a thin read against `quant_common.schema` tables via
SQLAlchemy Core (no ORM, per `CLAUDE.md` §2), the same `select(...)` style `cli.py`/
`live_eval.py` already use.

**On-demand report, resolved with the user before implementation**: `design.md` §3.10 and
`PROGRESS.md`'s own WP16 acceptance criteria require reusing WP21's `quant_reporting.artifacts`
render functions for an "on-demand report" — not expressible as a 7th route without breaking
the "routes match §3.7 exactly" criterion. `GET /strategies/{id}/metrics` gains a `?format=html`
query param that renders `tear_sheet_html` instead of returning JSON — same route from the
table, no new endpoint.
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from datetime import datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from quant_common.schema import (
    broker_positions,
    fills,
    live_evaluation_metrics,
    orders,
    positions,
    risk_events,
    strategies,
)
from quant_common.types import Fill
from quant_evaluation.metrics import Metrics
from quant_reporting.artifacts import tear_sheet_html
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Connection

router = APIRouter()

_engine = create_engine(
    os.environ.get("DATABASE_URL", "postgresql+psycopg://quant:quant@localhost:5432/quant")
)


def get_connection() -> Iterator[Connection]:
    """Per-request connection dependency (`DATABASE_URL`, the same envvar convention
    `quant_data/registry.py`/`cli.py` already use). Tests override this via
    `app.dependency_overrides[get_connection]` to hand back the `pg_conn` transactional
    fixture instead (design.md §4)."""
    conn = _engine.connect()
    try:
        yield conn
    finally:
        conn.close()


class StrategyOut(BaseModel):
    id: str
    version: str
    enabled: bool
    stage: str


class PositionOut(BaseModel):
    strategy_id: str
    instrument_id: str
    net_qty: Decimal
    avg_price: Decimal
    updated_at: datetime


class LiveEvaluationMetricsOut(BaseModel):
    id: str
    strategy_id: str
    computed_at: datetime
    window_start: datetime
    window_end: datetime
    pnl: Decimal
    sharpe: Decimal | None
    sortino: Decimal | None
    max_drawdown: Decimal | None
    win_rate: Decimal | None


class BrokerPositionOut(BaseModel):
    instrument_id: str
    net_qty: Decimal
    as_of: datetime


class InstrumentPositionsOut(BaseModel):
    instrument_id: str
    strategy_positions: list[PositionOut]
    broker_position: BrokerPositionOut | None


class RiskEventOut(BaseModel):
    id: str
    scope: str
    reason: str
    action: str
    triggered_at: datetime
    cleared_at: datetime | None


class FillOut(BaseModel):
    fill_id: str
    order_id: str
    broker_fill_id: str | None
    qty: Decimal
    price: Decimal
    fill_time: datetime


class OrderOut(BaseModel):
    order_id: str
    strategy_id: str
    instrument_id: str
    side: str
    requested_qty: Decimal
    status: str
    broker_order_id: str | None
    created_at: datetime
    updated_at: datetime
    fills: list[FillOut]


@router.get("/strategies", response_model=list[StrategyOut])
def list_strategies(conn: Connection = Depends(get_connection)) -> Sequence[StrategyOut]:
    rows = conn.execute(select(strategies).order_by(strategies.c.id)).fetchall()
    return [
        StrategyOut(id=row.id, version=row.version, enabled=row.enabled, stage=row.stage)
        for row in rows
    ]


@router.get("/strategies/{strategy_id}/positions", response_model=list[PositionOut])
def get_strategy_positions(
    strategy_id: str, conn: Connection = Depends(get_connection)
) -> Sequence[PositionOut]:
    rows = conn.execute(
        select(positions)
        .where(positions.c.strategy_id == strategy_id)
        .order_by(positions.c.instrument_id)
    ).fetchall()
    return [
        PositionOut(
            strategy_id=row.strategy_id,
            instrument_id=row.instrument_id,
            net_qty=row.net_qty,
            avg_price=row.avg_price,
            updated_at=row.updated_at,
        )
        for row in rows
    ]


def _fills_for_strategy_window(
    conn: Connection, strategy_id: str, window_start: datetime, window_end: datetime
) -> list[Fill]:
    """Re-derives `live_eval.py`'s `_fills_in_window` query locally — that helper isn't
    exported, same "small precedented piece re-derived locally" pattern `sweep.py`/
    `live_eval.py` already established, rather than changing WP12's file for this WP."""
    join = fills.join(orders, fills.c.order_id == orders.c.order_id)
    rows = conn.execute(
        select(fills.c.fill_id, fills.c.order_id, fills.c.qty, fills.c.price, fills.c.fill_time)
        .select_from(join)
        .where(orders.c.strategy_id == strategy_id)
        .where(fills.c.fill_time >= window_start)
        .where(fills.c.fill_time < window_end)
        .order_by(fills.c.fill_time)
    ).fetchall()
    return [
        Fill(
            fill_id=row.fill_id,
            order_id=row.order_id,
            qty=row.qty,
            price=row.price,
            fill_time=row.fill_time,
        )
        for row in rows
    ]


@router.get("/strategies/{strategy_id}/metrics", response_model=None)
def get_strategy_metrics(
    strategy_id: str,
    format: Literal["json", "html"] = Query("json"),
    conn: Connection = Depends(get_connection),
) -> LiveEvaluationMetricsOut | HTMLResponse:
    row = conn.execute(
        select(live_evaluation_metrics)
        .where(live_evaluation_metrics.c.strategy_id == strategy_id)
        .order_by(live_evaluation_metrics.c.computed_at.desc())
        .limit(1)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="no live_evaluation_metrics row yet")

    if format == "html":
        metrics = Metrics(
            pnl=row.pnl,
            sharpe=float(row.sharpe) if row.sharpe is not None else 0.0,
            sortino=float(row.sortino) if row.sortino is not None else 0.0,
            max_drawdown=row.max_drawdown if row.max_drawdown is not None else Decimal(0),
            win_rate=float(row.win_rate) if row.win_rate is not None else 0.0,
        )
        trades = _fills_for_strategy_window(
            conn, strategy_id, row.window_start, row.window_end
        )
        return HTMLResponse(tear_sheet_html(metrics, trades))

    return LiveEvaluationMetricsOut(
        id=row.id,
        strategy_id=row.strategy_id,
        computed_at=row.computed_at,
        window_start=row.window_start,
        window_end=row.window_end,
        pnl=row.pnl,
        sharpe=row.sharpe,
        sortino=row.sortino,
        max_drawdown=row.max_drawdown,
        win_rate=row.win_rate,
    )


@router.get("/positions", response_model=list[InstrumentPositionsOut])
def list_positions(conn: Connection = Depends(get_connection)) -> Sequence[InstrumentPositionsOut]:
    """`positions` + `broker_positions` side by side, per instrument, for the reconciliation
    view (design.md §3.7's own description of this route)."""
    strategy_rows = conn.execute(select(positions).order_by(positions.c.instrument_id)).fetchall()
    broker_rows = conn.execute(select(broker_positions)).fetchall()

    by_instrument: dict[str, list[PositionOut]] = {}
    for row in strategy_rows:
        by_instrument.setdefault(row.instrument_id, []).append(
            PositionOut(
                strategy_id=row.strategy_id,
                instrument_id=row.instrument_id,
                net_qty=row.net_qty,
                avg_price=row.avg_price,
                updated_at=row.updated_at,
            )
        )

    broker_by_instrument: dict[str, BrokerPositionOut] = {
        row.instrument_id: BrokerPositionOut(
            instrument_id=row.instrument_id, net_qty=row.net_qty, as_of=row.as_of
        )
        for row in broker_rows
    }

    instrument_ids = sorted(set(by_instrument) | set(broker_by_instrument))
    return [
        InstrumentPositionsOut(
            instrument_id=instrument_id,
            strategy_positions=by_instrument.get(instrument_id, []),
            broker_position=broker_by_instrument.get(instrument_id),
        )
        for instrument_id in instrument_ids
    ]


@router.get("/risk/events", response_model=list[RiskEventOut])
def list_risk_events(conn: Connection = Depends(get_connection)) -> Sequence[RiskEventOut]:
    rows = conn.execute(select(risk_events).order_by(risk_events.c.triggered_at.desc())).fetchall()
    return [
        RiskEventOut(
            id=row.id,
            scope=row.scope,
            reason=row.reason,
            action=row.action,
            triggered_at=row.triggered_at,
            cleared_at=row.cleared_at,
        )
        for row in rows
    ]


@router.get("/orders", response_model=list[OrderOut])
def list_orders(
    strategy_id: str | None = Query(None),
    status: str | None = Query(None),
    conn: Connection = Depends(get_connection),
) -> Sequence[OrderOut]:
    stmt = select(orders)
    if strategy_id is not None:
        stmt = stmt.where(orders.c.strategy_id == strategy_id)
    if status is not None:
        stmt = stmt.where(orders.c.status == status)
    order_rows = conn.execute(stmt.order_by(orders.c.created_at.desc())).fetchall()

    result: list[OrderOut] = []
    for order_row in order_rows:
        fill_rows = conn.execute(
            select(fills)
            .where(fills.c.order_id == order_row.order_id)
            .order_by(fills.c.fill_time)
        ).fetchall()
        result.append(
            OrderOut(
                order_id=order_row.order_id,
                strategy_id=order_row.strategy_id,
                instrument_id=order_row.instrument_id,
                side=order_row.side,
                requested_qty=order_row.requested_qty,
                status=order_row.status,
                broker_order_id=order_row.broker_order_id,
                created_at=order_row.created_at,
                updated_at=order_row.updated_at,
                fills=[
                    FillOut(
                        fill_id=fill_row.fill_id,
                        order_id=fill_row.order_id,
                        broker_fill_id=fill_row.broker_fill_id,
                        qty=fill_row.qty,
                        price=fill_row.price,
                        fill_time=fill_row.fill_time,
                    )
                    for fill_row in fill_rows
                ],
            )
        )
    return result


__all__ = ["router"]
