"""Live/paper-trading periodic metrics computation (design.md §1/§5, plan.md task 3.9).

`design.md` doesn't freeze a signature for this WP the way §3.1-§3.3 do for
WP3/WP8/WP9/WP10/WP11 — same situation WP7/WP9/WP10/WP14/WP21 were already in, each designing
the shape themselves against already-frozen interfaces. This module computes a
`quant_evaluation.metrics.Metrics` over a strategy's `fills` in a given window and writes one
row to `live_evaluation_metrics` (design.md §2.2). `compute_live_metrics` (pure read, no
write) is split from `record_live_metrics` (the write) the same way
`quant_execution.reconciliation`'s `reconcile()`/`record_discrepancies()` already split pure
computation from persistence.

**No live equity-curve table exists for the live/paper path** (only `fills`, via `orders`),
so the same "trades-derived equity curve" convention `quant_reporting.mlflow_sink` and
`research/sweep.py`'s own local `_metrics_from_backtest` already use independently is
re-derived here: fills in the window are sorted by `fill_time`, paired into round trips, and
turned into a cumulative gross-P&L curve. `pnl` is the curve's final value; `sharpe`/`sortino`
run over the curve's tick-to-tick deltas; `max_drawdown` runs over the curve itself;
`win_rate` runs directly over the window's fills via `quant_evaluation.metrics.win_rate`.
`markouts` is left `None` — no horizon is specified anywhere for the live path, same as
`sweep.py`'s own `_metrics_from_backtest` leaving it unset.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from quant_common.schema import fills, live_evaluation_metrics, orders
from quant_common.types import Fill
from quant_evaluation.metrics import Metrics, max_drawdown, sharpe, sortino, win_rate
from sqlalchemy import select
from sqlalchemy.engine import Connection

_ZERO = Decimal(0)


def _fills_in_window(
    conn: Connection, strategy_id: str, window_start: datetime, window_end: datetime
) -> list[Fill]:
    """Every `fills` row belonging to `strategy_id` (via its `orders.strategy_id`) with
    `fill_time` in `[window_start, window_end)` — half-open, the same convention
    `Replay.get_ticks`/WP7's walk-forward slicing already use — ordered chronologically."""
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
            qty=Decimal(row.qty),
            price=Decimal(row.price),
            fill_time=row.fill_time,
        )
        for row in rows
    ]


def _equity_curve(window_fills: list[Fill]) -> list[Decimal]:
    """Cumulative gross P&L over consecutive round-trip pairs of `window_fills` (already
    sorted by `fill_time`) — the same trades-derived-curve convention
    `quant_reporting.mlflow_sink` and `research/sweep.py` already use independently. A
    trailing unpaired fill is dropped, same as `quant_evaluation.metrics._round_trips`."""
    curve: list[Decimal] = []
    running = _ZERO
    for i in range(0, len(window_fills) - 1, 2):
        entry, exit_ = window_fills[i], window_fills[i + 1]
        running += (exit_.price - entry.price) * entry.qty
        curve.append(running)
    return curve


def compute_live_metrics(
    conn: Connection, strategy_id: str, window_start: datetime, window_end: datetime
) -> Metrics:
    """Computes `Metrics` for `strategy_id` over `[window_start, window_end)` from the
    strategy's `fills` in that window. Never raises on an empty window — returns all-zero
    `Metrics`, matching `quant_evaluation.metrics`'s own "never raises on empty input"
    convention."""
    window_fills = _fills_in_window(conn, strategy_id, window_start, window_end)
    curve = _equity_curve(window_fills)
    pnl = curve[-1] if curve else _ZERO
    returns = [curve[i] - curve[i - 1] for i in range(1, len(curve))]
    return Metrics(
        pnl=pnl,
        sharpe=sharpe(returns),
        sortino=sortino(returns),
        max_drawdown=max_drawdown(curve),
        win_rate=win_rate(window_fills),
    )


def record_live_metrics(
    conn: Connection,
    strategy_id: str,
    window_start: datetime,
    window_end: datetime,
    metrics: Metrics,
    computed_at: datetime,
) -> str:
    """Inserts one `live_evaluation_metrics` row (design.md §2.2) and returns its id.
    `metrics` jsonb is left `{}` — the table's open-ended catch-all isn't populated since
    `markouts`/cost-stress aren't computed by `compute_live_metrics`. `sharpe`/`sortino`/
    `win_rate` are cast to `Decimal` at this Postgres-numeric-column boundary — `Metrics`
    itself carries them as `float` per `quant_evaluation.metrics`'s frozen signature."""
    row_id = str(uuid4())
    conn.execute(
        live_evaluation_metrics.insert().values(
            id=row_id,
            strategy_id=strategy_id,
            computed_at=computed_at,
            window_start=window_start,
            window_end=window_end,
            pnl=metrics.pnl,
            sharpe=Decimal(str(metrics.sharpe)),
            sortino=Decimal(str(metrics.sortino)),
            max_drawdown=metrics.max_drawdown,
            win_rate=Decimal(str(metrics.win_rate)),
            metrics={},
        )
    )
    return row_id


def run_live_evaluation(
    conn: Connection, strategy_id: str, window_start: datetime, window_end: datetime
) -> str:
    """`compute_live_metrics` + `record_live_metrics` in one call — the one entry point the
    CLI's `evaluate` subcommand (and any future periodic trigger, e.g. a cron job) needs."""
    computed_at = datetime.now(UTC)
    metrics = compute_live_metrics(conn, strategy_id, window_start, window_end)
    return record_live_metrics(conn, strategy_id, window_start, window_end, metrics, computed_at)


__all__ = ["compute_live_metrics", "record_live_metrics", "run_live_evaluation"]
