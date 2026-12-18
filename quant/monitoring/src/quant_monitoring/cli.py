"""Terminal view + periodic-eval trigger (design.md §1/§5, plan.md tasks 3.9-3.10).

First CLI in this codebase; built on `click` (new dependency for `quant_monitoring`,
confirmed with the user over a shared-nothing default). Exposes a `quant-monitor` console
script (this module's own `pyproject.toml` `[project.scripts]`) with two subcommands — not a
shared `quant` dispatcher spanning future WPs' own commands (`quant control halt`/`resume`
(WP18), `quant approve-live`), which isn't this WP's scope to decide.

Both subcommands own their own Postgres connection for the call's lifetime (`--database-url`,
defaulting to the `DATABASE_URL` env var via click's `envvar=`, the same convention
`quant_data/registry.py`'s callers already use) — unlike `Portfolio`/`Risk`/`loop.py`, which
take a caller-owned `Connection` because they're embedded inside a bigger running process, a
CLI invocation is its own process with no caller to hand it one.

"Periodic", confirmed with the user: a one-shot function (`evaluate`) computes and writes one
window's metrics per call; actual scheduling (cron, systemd timer, a future ops/deployment WP)
is left outside this module — not a built-in sleep-loop/daemon.
"""

from __future__ import annotations

from datetime import UTC, datetime

import click
from quant_common.schema import live_evaluation_metrics, positions, strategies
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Connection

from quant_monitoring.live_eval import run_live_evaluation


def _ensure_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


@click.group()
def main() -> None:
    """quant-monitor: live/paper-trading evaluation and status."""


@main.command()
@click.option("--strategy-id", required=True, help="strategies.id to evaluate.")
@click.option(
    "--window-start", required=True, type=click.DateTime(), help="Window start (inclusive, UTC)."
)
@click.option(
    "--window-end", required=True, type=click.DateTime(), help="Window end (exclusive, UTC)."
)
@click.option("--database-url", envvar="DATABASE_URL", required=True)
def evaluate(
    strategy_id: str, window_start: datetime, window_end: datetime, database_url: str
) -> None:
    """Computes live metrics for STRATEGY_ID over [window-start, window-end) and writes one
    live_evaluation_metrics row (plan.md task 3.9)."""
    engine = create_engine(database_url)
    try:
        with engine.begin() as conn:
            row_id = run_live_evaluation(
                conn, strategy_id, _ensure_utc(window_start), _ensure_utc(window_end)
            )
    finally:
        engine.dispose()
    click.echo(f"wrote live_evaluation_metrics row {row_id} for strategy {strategy_id!r}")


@main.command()
@click.option("--strategy-id", default=None, help="Limit to one strategy; defaults to all.")
@click.option("--database-url", envvar="DATABASE_URL", required=True)
def status(strategy_id: str | None, database_url: str) -> None:
    """Terminal view: strategy status, positions, and latest live metrics (plan.md task
    3.10)."""
    engine = create_engine(database_url)
    try:
        with engine.connect() as conn:
            click.echo(render_status(conn, strategy_id))
    finally:
        engine.dispose()


def render_status(conn: Connection, strategy_id: str | None) -> str:
    """The formatting half of `status`, factored out so tests can call it directly against a
    `pg_conn`-fixture connection without a second `create_engine` call mid-transaction."""
    stmt = select(strategies)
    if strategy_id is not None:
        stmt = stmt.where(strategies.c.id == strategy_id)
    strategy_rows = conn.execute(stmt.order_by(strategies.c.id)).fetchall()

    if not strategy_rows:
        return "no strategies found"

    lines: list[str] = []
    for strategy in strategy_rows:
        lines.append(
            f"strategy {strategy.id}  stage={strategy.stage}  "
            f"enabled={strategy.enabled}  version={strategy.version}"
        )

        position_rows = conn.execute(
            select(positions)
            .where(positions.c.strategy_id == strategy.id)
            .order_by(positions.c.instrument_id)
        ).fetchall()
        if position_rows:
            for position in position_rows:
                lines.append(
                    f"  position {position.instrument_id}  "
                    f"net_qty={position.net_qty}  avg_price={position.avg_price}"
                )
        else:
            lines.append("  no positions")

        latest = conn.execute(
            select(live_evaluation_metrics)
            .where(live_evaluation_metrics.c.strategy_id == strategy.id)
            .order_by(live_evaluation_metrics.c.computed_at.desc())
            .limit(1)
        ).fetchone()
        if latest is not None:
            lines.append(
                f"  latest metrics [{latest.window_start} .. {latest.window_end}]  "
                f"pnl={latest.pnl}  sharpe={latest.sharpe}  sortino={latest.sortino}  "
                f"max_drawdown={latest.max_drawdown}  win_rate={latest.win_rate}"
            )
        else:
            lines.append("  no live_evaluation_metrics data yet")

    return "\n".join(lines)


__all__ = ["main", "render_status"]
