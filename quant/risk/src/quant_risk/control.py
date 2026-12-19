"""Emergency controls CLI (design.md §3.8, plan.md task 4.6).

Module placement, resolved with the user before implementation (design.md §1's file tree
never lists a module for this command): lives here, not in `quant_execution` or a new
top-level module, because `quant_risk/engine.py` already owns the `risk_events`/
`is_halted()` semantics this CLI only ever writes/clears rows for, and already depends on
nothing but `quant-common` — so this keeps the new dependency (`click`, for the first time in
this module) and the new `quant-control` console script (parallel to `quant_monitoring`'s
`quant-monitor`) tightly scoped. Not a unified `quant` dispatcher spanning other WPs' own
commands — `quant_monitoring/cli.py` already scoped that out as a later decision, not this
WP's to make.

Both subcommands own their own Postgres connection for the call's lifetime
(`--database-url`, defaulting to the `DATABASE_URL` env var via click's `envvar=`), same
convention `quant_monitoring/cli.py` already established for the same reason: a CLI
invocation is its own process with no caller to hand it a connection.

**Resume semantics, resolved with the user**: design.md's literal wording ("sets cleared_at
on that row", singular) describes clearing the one row a manual halt inserted. But
`Risk.is_halted()` treats *any* open `scope="global"` row as a halt regardless of `reason` —
an automatic drawdown-breach row and a manual-halt row can be open at the same time, and
clearing only one would leave the system still halted. `resume` therefore clears every
currently-open global row, not just the most recent one.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import click
from quant_common.schema import risk_events
from sqlalchemy import create_engine, select, update
from sqlalchemy.engine import Connection


def halt(conn: Connection, reason: str) -> tuple[str, bool]:
    """Inserts a risk_events row (scope=global, action=halt_new_orders) unless one is
    already open, matching Risk.check()'s own idempotency for automatic breaches. Returns
    (row_id, inserted) — inserted is False when an already-open row was found instead."""
    existing = conn.execute(
        select(risk_events.c.id)
        .where(risk_events.c.scope == "global")
        .where(risk_events.c.cleared_at.is_(None))
        .limit(1)
    ).fetchone()
    if existing is not None:
        return str(existing.id), False

    row_id = str(uuid.uuid4())
    conn.execute(
        risk_events.insert().values(
            id=row_id,
            scope="global",
            reason=reason,
            action="halt_new_orders",
            triggered_at=datetime.now(UTC),
            cleared_at=None,
        )
    )
    return row_id, True


def resume(conn: Connection) -> int:
    """Clears cleared_at on every currently-open scope=global risk_events row. Returns the
    number of rows cleared (0 if the system wasn't halted)."""
    result = conn.execute(
        update(risk_events)
        .where(risk_events.c.scope == "global")
        .where(risk_events.c.cleared_at.is_(None))
        .values(cleared_at=datetime.now(UTC))
    )
    return result.rowcount


@click.group()
def main() -> None:
    """quant-control: emergency halt/resume of new order placement (design.md §3.8)."""


@main.command()
@click.option("--reason", required=True, help="Why new orders are being halted.")
@click.option("--database-url", envvar="DATABASE_URL", required=True)
def halt_cmd(reason: str, database_url: str) -> None:
    """Halts new order placement account-wide."""
    engine = create_engine(database_url)
    try:
        with engine.begin() as conn:
            row_id, inserted = halt(conn, reason)
    finally:
        engine.dispose()
    if inserted:
        click.echo(f"halted: opened risk_events row {row_id}")
    else:
        click.echo(f"already halted: risk_events row {row_id} is still open")


@main.command()
@click.option("--database-url", envvar="DATABASE_URL", required=True)
def resume_cmd(database_url: str) -> None:
    """Resumes new order placement by clearing every open global risk_events row."""
    engine = create_engine(database_url)
    try:
        with engine.begin() as conn:
            cleared = resume(conn)
    finally:
        engine.dispose()
    if cleared:
        click.echo(f"resumed: cleared {cleared} risk_events row(s)")
    else:
        click.echo("not halted: nothing to clear")


main.add_command(halt_cmd, name="halt")
main.add_command(resume_cmd, name="resume")

__all__ = ["main", "halt", "resume"]
