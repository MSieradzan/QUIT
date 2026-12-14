"""Module-specific fixtures for `quant_data` tests (design.md §4): a
tmp_path-backed DuckDB connection, matching `storage.py`'s real interface
so the same code path is exercised in tests as in production."""

from collections.abc import Iterator

import duckdb
import pytest
from quant_data import storage


@pytest.fixture
def duckdb_con(tmp_path) -> Iterator[duckdb.DuckDBPyConnection]:
    con = duckdb.connect(str(tmp_path / "test_ducklake.duckdb"))
    storage.ensure_schema(con)
    try:
        yield con
    finally:
        con.close()
