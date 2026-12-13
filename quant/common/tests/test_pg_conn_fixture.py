"""End-to-end check of the root `pg_conn` fixture (conftest.py) against a
real quant_test Postgres database: insert, read back, and confirm the
transaction rollback on teardown actually leaves no row behind."""

from quant_common import schema


def test_insert_and_read_back(pg_conn) -> None:
    pg_conn.execute(
        schema.instruments.insert().values(
            id="TEST/PGCONN",
            instrument_class="fx",
            base_ccy="TST",
            quote_ccy="USD",
            tick_size="0.00001",
            lot_size="1000",
        )
    )
    row = pg_conn.execute(
        schema.instruments.select().where(schema.instruments.c.id == "TEST/PGCONN")
    ).fetchone()
    assert row is not None
    assert row.base_ccy == "TST"


def test_rollback_left_no_row_behind(pg_conn) -> None:
    # Runs after test_insert_and_read_back; if that test's transaction had
    # leaked past teardown, this row would already exist.
    row = pg_conn.execute(
        schema.instruments.select().where(schema.instruments.c.id == "TEST/PGCONN")
    ).fetchone()
    assert row is None
