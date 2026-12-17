"""Shared pytest fixtures for every module in the workspace (design.md §4).

Module-specific fixtures belong in that module's own tests/conftest.py;
only fixtures used across more than one module belong here.
"""

import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection
from sqlalchemy.exc import OperationalError


@pytest.fixture
def pg_conn() -> Connection:
    """A connection to the quant_test database, wrapped in a transaction
    that's rolled back on teardown — tests never leave rows behind or
    depend on run order (design.md §4).

    Skips (rather than failing) if quant_test isn't reachable, so running
    the suite without Postgres up doesn't block unrelated work.
    """
    url = os.environ.get(
        "TEST_DATABASE_URL", "postgresql+psycopg://quant:quant@localhost:5432/quant_test"
    )
    engine = create_engine(url)
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip(f"quant_test Postgres not reachable at {url}")
    transaction = connection.begin()
    try:
        yield connection
    finally:
        transaction.rollback()
        connection.close()
        engine.dispose()


@pytest.fixture
def mlflow_tracking_uri(tmp_path) -> str:
    """Points MLflow at a tmp_path file:// store — tests never write to the
    real local MLflow server (design.md §4).

    `tmp_path.as_uri()` (not an f-string `file://{tmp_path}`) so this produces a
    valid `file:///C:/...` URI on Windows too — a bare `file://C:\\...` parses
    `C` as a remote hostname and mlflow rejects it.
    """
    import mlflow

    uri = tmp_path.as_uri()
    mlflow.set_tracking_uri(uri)
    return uri
