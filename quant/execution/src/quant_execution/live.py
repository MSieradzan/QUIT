"""Live deployment: explicit approval gating + live-engine assembly
(design.md §5 WP19, plan.md task 4.7, lines 43-53).

Module placement, resolved with the user before implementation (design.md §1's file
tree never lists a module for this): lives here, not a new top-level module, because
plan.md's "orchestration loop lives in execution/" convention already makes `execution/`
the natural owner of a live-engine entrypoint, and this is the first CLI in this module
(same "own standalone console script" precedent `quant_monitoring.cli`/`quant_risk.control`
already established for their own first CLIs — not a unified `quant` dispatcher).

**No real IBKR account/credentials exist in this environment** (confirmed with the user):
this module's job is the approval-gating mechanism and an entrypoint that assembles
`IBKRBroker` + `OrchestrationLoop` with conservative `Risk` limits, proven entirely against
fakes (the same `IBKRConfig.ib_factory` injection point WP13/WP15 already use) — it never
attempts a real Gateway connection. It also does not start a real-time tick stream: no
live/real-time tick source exists anywhere in this codebase yet (`data/ingestion.py` is
CSV-based, `data/replay.py` reads historical ticks), and design.md scopes no such module
here — inventing one would be scope creep beyond "small live deployment". `run` assembles
the loop and reports success; actually feeding it a live tick stream is left to the user,
later, with real credentials and a real feed.

**Strategy-id -> source-file resolution**: no strategy registry module exists yet (WP3/
WP4's PROGRESS.md entries already flagged this gap). Resolved here with a small hardcoded
`STRATEGY_FILE_MAP`, the minimal addition, same precedent as WP1's
`seed_default_instruments`/WP9's `create_ledger` — not a new registry module. Keyed by
`Strategy.id` (e.g. `MAVolStrategy.id == "MA_VOL_V1"`), the same identifier already used as
`TargetPosition.strategy_id` and the `strategies.id` primary key, so one id consistently
names "this strategy" everywhere.

**Conservative Risk defaults**: small sensible numbers, soft-coded (ordinary overridable
module constants / CLI-option defaults, not immutable) — confirmed with the user as
acceptable, flagged here as this WP's own open-numeric-choice precedent (same as WP9/WP10's
own flagged defaults). `Risk.__init__` already treats these two values as constructor
config, not part of its frozen interface (engine.py), so overriding them here is exactly
the extension point that interface already provides.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
from collections.abc import Callable, Sequence
from decimal import Decimal
from pathlib import Path

import click
from quant_common.schema import strategies as strategies_table
from quant_portfolio.ledger import Portfolio
from quant_risk.engine import Risk
from quant_strategy.base import Strategy
from quant_strategy.ma_vol import MAVolStrategy
from sqlalchemy import create_engine, select, update
from sqlalchemy.engine import Connection

from quant_execution.brokers.ibkr import IBKRBroker, IBKRConfig
from quant_execution.loop import OrchestrationLoop
from quant_execution.order_engine import OrderEngine

REPO_ROOT = Path(__file__).resolve().parents[4]

STRATEGY_FILE_MAP: dict[str, Path] = {
    "MA_VOL_V1": REPO_ROOT / "quant" / "strategy" / "src" / "quant_strategy" / "ma_vol.py",
}

DEFAULT_MAX_GROSS_EXPOSURE_GBP = Decimal("1000")
DEFAULT_MAX_DRAWDOWN_PCT = Decimal("0.05")


class LiveApprovalError(RuntimeError):
    """Raised whenever approve_live or check_live_approval refuses to proceed."""


def _hash_file(path: Path) -> str:
    """sha256:<hex>, matching live_algos.env.example's documented format."""
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return f"sha256:{digest}"


def _git_is_clean(repo_root: Path = REPO_ROOT) -> bool:
    result = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip() == ""


def _current_git_sha(repo_root: Path = REPO_ROOT) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def _strategy_file(strategy_id: str) -> Path:
    try:
        return STRATEGY_FILE_MAP[strategy_id]
    except KeyError as exc:
        raise LiveApprovalError(
            f"no source file registered for strategy_id {strategy_id!r} in STRATEGY_FILE_MAP"
        ) from exc


def approve_live(
    conn: Connection,
    strategy_id: str,
    *,
    git_is_clean: Callable[[], bool] = _git_is_clean,
    current_git_sha: Callable[[], str] = _current_git_sha,
) -> str:
    """Refuses (raises LiveApprovalError) unless strategy_id resolves to a known file
    and the git working tree is clean (plan.md line 51). Otherwise hashes that file and
    records hash + current commit sha onto the strategies row, returning the hash."""
    strategy_file = _strategy_file(strategy_id)
    if not git_is_clean():
        raise LiveApprovalError(
            "git working tree is not clean; refusing to approve a strategy for live "
            "trading against an uncommitted state"
        )

    file_hash = _hash_file(strategy_file)
    git_sha = current_git_sha()
    conn.execute(
        update(strategies_table)
        .where(strategies_table.c.id == strategy_id)
        .values(approved_hash=file_hash, git_sha=git_sha)
    )
    return file_hash


def check_live_approval(
    conn: Connection,
    strategy_id: str,
    approved_ids: Sequence[str],
    *,
    current_git_sha: Callable[[], str] = _current_git_sha,
) -> None:
    """The 'mismatch = refuse to start' gate (plan.md line 52), called once at live
    startup before anything else is assembled. Raises LiveApprovalError unless:
    strategy_id is in approved_ids (LIVE_APPROVED_STRATEGY_IDS), the mapped file's
    current hash matches strategies.approved_hash, and the running code's current git
    sha matches strategies.git_sha."""
    if strategy_id not in approved_ids:
        raise LiveApprovalError(
            f"strategy_id {strategy_id!r} is not in LIVE_APPROVED_STRATEGY_IDS"
        )

    strategy_file = _strategy_file(strategy_id)
    row = conn.execute(
        select(strategies_table.c.approved_hash, strategies_table.c.git_sha).where(
            strategies_table.c.id == strategy_id
        )
    ).fetchone()
    if row is None:
        raise LiveApprovalError(f"no strategies row found for strategy_id {strategy_id!r}")

    current_hash = _hash_file(strategy_file)
    if row.approved_hash != current_hash:
        raise LiveApprovalError(
            f"strategy_id {strategy_id!r}: current file hash {current_hash!r} does not "
            f"match approved_hash {row.approved_hash!r} — code changed since approval, "
            "refusing to start live"
        )

    running_sha = current_git_sha()
    if row.git_sha != running_sha:
        raise LiveApprovalError(
            f"strategy_id {strategy_id!r}: running git sha {running_sha!r} does not match "
            f"the approved git_sha {row.git_sha!r} — refusing to start live"
        )


def build_live_loop(
    conn: Connection,
    strategy: Strategy,
    *,
    ibkr_config: IBKRConfig,
    max_gross_exposure_gbp: Decimal = DEFAULT_MAX_GROSS_EXPOSURE_GBP,
    max_drawdown_pct: Decimal = DEFAULT_MAX_DRAWDOWN_PCT,
    approved_ids: Sequence[str] | None = None,
    current_git_sha: Callable[[], str] = _current_git_sha,
) -> OrchestrationLoop:
    """Assembles IBKRBroker(ibkr_config) + Portfolio(conn) + Risk(conn,
    max_gross_exposure_gbp, max_drawdown_pct) + OrderEngine(broker), wired into an
    OrchestrationLoop per design.md §3.3's Strategy -> Portfolio -> Risk -> Broker order
    (default precedence). When approved_ids is given, calls check_live_approval first
    and raises before constructing anything if it fails — callers that already checked
    (e.g. tests) may pass None to skip the repeat check. current_git_sha threads through
    to check_live_approval, same injection point that function already exposes."""
    if approved_ids is not None:
        check_live_approval(conn, strategy.id, approved_ids, current_git_sha=current_git_sha)

    broker = IBKRBroker(ibkr_config)
    portfolio = Portfolio(conn)
    risk = Risk(conn, max_gross_exposure_gbp, max_drawdown_pct)
    order_engine = OrderEngine(broker)
    return OrchestrationLoop(conn, strategy, portfolio, risk, order_engine)


def _strategy_for_id(strategy_id: str) -> Strategy:
    if strategy_id == "MA_VOL_V1":
        return MAVolStrategy()
    raise LiveApprovalError(f"no Strategy constructor registered for strategy_id {strategy_id!r}")


@click.group()
def main() -> None:
    """quant-live: explicit live-approval gating and live-engine assembly (plan.md 4.7)."""


@main.command("approve")
@click.argument("strategy_id")
@click.option("--database-url", envvar="DATABASE_URL", required=True)
def approve_cmd(strategy_id: str, database_url: str) -> None:
    """Approves strategy_id for live trading: refuses on a dirty git tree, else records
    the current file hash + git sha onto its strategies row."""
    engine = create_engine(database_url)
    try:
        with engine.begin() as conn:
            file_hash = approve_live(conn, strategy_id)
    finally:
        engine.dispose()
    click.echo(f"approved: {strategy_id} -> {file_hash}")


@main.command("run")
@click.argument("strategy_id")
@click.option("--database-url", envvar="DATABASE_URL", required=True)
@click.option("--ibkr-host", envvar="IBKR_HOST", required=True)
@click.option("--ibkr-port", envvar="IBKR_PORT", type=int, required=True)
@click.option("--ibkr-client-id", envvar="IBKR_CLIENT_ID", type=int, required=True)
@click.option(
    "--max-gross-exposure-gbp",
    envvar="MAX_GROSS_EXPOSURE_GBP",
    type=Decimal,
    default=DEFAULT_MAX_GROSS_EXPOSURE_GBP,
)
@click.option(
    "--max-drawdown-pct", envvar="MAX_DRAWDOWN_PCT", type=Decimal, default=DEFAULT_MAX_DRAWDOWN_PCT
)
def run_cmd(
    strategy_id: str,
    database_url: str,
    ibkr_host: str,
    ibkr_port: int,
    ibkr_client_id: int,
    max_gross_exposure_gbp: Decimal,
    max_drawdown_pct: Decimal,
) -> None:
    """Assembles the live loop for strategy_id after checking live approval. Does not
    start a real-time tick stream (none exists yet in this codebase) — reports that
    approval passed and the loop is assembled."""
    approved_ids = [
        s.strip() for s in os.environ.get("LIVE_APPROVED_STRATEGY_IDS", "").split(",") if s.strip()
    ]
    engine = create_engine(database_url)
    try:
        with engine.begin() as conn:
            strategy = _strategy_for_id(strategy_id)
            ibkr_config = IBKRConfig(
                host=ibkr_host, port=ibkr_port, client_id=ibkr_client_id, db_conn=conn
            )
            build_live_loop(
                conn,
                strategy,
                ibkr_config=ibkr_config,
                max_gross_exposure_gbp=max_gross_exposure_gbp,
                max_drawdown_pct=max_drawdown_pct,
                approved_ids=approved_ids,
            )
    finally:
        engine.dispose()
    click.echo(f"approved and assembled live loop for {strategy_id}")


__all__ = [
    "STRATEGY_FILE_MAP",
    "DEFAULT_MAX_GROSS_EXPOSURE_GBP",
    "DEFAULT_MAX_DRAWDOWN_PCT",
    "LiveApprovalError",
    "approve_live",
    "check_live_approval",
    "build_live_loop",
    "main",
]
