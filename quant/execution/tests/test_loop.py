"""Orchestration-loop tests (design.md §1/§5 WP11, plan.md task 3.8), against the root
`pg_conn` transactional fixture — this module writes real `orders`/`fills`/`positions`/
`strategy_ledgers`/`risk_events` rows and reads/writes through real `Portfolio`/`Risk`
instances, so a fake connection wouldn't exercise the real wiring (same justification
WP9/WP10/WP14 used for their own tests).

A deterministic test-local `Strategy` double stands in for a real strategy (mirrors
`backtest/event/tests/test_backtester.py`'s stub-`Strategy` pattern) — this WP tests the
wiring between already-tested interfaces, not strategy logic or the no-lookahead property
(WP3/WP4's job).
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import ClassVar

from quant_common import schema
from quant_common.enums import OrderStatus
from quant_common.testing import make_tick
from quant_common.types import ExecutionResult, TargetPosition, Tick
from quant_execution.brokers.paper import ConstantPriceModel, PaperBroker
from quant_execution.loop import OrchestrationLoop
from quant_execution.order_engine import OrderEngine
from quant_portfolio.ledger import Portfolio
from quant_risk.engine import Risk
from quant_strategy.base import Strategy

STRATEGY_ID = "ma-vol-eurusd"
INSTRUMENT_ID = "EUR/USD"
QUOTES = {INSTRUMENT_ID: (Decimal("1.10000"), Decimal("1.10010"))}


class _StubStrategy(Strategy):
    id: ClassVar[str] = STRATEGY_ID
    version: ClassVar[str] = "1.0.0"
    required_lookback: ClassVar[timedelta] = timedelta(0)

    def __init__(self, target: TargetPosition | None) -> None:
        self._target = target
        self.on_tick_calls: list[tuple[Tick, Sequence[Tick]]] = []
        self.execution_results: list[ExecutionResult] = []

    def on_tick(self, tick: Tick, history: Sequence[Tick]) -> TargetPosition | None:
        self.on_tick_calls.append((tick, list(history)))
        return self._target

    def on_execution_result(self, result: ExecutionResult) -> None:
        self.execution_results.append(result)


def _seed_strategy_and_instrument(
    pg_conn, strategy_id: str = STRATEGY_ID, instrument_id: str = INSTRUMENT_ID
) -> None:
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
    pg_conn.execute(
        schema.strategies.insert().values(
            id=strategy_id,
            version="1.0.0",
            git_sha="deadbeef",
            approved_hash=None,
            enabled=True,
            stage="test",
        )
    )


def _target(**overrides: object) -> TargetPosition:
    defaults: dict[str, object] = {
        "strategy_id": STRATEGY_ID,
        "instrument_id": INSTRUMENT_ID,
        "native_size": Decimal("10000"),
        "equity_value_gbp": Decimal("500.00"),
        "timestamp": datetime.now(UTC),
    }
    defaults.update(overrides)
    return TargetPosition(**defaults)  # type: ignore[arg-type]


def _make_loop(
    pg_conn,
    strategy: Strategy,
    *,
    max_gross_exposure_gbp: Decimal = Decimal("1_000_000"),
    max_drawdown_pct: Decimal = Decimal("0.5"),
    precedence: str = "portfolio_first",
) -> tuple[OrchestrationLoop, Portfolio, Risk]:
    portfolio = Portfolio(pg_conn)
    risk = Risk(pg_conn, max_gross_exposure_gbp, max_drawdown_pct)
    broker = PaperBroker(price_model=ConstantPriceModel(QUOTES), initial_cash=Decimal("1_000_000"))
    order_engine = OrderEngine(broker)
    loop = OrchestrationLoop(
        pg_conn, strategy, portfolio, risk, order_engine, precedence=precedence  # type: ignore[arg-type]
    )
    return loop, portfolio, risk


def test_passthrough_request_fills_and_records(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("1_000_000"), Decimal("0.5"))
    strategy = _StubStrategy(_target())
    loop, portfolio, _risk = _make_loop(pg_conn, strategy)

    result = loop.process_tick(make_tick(instrument_id=INSTRUMENT_ID), [])

    assert result is not None
    assert result.status is OrderStatus.FILLED
    assert result.filled_qty == Decimal("10000")
    assert result.avg_fill_price == Decimal("1.10010")
    assert result.rejection_reason is None
    assert strategy.execution_results == [result]

    order_row = pg_conn.execute(
        schema.orders.select().where(schema.orders.c.order_id == result.order_id)
    ).fetchone()
    assert order_row.status == "filled"

    fill_rows = pg_conn.execute(
        schema.fills.select().where(schema.fills.c.order_id == result.order_id)
    ).fetchall()
    assert len(fill_rows) == 1

    position = portfolio._conn.execute(
        schema.positions.select().where(schema.positions.c.strategy_id == STRATEGY_ID)
    ).fetchone()
    assert position.net_qty == Decimal("10000")

    # Portfolio's virtual ledger moves cash_gbp only by realized P&L (design.md §3.3,
    # quant_portfolio.ledger's documented model) — opening a fresh position realizes
    # nothing yet, so cash_gbp is unchanged and the mark-to-fill unrealized P&L is zero.
    ledger = portfolio.get_ledger(STRATEGY_ID)
    assert ledger.cash_gbp == Decimal("1_000_000")
    assert ledger.realized_pnl_gbp == Decimal("0")
    assert ledger.unrealized_pnl_gbp == Decimal("0")


def test_portfolio_clamps_request_below_broker_size(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    # A pot big enough for only 1000 units' worth of notional at ~1.1 price.
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("1100"), Decimal("0.5"))
    requested = _target(native_size=Decimal("10000"), equity_value_gbp=Decimal("11000"))
    strategy = _StubStrategy(requested)
    loop, _portfolio, _risk = _make_loop(pg_conn, strategy)

    result = loop.process_tick(make_tick(instrument_id=INSTRUMENT_ID), [])

    assert result is not None
    assert result.status is OrderStatus.FILLED
    assert result.filled_qty == Decimal("1000")


def test_risk_clamps_further_than_portfolio(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("1_000_000"), Decimal("0.5"))
    requested = _target(native_size=Decimal("10000"), equity_value_gbp=Decimal("11000"))
    strategy = _StubStrategy(requested)
    loop, _portfolio, _risk = _make_loop(pg_conn, strategy, max_gross_exposure_gbp=Decimal("1100"))

    result = loop.process_tick(make_tick(instrument_id=INSTRUMENT_ID), [])

    assert result is not None
    assert result.status is OrderStatus.FILLED
    assert result.filled_qty == Decimal("1000")


def test_shrunk_to_zero_by_portfolio_is_rejected_with_no_fill(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("0"), Decimal("0.5"))
    strategy = _StubStrategy(_target())
    loop, portfolio, _risk = _make_loop(pg_conn, strategy)

    result = loop.process_tick(make_tick(instrument_id=INSTRUMENT_ID), [])

    assert result is not None
    assert result.status is OrderStatus.REJECTED
    assert result.filled_qty == Decimal(0)
    assert result.avg_fill_price is None
    assert result.rejection_reason == "shrunk to zero by the portfolio pre-trade check"
    assert strategy.execution_results == [result]

    fill_rows = pg_conn.execute(schema.fills.select()).fetchall()
    assert fill_rows == []
    order_row = pg_conn.execute(
        schema.orders.select().where(schema.orders.c.order_id == result.order_id)
    ).fetchone()
    assert order_row.status == "rejected"

    with_ledger_untouched = portfolio.get_ledger(STRATEGY_ID)
    assert with_ledger_untouched.realized_pnl_gbp == Decimal(0)


def test_shrunk_to_zero_by_risk_is_rejected_naming_risk_stage(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("1_000_000"), Decimal("0.5"))
    strategy = _StubStrategy(_target())
    loop, _portfolio, _risk = _make_loop(pg_conn, strategy, max_gross_exposure_gbp=Decimal("0"))

    result = loop.process_tick(make_tick(instrument_id=INSTRUMENT_ID), [])

    assert result is not None
    assert result.status is OrderStatus.REJECTED
    assert result.rejection_reason == "shrunk to zero by the risk pre-trade check"


def test_precedence_risk_first_reports_risk_as_blocking_stage_when_both_would_zero(
    pg_conn,
) -> None:
    _seed_strategy_and_instrument(pg_conn)
    # Portfolio alone would zero this (empty pot); Risk alone would also zero it
    # (zero exposure headroom) — with risk_first, risk is applied first and still
    # produces zero, then portfolio is applied to that already-zero result, so the
    # *reported* blocking stage is whichever ran first and already hit zero: risk.
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("0"), Decimal("0.5"))
    strategy = _StubStrategy(_target())
    loop, _portfolio, _risk = _make_loop(
        pg_conn, strategy, max_gross_exposure_gbp=Decimal("0"), precedence="risk_first"
    )

    result = loop.process_tick(make_tick(instrument_id=INSTRUMENT_ID), [])

    assert result is not None
    assert result.rejection_reason == "shrunk to zero by the risk pre-trade check"


def test_precedence_portfolio_first_reports_portfolio_when_both_would_zero(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("0"), Decimal("0.5"))
    strategy = _StubStrategy(_target())
    loop, _portfolio, _risk = _make_loop(
        pg_conn, strategy, max_gross_exposure_gbp=Decimal("0"), precedence="portfolio_first"
    )

    result = loop.process_tick(make_tick(instrument_id=INSTRUMENT_ID), [])

    assert result is not None
    assert result.rejection_reason == "shrunk to zero by the portfolio pre-trade check"


def test_manual_halt_blocks_new_orders_through_the_loop_and_resume_unblocks(pg_conn) -> None:
    """Halt/resume hits the same code path through this loop — verified by test, not
    inspection (PROGRESS.md's explicit WP11 acceptance criterion). A manually inserted open
    risk_events row is exactly what WP18's future `quant control halt` CLI will insert."""
    _seed_strategy_and_instrument(pg_conn)
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("1_000_000"), Decimal("0.5"))
    strategy = _StubStrategy(_target())
    loop, _portfolio, _risk = _make_loop(pg_conn, strategy)

    risk_event_id = str(uuid.uuid4())
    pg_conn.execute(
        schema.risk_events.insert().values(
            id=risk_event_id,
            scope="global",
            reason="manual",
            action="halt_new_orders",
            triggered_at=datetime.now(UTC),
            cleared_at=None,
        )
    )

    halted_result = loop.process_tick(make_tick(instrument_id=INSTRUMENT_ID), [])
    assert halted_result is not None
    assert halted_result.status is OrderStatus.REJECTED
    assert halted_result.rejection_reason == "shrunk to zero by the risk pre-trade check"

    pg_conn.execute(
        schema.risk_events.update()
        .where(schema.risk_events.c.id == risk_event_id)
        .values(cleared_at=datetime.now(UTC))
    )

    resumed_result = loop.process_tick(make_tick(instrument_id=INSTRUMENT_ID), [])
    assert resumed_result is not None
    assert resumed_result.status is OrderStatus.FILLED


def test_on_tick_returning_none_does_nothing(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("1_000_000"), Decimal("0.5"))
    strategy = _StubStrategy(None)
    loop, _portfolio, _risk = _make_loop(pg_conn, strategy)

    result = loop.process_tick(make_tick(instrument_id=INSTRUMENT_ID), [])

    assert result is None
    assert strategy.execution_results == []
    assert pg_conn.execute(schema.orders.select()).fetchall() == []


def test_run_builds_history_excluding_the_current_tick(pg_conn) -> None:
    _seed_strategy_and_instrument(pg_conn)
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("1_000_000"), Decimal("0.5"))
    strategy = _StubStrategy(None)
    loop, _portfolio, _risk = _make_loop(pg_conn, strategy)

    ticks = [
        make_tick(instrument_id=INSTRUMENT_ID, timestamp=datetime.now(UTC) + timedelta(seconds=i))
        for i in range(3)
    ]

    loop.run(ticks)

    assert len(strategy.on_tick_calls) == 3
    for i, (tick, history) in enumerate(strategy.on_tick_calls):
        assert tick == ticks[i]
        assert list(history) == ticks[:i]
