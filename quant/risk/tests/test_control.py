"""Tests for `quant_risk.control` (design.md §3.8, plan.md task 4.6).

Against the real `pg_conn` transactional fixture — this module writes/clears real
`risk_events` rows, same justification `test_engine.py` already uses. The Click commands are
exercised end-to-end via `click.testing.CliRunner`, with `create_engine` monkeypatched to a
thin fake that hands back the test's own `pg_conn` — same pattern
`quant_monitoring/tests/test_cli.py` already established.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from click.testing import CliRunner
from quant_common import schema
from quant_risk.control import halt, main, resume
from quant_risk.engine import Risk


class _FakeConnCtx:
    def __init__(self, conn):
        self._conn = conn

    def __enter__(self):
        return self._conn

    def __exit__(self, *exc_info):
        return False


class _FakeEngine:
    def __init__(self, conn):
        self._conn = conn

    def begin(self):
        return _FakeConnCtx(self._conn)

    def dispose(self) -> None:
        pass


def _open_risk_events(pg_conn):
    return pg_conn.execute(
        schema.risk_events.select().where(schema.risk_events.c.cleared_at.is_(None))
    ).fetchall()


def _seed_open_row(pg_conn, reason: str) -> str:
    row_id = str(uuid.uuid4())
    pg_conn.execute(
        schema.risk_events.insert().values(
            id=row_id,
            scope="global",
            reason=reason,
            action="halt_new_orders",
            triggered_at=datetime.now(UTC),
            cleared_at=None,
        )
    )
    return row_id


def test_halt_inserts_a_row_with_the_expected_columns(pg_conn) -> None:
    row_id, inserted = halt(pg_conn, reason="trading desk call")

    assert inserted is True
    row = pg_conn.execute(
        schema.risk_events.select().where(schema.risk_events.c.id == row_id)
    ).fetchone()
    assert row.scope == "global"
    assert row.reason == "trading desk call"
    assert row.action == "halt_new_orders"
    assert row.cleared_at is None


def test_halt_is_idempotent_no_duplicate_row(pg_conn) -> None:
    first_id, first_inserted = halt(pg_conn, reason="first")
    second_id, second_inserted = halt(pg_conn, reason="second")

    assert first_inserted is True
    assert second_inserted is False
    assert second_id == first_id
    assert len(_open_risk_events(pg_conn)) == 1


def test_resume_clears_an_open_manual_halt_row(pg_conn) -> None:
    _seed_open_row(pg_conn, reason="manual")

    cleared = resume(pg_conn)

    assert cleared == 1
    assert len(_open_risk_events(pg_conn)) == 0


def test_resume_with_no_open_rows_returns_zero(pg_conn) -> None:
    assert resume(pg_conn) == 0


def test_resume_clears_multiple_simultaneously_open_global_rows(pg_conn) -> None:
    _seed_open_row(pg_conn, reason="manual")
    _seed_open_row(pg_conn, reason="drawdown_breach")

    cleared = resume(pg_conn)

    assert cleared == 2
    assert len(_open_risk_events(pg_conn)) == 0


def test_halt_and_resume_are_verified_through_the_real_risk_is_halted(pg_conn) -> None:
    risk = Risk(pg_conn, max_gross_exposure_gbp=Decimal("10000"), max_drawdown_pct=Decimal("0.5"))
    assert not risk.is_halted()

    halt(pg_conn, reason="manual")
    assert risk.is_halted()

    resume(pg_conn)
    assert not risk.is_halted()


def test_cli_halt_command_opens_a_row_and_reports_it(pg_conn, monkeypatch) -> None:
    monkeypatch.setattr(
        "quant_risk.control.create_engine", lambda *_args, **_kwargs: _FakeEngine(pg_conn)
    )

    result = CliRunner().invoke(
        main, ["halt", "--reason", "manual stop", "--database-url", "unused"]
    )

    assert result.exit_code == 0
    assert "halted: opened risk_events row" in result.output
    assert len(_open_risk_events(pg_conn)) == 1


def test_cli_halt_command_reports_already_halted(pg_conn, monkeypatch) -> None:
    monkeypatch.setattr(
        "quant_risk.control.create_engine", lambda *_args, **_kwargs: _FakeEngine(pg_conn)
    )
    _seed_open_row(pg_conn, reason="manual")

    result = CliRunner().invoke(
        main, ["halt", "--reason", "manual stop", "--database-url", "unused"]
    )

    assert result.exit_code == 0
    assert "already halted" in result.output
    assert len(_open_risk_events(pg_conn)) == 1


def test_cli_resume_command_clears_and_reports_count(pg_conn, monkeypatch) -> None:
    monkeypatch.setattr(
        "quant_risk.control.create_engine", lambda *_args, **_kwargs: _FakeEngine(pg_conn)
    )
    _seed_open_row(pg_conn, reason="manual")

    result = CliRunner().invoke(main, ["resume", "--database-url", "unused"])

    assert result.exit_code == 0
    assert "resumed: cleared 1 risk_events row(s)" in result.output
    assert len(_open_risk_events(pg_conn)) == 0


def test_cli_resume_command_reports_not_halted(pg_conn, monkeypatch) -> None:
    monkeypatch.setattr(
        "quant_risk.control.create_engine", lambda *_args, **_kwargs: _FakeEngine(pg_conn)
    )

    result = CliRunner().invoke(main, ["resume", "--database-url", "unused"])

    assert result.exit_code == 0
    assert "not halted: nothing to clear" in result.output
