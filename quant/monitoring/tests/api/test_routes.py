"""Tests for `quant_monitoring.api` (design.md §3.7, §4's "FastAPI: TestClient against the
same pg_conn fixture" note).

`get_connection` is overridden via `app.dependency_overrides` to hand back the real `pg_conn`
transactional fixture instead of opening a second connection — a second real connection
wouldn't see this transaction's uncommitted seed rows, same justification `test_cli.py`
already uses for its own `create_engine` monkeypatch.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from quant_common import schema
from quant_monitoring.api.main import app
from quant_monitoring.api.routes import get_connection

STRATEGY_ID = "ma-vol-eurusd"
OTHER_STRATEGY_ID = "ma-vol-btcusdt"
INSTRUMENT_ID = "EUR/USD"
OTHER_INSTRUMENT_ID = "BTC/USDT"


def _client(pg_conn) -> TestClient:
    def _override_get_connection():
        yield pg_conn

    app.dependency_overrides[get_connection] = _override_get_connection
    return TestClient(app)


def _seed_instrument(pg_conn, instrument_id: str = INSTRUMENT_ID) -> None:
    pg_conn.execute(
        schema.instruments.insert().values(
            id=instrument_id,
            instrument_class="fx",
            base_ccy="EUR",
            quote_ccy="USD",
            tick_size=Decimal("0.00001"),
            lot_size=Decimal("1000"),
        )
    )


def _seed_strategy(pg_conn, strategy_id: str = STRATEGY_ID, stage: str = "paper") -> None:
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


def _seed_position(
    pg_conn, strategy_id: str = STRATEGY_ID, instrument_id: str = INSTRUMENT_ID
) -> None:
    pg_conn.execute(
        schema.positions.insert().values(
            strategy_id=strategy_id,
            instrument_id=instrument_id,
            net_qty=Decimal("5000"),
            avg_price=Decimal("1.10000"),
            updated_at=datetime.now(UTC),
        )
    )


def _seed_broker_position(pg_conn, instrument_id: str = INSTRUMENT_ID) -> None:
    pg_conn.execute(
        schema.broker_positions.insert().values(
            instrument_id=instrument_id,
            net_qty=Decimal("4800"),
            as_of=datetime.now(UTC),
        )
    )


def _seed_live_metrics_row(pg_conn, strategy_id: str = STRATEGY_ID):
    now = datetime.now(UTC)
    window_start = now - timedelta(hours=1)
    pg_conn.execute(
        schema.live_evaluation_metrics.insert().values(
            id=str(uuid.uuid4()),
            strategy_id=strategy_id,
            computed_at=now,
            window_start=window_start,
            window_end=now,
            pnl=Decimal("42"),
            sharpe=Decimal("1.5"),
            sortino=Decimal("1.2"),
            max_drawdown=Decimal("3"),
            win_rate=Decimal("0.75"),
            metrics={},
        )
    )
    return window_start, now


def _seed_order(
    pg_conn,
    order_id: str,
    strategy_id: str = STRATEGY_ID,
    instrument_id: str = INSTRUMENT_ID,
    status: str = "filled",
) -> None:
    now = datetime.now(UTC)
    pg_conn.execute(
        schema.orders.insert().values(
            order_id=order_id,
            strategy_id=strategy_id,
            instrument_id=instrument_id,
            side="buy",
            requested_qty=Decimal("1000"),
            status=status,
            broker_order_id=None,
            created_at=now,
            updated_at=now,
        )
    )


def _seed_fill(pg_conn, order_id: str, price: Decimal, fill_time: datetime) -> None:
    pg_conn.execute(
        schema.fills.insert().values(
            fill_id=str(uuid.uuid4()),
            order_id=order_id,
            broker_fill_id=None,
            qty=Decimal("1000"),
            price=price,
            fill_time=fill_time,
        )
    )


def _seed_risk_event(pg_conn, scope: str = "global", cleared: bool = False) -> None:
    pg_conn.execute(
        schema.risk_events.insert().values(
            id=str(uuid.uuid4()),
            scope=scope,
            reason="drawdown_breach",
            action="halt_new_orders",
            triggered_at=datetime.now(UTC),
            cleared_at=datetime.now(UTC) if cleared else None,
        )
    )


def test_list_strategies_empty(pg_conn) -> None:
    client = _client(pg_conn)
    response = client.get("/strategies")
    assert response.status_code == 200
    assert response.json() == []


def test_list_strategies_returns_seeded_rows(pg_conn) -> None:
    _seed_strategy(pg_conn)
    client = _client(pg_conn)
    response = client.get("/strategies")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == STRATEGY_ID
    assert body[0]["stage"] == "paper"
    assert body[0]["enabled"] is True


def test_strategy_positions(pg_conn) -> None:
    _seed_instrument(pg_conn)
    _seed_strategy(pg_conn)
    _seed_position(pg_conn)
    client = _client(pg_conn)
    response = client.get(f"/strategies/{STRATEGY_ID}/positions")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["instrument_id"] == INSTRUMENT_ID
    assert body[0]["net_qty"] == "5000"


def test_strategy_positions_empty_for_unknown_strategy(pg_conn) -> None:
    client = _client(pg_conn)
    response = client.get("/strategies/no-such-strategy/positions")
    assert response.status_code == 200
    assert response.json() == []


def test_strategy_metrics_json(pg_conn) -> None:
    _seed_strategy(pg_conn)
    _seed_live_metrics_row(pg_conn)
    client = _client(pg_conn)
    response = client.get(f"/strategies/{STRATEGY_ID}/metrics")
    assert response.status_code == 200
    body = response.json()
    assert body["pnl"] == "42"
    assert body["win_rate"] == "0.75"


def test_strategy_metrics_404_when_no_row(pg_conn) -> None:
    _seed_strategy(pg_conn)
    client = _client(pg_conn)
    response = client.get(f"/strategies/{STRATEGY_ID}/metrics")
    assert response.status_code == 404


def test_strategy_metrics_html_format_renders_tear_sheet(pg_conn) -> None:
    _seed_strategy(pg_conn)
    _seed_instrument(pg_conn)
    window_start, window_end = _seed_live_metrics_row(pg_conn)
    _seed_order(pg_conn, "order-1")
    _seed_fill(pg_conn, "order-1", Decimal("1.1000"), window_start + timedelta(minutes=1))
    _seed_fill(pg_conn, "order-1", Decimal("1.1010"), window_start + timedelta(minutes=2))

    client = _client(pg_conn)
    response = client.get(f"/strategies/{STRATEGY_ID}/metrics", params={"format": "html"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Tear Sheet" in response.text
    assert "42" in response.text


def test_positions_side_by_side(pg_conn) -> None:
    _seed_instrument(pg_conn, INSTRUMENT_ID)
    _seed_instrument(pg_conn, OTHER_INSTRUMENT_ID)
    _seed_strategy(pg_conn, STRATEGY_ID)
    _seed_strategy(pg_conn, OTHER_STRATEGY_ID)
    _seed_position(pg_conn, STRATEGY_ID, INSTRUMENT_ID)
    _seed_broker_position(pg_conn, INSTRUMENT_ID)
    _seed_position(pg_conn, OTHER_STRATEGY_ID, OTHER_INSTRUMENT_ID)
    # OTHER_INSTRUMENT_ID has no broker_positions row — instrument-only-on-one-side case.

    client = _client(pg_conn)
    response = client.get("/positions")
    assert response.status_code == 200
    body = {row["instrument_id"]: row for row in response.json()}

    assert body[INSTRUMENT_ID]["broker_position"]["net_qty"] == "4800"
    assert len(body[INSTRUMENT_ID]["strategy_positions"]) == 1
    assert body[OTHER_INSTRUMENT_ID]["broker_position"] is None
    assert len(body[OTHER_INSTRUMENT_ID]["strategy_positions"]) == 1


def test_risk_events(pg_conn) -> None:
    _seed_risk_event(pg_conn, scope="global", cleared=False)
    _seed_risk_event(pg_conn, scope="strategy", cleared=True)
    client = _client(pg_conn)
    response = client.get("/risk/events")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    scopes = {row["scope"] for row in body}
    assert scopes == {"global", "strategy"}


def test_orders_with_fills_and_filters(pg_conn) -> None:
    _seed_instrument(pg_conn, INSTRUMENT_ID)
    _seed_instrument(pg_conn, OTHER_INSTRUMENT_ID)
    _seed_strategy(pg_conn, STRATEGY_ID)
    _seed_strategy(pg_conn, OTHER_STRATEGY_ID)
    _seed_order(pg_conn, "order-a", strategy_id=STRATEGY_ID, status="filled")
    _seed_fill(pg_conn, "order-a", Decimal("1.1"), datetime.now(UTC))
    _seed_order(
        pg_conn,
        "order-b",
        strategy_id=OTHER_STRATEGY_ID,
        instrument_id=OTHER_INSTRUMENT_ID,
        status="pending",
    )

    client = _client(pg_conn)

    all_orders = client.get("/orders").json()
    assert len(all_orders) == 2

    filtered_by_strategy = client.get("/orders", params={"strategy_id": STRATEGY_ID}).json()
    assert len(filtered_by_strategy) == 1
    assert filtered_by_strategy[0]["order_id"] == "order-a"
    assert len(filtered_by_strategy[0]["fills"]) == 1

    filtered_by_status = client.get("/orders", params={"status": "pending"}).json()
    assert len(filtered_by_status) == 1
    assert filtered_by_status[0]["order_id"] == "order-b"
    assert filtered_by_status[0]["fills"] == []
