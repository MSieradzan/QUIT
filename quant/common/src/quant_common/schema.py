"""Postgres schema, as SQLAlchemy Core `Table` objects — not the ORM
(plan.md line 25). Migrated via alembic (alembic/versions/).

Centralized here rather than split per owning module because several
modules read tables they don't "own" (risk reads orders, monitoring reads
everything) and alembic migrates one shared database from one metadata
object — a single source avoids import cycles between modules that would
otherwise each define a slice of the same database.

Mirrors design.md §2.2 table-for-table and column-for-column.
"""

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    MetaData,
    Numeric,
    PrimaryKeyConstraint,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData()

instruments = Table(
    "instruments",
    metadata,
    Column("id", Text, primary_key=True),
    Column("instrument_class", String, nullable=False),
    Column("base_ccy", String, nullable=False),
    Column("quote_ccy", String, nullable=False),
    Column("tick_size", Numeric, nullable=False),
    Column("lot_size", Numeric, nullable=False),
    # No broker column (plan.md line 117, 139) — see broker_symbol_map below.
)

strategies = Table(
    "strategies",
    metadata,
    Column("id", Text, primary_key=True),
    Column("version", Text, nullable=False),
    Column("git_sha", Text, nullable=False),
    Column("approved_hash", Text, nullable=True),
    Column("enabled", Boolean, nullable=False, server_default="false"),
    Column("stage", Text, nullable=False),
)

strategy_ledgers = Table(
    "strategy_ledgers",
    metadata,
    Column("strategy_id", Text, ForeignKey("strategies.id"), primary_key=True),
    Column("cash_gbp", Numeric, nullable=False),
    Column("realized_pnl_gbp", Numeric, nullable=False),
    Column("unrealized_pnl_gbp", Numeric, nullable=False),
    Column("reinvestment_factor", Numeric, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

orders = Table(
    "orders",
    metadata,
    Column("order_id", Text, primary_key=True),
    Column("strategy_id", Text, ForeignKey("strategies.id"), nullable=False),
    Column("instrument_id", Text, ForeignKey("instruments.id"), nullable=False),
    Column("side", String, nullable=False),
    Column("requested_qty", Numeric, nullable=False),
    Column("status", String, nullable=False),
    Column("broker_order_id", Text, nullable=True, index=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

fills = Table(
    "fills",
    metadata,
    Column("fill_id", Text, primary_key=True),
    Column("order_id", Text, ForeignKey("orders.order_id"), nullable=False),
    Column("broker_fill_id", Text, nullable=True),
    Column("qty", Numeric, nullable=False),
    Column("price", Numeric, nullable=False),
    Column("fill_time", DateTime(timezone=True), nullable=False),
)

positions = Table(
    "positions",
    metadata,
    Column("strategy_id", Text, ForeignKey("strategies.id")),
    Column("instrument_id", Text, ForeignKey("instruments.id")),
    Column("net_qty", Numeric, nullable=False),
    Column("avg_price", Numeric, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    PrimaryKeyConstraint("strategy_id", "instrument_id"),
)

broker_positions = Table(
    "broker_positions",
    metadata,
    Column("instrument_id", Text, ForeignKey("instruments.id"), primary_key=True),
    Column("net_qty", Numeric, nullable=False),
    Column("as_of", DateTime(timezone=True), nullable=False),
)

reconciliation_log = Table(
    "reconciliation_log",
    metadata,
    Column("id", Text, primary_key=True),
    Column("instrument_id", Text, ForeignKey("instruments.id"), nullable=False),
    Column("postgres_qty", Numeric, nullable=False),
    Column("broker_qty", Numeric, nullable=False),
    Column("discrepancy", Numeric, nullable=False),
    Column("resolved", Boolean, nullable=False, server_default="false"),
    Column("detected_at", DateTime(timezone=True), nullable=False),
    Column("resolved_at", DateTime(timezone=True), nullable=True),
)

risk_events = Table(
    "risk_events",
    metadata,
    Column("id", Text, primary_key=True),
    Column("scope", String, nullable=False),  # "global" | "strategy"
    Column("reason", Text, nullable=False),
    Column("action", Text, nullable=False),
    Column("triggered_at", DateTime(timezone=True), nullable=False),
    Column("cleared_at", DateTime(timezone=True), nullable=True),
)

live_evaluation_metrics = Table(
    "live_evaluation_metrics",
    metadata,
    Column("id", Text, primary_key=True),
    Column("strategy_id", Text, ForeignKey("strategies.id"), nullable=False),
    Column("computed_at", DateTime(timezone=True), nullable=False),
    Column("window_start", DateTime(timezone=True), nullable=False),
    Column("window_end", DateTime(timezone=True), nullable=False),
    Column("pnl", Numeric, nullable=False),
    Column("sharpe", Numeric, nullable=True),
    Column("sortino", Numeric, nullable=True),
    Column("max_drawdown", Numeric, nullable=True),
    Column("win_rate", Numeric, nullable=True),
    Column("metrics", JSONB, nullable=False, server_default="{}"),
)

broker_symbol_map = Table(
    "broker_symbol_map",
    metadata,
    Column("instrument_id", Text, ForeignKey("instruments.id")),
    Column("broker_name", Text),
    Column("broker_symbol", Text, nullable=False),
    PrimaryKeyConstraint("instrument_id", "broker_name"),
)

__all__ = [
    "metadata",
    "instruments",
    "strategies",
    "strategy_ledgers",
    "orders",
    "fills",
    "positions",
    "broker_positions",
    "reconciliation_log",
    "risk_events",
    "live_evaluation_metrics",
    "broker_symbol_map",
]
