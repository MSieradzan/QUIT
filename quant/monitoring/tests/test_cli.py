"""Tests for `quant_monitoring.cli` (design.md §1/§5, plan.md task 3.10).

`render_status` is tested directly against the real `pg_conn` transactional fixture (same
justification `test_live_eval.py` uses). The `evaluate`/`status` Click commands are
exercised end-to-end via `click.testing.CliRunner`, with `create_engine` monkeypatched to a
thin fake that hands back the test's own `pg_conn` instead of opening a second connection —
a second real connection wouldn't see this transaction's uncommitted seed rows.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from click.testing import CliRunner
from quant_common import schema
from quant_monitoring.cli import main, render_status

STRATEGY_ID = "ma-vol-eurusd"
INSTRUMENT_ID = "EUR/USD"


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

    def connect(self):
        return _FakeConnCtx(self._conn)

    def begin(self):
        return _FakeConnCtx(self._conn)

    def dispose(self) -> None:
        pass


def _seed_instrument(pg_conn) -> None:
    pg_conn.execute(
        schema.instruments.insert().values(
            id=INSTRUMENT_ID,
            instrument_class="fx",
            base_ccy="EUR",
            quote_ccy="USD",
            tick_size=Decimal("0.00001"),
            lot_size=Decimal("1000"),
        )
    )


def _seed_strategy(pg_conn, strategy_id: str = STRATEGY_ID, stage: str = "test") -> None:
    pg_conn.execute(
        schema.strategies.insert().values(
            id=strategy_id,
            version="1.0.0",
            git_sha="deadbeef",
            approved_hash=None,
            enabled=True,
            stage=stage,
        )
    )


def _seed_position(pg_conn, strategy_id: str = STRATEGY_ID) -> None:
    pg_conn.execute(
        schema.positions.insert().values(
            strategy_id=strategy_id,
            instrument_id=INSTRUMENT_ID,
            net_qty=Decimal("5000"),
            avg_price=Decimal("1.10000"),
            updated_at=datetime.now(UTC),
        )
    )


def _seed_live_metrics_row(pg_conn, strategy_id: str = STRATEGY_ID) -> None:
    now = datetime.now(UTC)
    pg_conn.execute(
        schema.live_evaluation_metrics.insert().values(
            id=str(uuid.uuid4()),
            strategy_id=strategy_id,
            computed_at=now,
            window_start=now - timedelta(hours=1),
            window_end=now,
            pnl=Decimal("42"),
            sharpe=Decimal("1.5"),
            sortino=Decimal("1.2"),
            max_drawdown=Decimal("3"),
            win_rate=Decimal("0.75"),
            metrics={},
        )
    )


def test_render_status_no_strategies(pg_conn) -> None:
    assert render_status(pg_conn, None) == "no strategies found"


def test_render_status_shows_stage_positions_and_metrics(pg_conn) -> None:
    _seed_instrument(pg_conn)
    _seed_strategy(pg_conn, stage="paper")
    _seed_position(pg_conn)
    _seed_live_metrics_row(pg_conn)

    output = render_status(pg_conn, STRATEGY_ID)

    assert f"strategy {STRATEGY_ID}" in output
    assert "stage=paper" in output
    assert f"position {INSTRUMENT_ID}" in output
    assert "pnl=42" in output


def test_render_status_no_positions_no_metrics_yet(pg_conn) -> None:
    _seed_strategy(pg_conn)

    output = render_status(pg_conn, STRATEGY_ID)

    assert "no positions" in output
    assert "no live_evaluation_metrics data yet" in output


def test_render_status_filters_by_strategy_id(pg_conn) -> None:
    _seed_strategy(pg_conn, strategy_id="strategy-a")
    _seed_strategy(pg_conn, strategy_id="strategy-b")

    output = render_status(pg_conn, "strategy-a")

    assert "strategy strategy-a" in output
    assert "strategy strategy-b" not in output


def test_cli_status_command_invokes_render_status(pg_conn, monkeypatch) -> None:
    _seed_strategy(pg_conn, stage="paper")
    monkeypatch.setattr(
        "quant_monitoring.cli.create_engine", lambda *_args, **_kwargs: _FakeEngine(pg_conn)
    )

    result = CliRunner().invoke(
        main, ["status", "--strategy-id", STRATEGY_ID, "--database-url", "unused"]
    )

    assert result.exit_code == 0
    assert "stage=paper" in result.output


def test_cli_evaluate_command_writes_row_and_reports_id(pg_conn, monkeypatch) -> None:
    _seed_strategy(pg_conn)
    monkeypatch.setattr(
        "quant_monitoring.cli.create_engine", lambda *_args, **_kwargs: _FakeEngine(pg_conn)
    )

    result = CliRunner().invoke(
        main,
        [
            "evaluate",
            "--strategy-id",
            STRATEGY_ID,
            "--window-start",
            "2026-01-01T00:00:00",
            "--window-end",
            "2026-01-02T00:00:00",
            "--database-url",
            "unused",
        ],
    )

    assert result.exit_code == 0
    assert "wrote live_evaluation_metrics row" in result.output

    rows = pg_conn.execute(
        schema.live_evaluation_metrics.select().where(
            schema.live_evaluation_metrics.c.strategy_id == STRATEGY_ID
        )
    ).fetchall()
    assert len(rows) == 1
