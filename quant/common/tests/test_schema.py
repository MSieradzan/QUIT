"""Structural checks on the Postgres schema (design.md §2.2) that don't need
a live database: that every table compiles to valid DDL under the postgres
dialect, and that the table/column names match the spec. End-to-end
behaviour against a real Postgres is exercised via the `pg_conn` fixture by
whichever WP's tests actually read/write these tables.
"""

from quant_common import schema
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

EXPECTED_TABLES = {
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
}


def test_every_expected_table_is_defined() -> None:
    assert set(schema.metadata.tables.keys()) == EXPECTED_TABLES


def test_every_table_compiles_under_postgres_dialect() -> None:
    dialect = postgresql.dialect()
    for table in schema.metadata.tables.values():
        sql = str(CreateTable(table).compile(dialect=dialect))
        assert f"CREATE TABLE {table.name}" in sql


def test_broker_symbol_map_primary_key_is_composite() -> None:
    pk_columns = {column.name for column in schema.broker_symbol_map.primary_key.columns}
    assert pk_columns == {"instrument_id", "broker_name"}


def test_fills_references_orders() -> None:
    fk_targets = {fk.column.table.name for fk in schema.fills.foreign_keys}
    assert fk_targets == {"orders"}
