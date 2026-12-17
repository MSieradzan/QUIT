"""Reconciliation tests (design.md §3.6, §4's "table-driven over higher_risk_figure").

`reconcile`/`higher_risk_figure` are pure — tested in-memory. `record_discrepancies`/
`get_open_discrepancies`/`resolve` persist to the real `reconciliation_log` table, so
they're tested against the root `pg_conn` transactional fixture, same pattern
`quant_portfolio/tests/test_ledger.py` uses.
"""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from quant_common import schema
from quant_common.enums import Side
from quant_common.testing import make_position
from quant_execution.reconciliation import (
    Discrepancy,
    get_open_discrepancies,
    higher_risk_figure,
    reconcile,
    record_discrepancies,
    resolve,
)

EURUSD = "EUR/USD"
BTCUSDT = "BTC/USDT"


def _seed_instrument(pg_conn, instrument_id: str) -> None:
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


class TestReconcile:
    def test_matching_positions_no_discrepancy(self) -> None:
        postgres = [make_position(instrument_id=EURUSD, net_qty=Decimal("1000"))]
        broker = [make_position(strategy_id="", instrument_id=EURUSD, net_qty=Decimal("1000"))]
        assert reconcile(postgres, broker) == []

    def test_single_strategy_mismatch(self) -> None:
        postgres = [make_position(instrument_id=EURUSD, net_qty=Decimal("1000"))]
        broker = [make_position(strategy_id="", instrument_id=EURUSD, net_qty=Decimal("800"))]
        assert reconcile(postgres, broker) == [
            Discrepancy(
                instrument_id=EURUSD, postgres_qty=Decimal("1000"), broker_qty=Decimal("800")
            )
        ]

    def test_multiple_strategies_summed_against_one_broker_figure(self) -> None:
        postgres = [
            make_position(strategy_id="strat-a", instrument_id=EURUSD, net_qty=Decimal("1000")),
            make_position(strategy_id="strat-b", instrument_id=EURUSD, net_qty=Decimal("-200")),
        ]
        broker = [make_position(strategy_id="", instrument_id=EURUSD, net_qty=Decimal("800"))]
        assert reconcile(postgres, broker) == []

        broker_mismatched = [
            make_position(strategy_id="", instrument_id=EURUSD, net_qty=Decimal("900"))
        ]
        assert reconcile(postgres, broker_mismatched) == [
            Discrepancy(
                instrument_id=EURUSD, postgres_qty=Decimal("800"), broker_qty=Decimal("900")
            )
        ]

    def test_instrument_only_in_postgres_compared_against_implicit_zero(self) -> None:
        postgres = [make_position(instrument_id=EURUSD, net_qty=Decimal("500"))]
        assert reconcile(postgres, []) == [
            Discrepancy(instrument_id=EURUSD, postgres_qty=Decimal("500"), broker_qty=Decimal(0))
        ]

    def test_instrument_only_at_broker_compared_against_implicit_zero(self) -> None:
        broker = [make_position(strategy_id="", instrument_id=EURUSD, net_qty=Decimal("500"))]
        assert reconcile([], broker) == [
            Discrepancy(instrument_id=EURUSD, postgres_qty=Decimal(0), broker_qty=Decimal("500"))
        ]

    def test_multiple_instruments_only_mismatched_one_reported(self) -> None:
        postgres = [
            make_position(instrument_id=EURUSD, net_qty=Decimal("1000")),
            make_position(instrument_id=BTCUSDT, net_qty=Decimal("2")),
        ]
        broker = [
            make_position(strategy_id="", instrument_id=EURUSD, net_qty=Decimal("1000")),
            make_position(strategy_id="", instrument_id=BTCUSDT, net_qty=Decimal("3")),
        ]
        assert reconcile(postgres, broker) == [
            Discrepancy(instrument_id=BTCUSDT, postgres_qty=Decimal("2"), broker_qty=Decimal("3"))
        ]


class TestHigherRiskFigure:
    @pytest.mark.parametrize(
        ("postgres_qty", "broker_qty", "side", "expected"),
        [
            # Long side: the larger (more-long) figure is the conservative one.
            (Decimal("1000"), Decimal("800"), Side.BUY, Decimal("1000")),
            (Decimal("800"), Decimal("1000"), Side.BUY, Decimal("1000")),
            # Short side: the smaller (more-short/negative) figure is conservative.
            (Decimal("-1000"), Decimal("-800"), Side.SELL, Decimal("-1000")),
            (Decimal("-800"), Decimal("-1000"), Side.SELL, Decimal("-1000")),
            # Postgres is the conservative figure for a long order.
            (Decimal("500"), Decimal("200"), Side.BUY, Decimal("500")),
            # Broker is the conservative figure for a long order.
            (Decimal("200"), Decimal("500"), Side.BUY, Decimal("500")),
            # Postgres is the conservative figure for a short order.
            (Decimal("-500"), Decimal("-200"), Side.SELL, Decimal("-500")),
            # Broker is the conservative figure for a short order.
            (Decimal("-200"), Decimal("-500"), Side.SELL, Decimal("-500")),
        ],
    )
    def test_higher_risk_figure(
        self, postgres_qty: Decimal, broker_qty: Decimal, side: Side, expected: Decimal
    ) -> None:
        discrepancy = Discrepancy(
            instrument_id=EURUSD, postgres_qty=postgres_qty, broker_qty=broker_qty
        )
        assert higher_risk_figure(discrepancy, side) == expected


def _two_discrepancies() -> list[Discrepancy]:
    return [
        Discrepancy(instrument_id=EURUSD, postgres_qty=Decimal("1000"), broker_qty=Decimal("800")),
        Discrepancy(instrument_id=BTCUSDT, postgres_qty=Decimal("2"), broker_qty=Decimal("3")),
    ]


class TestReconciliationLogPersistence:
    def test_record_and_get_open_discrepancies(self, pg_conn) -> None:
        _seed_instrument(pg_conn, EURUSD)
        _seed_instrument(pg_conn, BTCUSDT)
        discrepancies = _two_discrepancies()
        detected_at = datetime.now(UTC)

        ids = record_discrepancies(pg_conn, discrepancies, detected_at)
        assert len(ids) == 2

        open_discrepancies = dict(get_open_discrepancies(pg_conn))
        assert set(open_discrepancies) == set(ids)
        assert open_discrepancies[ids[0]] == discrepancies[0]
        assert open_discrepancies[ids[1]] == discrepancies[1]

    def test_resolve_drops_it_from_open_discrepancies_and_stamps_resolved_at(
        self, pg_conn
    ) -> None:
        _seed_instrument(pg_conn, EURUSD)
        _seed_instrument(pg_conn, BTCUSDT)
        discrepancies = _two_discrepancies()
        ids = record_discrepancies(pg_conn, discrepancies, datetime.now(UTC))

        resolve(pg_conn, ids[0])

        open_ids = {discrepancy_id for discrepancy_id, _ in get_open_discrepancies(pg_conn)}
        assert ids[0] not in open_ids
        assert ids[1] in open_ids

        row = pg_conn.execute(
            schema.reconciliation_log.select().where(schema.reconciliation_log.c.id == ids[0])
        ).fetchone()
        assert row.resolved is True
        assert row.resolved_at is not None
