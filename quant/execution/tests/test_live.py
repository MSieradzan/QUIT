"""Live-deployment tests (design.md §5 WP19, plan.md task 4.7) — against the real
`pg_conn` transactional fixture (seeding real `strategies`/`instruments`/
`broker_symbol_map` rows), same justification WP9/WP10/WP11/WP14/WP13 used: this module
reads/writes the real `strategies` row and assembles real `Portfolio`/`Risk`/
`IBKRBroker`/`OrderEngine`/`OrchestrationLoop` instances, so a fake connection wouldn't
exercise the real wiring.

`git_is_clean`/`current_git_sha` are stubbed in every test (constructor-injection,
mirroring `IBKRConfig.ib_factory`'s own testability pattern) so nothing here depends on
this session's actual git state. `IBKRBroker`'s `ib_factory` is overridden with a local
`AutoFillFakeIB` (no real Gateway connection, same "fake transport" principle
`execution/tests/brokers/test_ibkr.py` already established) that fires a full
synchronous fill on `placeOrder`, so the full Strategy -> Portfolio -> Risk ->
IBKRBroker -> OrderEngine -> Portfolio.record_fill chain can be proven by actually
running the assembled loop, not by inspection.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, ClassVar

import ib_async as ibapi
import pytest
from quant_common import schema
from quant_common.enums import InstrumentClass
from quant_common.testing import make_tick
from quant_common.types import ExecutionResult, TargetPosition, Tick
from quant_execution.brokers.ibkr import IBKRConfig
from quant_execution.live import (
    DEFAULT_MAX_DRAWDOWN_PCT,
    DEFAULT_MAX_GROSS_EXPOSURE_GBP,
    STRATEGY_FILE_MAP,
    LiveApprovalError,
    _hash_file,
    approve_live,
    build_live_loop,
    check_live_approval,
)
from quant_portfolio.ledger import Portfolio
from quant_strategy.base import Strategy

STRATEGY_ID = "MA_VOL_V1"
INSTRUMENT_ID = "EUR/USD"
REAL_HASH = _hash_file(STRATEGY_FILE_MAP[STRATEGY_ID])
FAKE_GIT_SHA = "a1b2c3d4e5f6"


class _FakeEvent:
    def __init__(self) -> None:
        self._handlers: list[Callable[..., None]] = []

    def __iadd__(self, handler: Callable[..., None]) -> "_FakeEvent":
        self._handlers.append(handler)
        return self

    def emit(self, *args: Any) -> None:
        for handler in self._handlers:
            handler(*args)


class AutoFillFakeIB:
    """`IBClient` test double that fully, synchronously fills every order it's given —
    no real network, no real IB Gateway — so a single `loop.run([...])` call exercises
    the whole chain end to end, same role `PaperBroker`'s synchronous fills play for
    WP11's own `test_loop.py`."""

    def __init__(self, fill_price: Decimal) -> None:
        self.execDetailsEvent = _FakeEvent()
        self._fill_price = fill_price
        self.placed: list[tuple[ibapi.Contract, ibapi.Order]] = []
        self._exec_counter = 0

    def connect(self, host: str, port: int, clientId: int) -> None:
        pass

    def isConnected(self) -> bool:
        return True

    def placeOrder(self, contract: ibapi.Contract, order: ibapi.Order) -> ibapi.Trade:
        self.placed.append((contract, order))
        trade = ibapi.Trade(contract=contract, order=order)
        self._exec_counter += 1
        execution = ibapi.Execution(
            execId=f"exec-{self._exec_counter}",
            shares=order.totalQuantity,
            price=self._fill_price,
            time=datetime.now(UTC),
        )
        fill = ibapi.Fill(
            contract=contract,
            execution=execution,
            commissionReport=ibapi.CommissionReport(),
            time=datetime.now(UTC),
        )
        self.execDetailsEvent.emit(trade, fill)
        return trade

    def cancelOrder(self, order: ibapi.Order) -> None:
        pass

    def positions(self) -> list[ibapi.Position]:
        return []

    def accountSummary(self) -> list[ibapi.AccountValue]:
        return []

    def openTrades(self) -> list[ibapi.Trade]:
        return []


class _StubStrategy(Strategy):
    id: ClassVar[str] = STRATEGY_ID
    version: ClassVar[str] = "1.0.0"
    required_lookback: ClassVar[timedelta] = timedelta(0)

    def __init__(self, target: TargetPosition | None) -> None:
        self._target = target
        self.execution_results: list[ExecutionResult] = []

    def on_tick(self, tick: Tick, history: object) -> TargetPosition | None:
        return self._target

    def on_execution_result(self, result: ExecutionResult) -> None:
        self.execution_results.append(result)


def _seed_strategy_and_instrument(
    pg_conn: Any, *, approved_hash: str | None = None, git_sha: str = FAKE_GIT_SHA
) -> None:
    pg_conn.execute(
        schema.instruments.insert().values(
            id=INSTRUMENT_ID,
            instrument_class=InstrumentClass.FX.value,
            base_ccy="EUR",
            quote_ccy="USD",
            tick_size=Decimal("0.00001"),
            lot_size=Decimal("1000"),
        )
    )
    pg_conn.execute(
        schema.strategies.insert().values(
            id=STRATEGY_ID,
            version="1.0.0",
            git_sha=git_sha,
            approved_hash=approved_hash,
            enabled=True,
            stage="live",
        )
    )


def _git_sha_stub(sha: str = FAKE_GIT_SHA) -> Callable[[], str]:
    return lambda: sha


def test_default_risk_limits_are_conservative() -> None:
    assert DEFAULT_MAX_GROSS_EXPOSURE_GBP == Decimal("1000")
    assert DEFAULT_MAX_DRAWDOWN_PCT == Decimal("0.05")


def test_approve_live_on_clean_tree_writes_hash_and_sha(pg_conn: Any) -> None:
    _seed_strategy_and_instrument(pg_conn, approved_hash=None, git_sha="old-sha")

    returned_hash = approve_live(
        pg_conn,
        STRATEGY_ID,
        git_is_clean=lambda: True,
        current_git_sha=_git_sha_stub("new-sha"),
    )

    assert returned_hash == REAL_HASH
    row = pg_conn.execute(
        schema.strategies.select().where(schema.strategies.c.id == STRATEGY_ID)
    ).fetchone()
    assert row.approved_hash == REAL_HASH
    assert row.git_sha == "new-sha"


def test_approve_live_refuses_on_dirty_tree(pg_conn: Any) -> None:
    _seed_strategy_and_instrument(pg_conn, approved_hash=None, git_sha="old-sha")

    with pytest.raises(LiveApprovalError, match="not clean"):
        approve_live(
            pg_conn, STRATEGY_ID, git_is_clean=lambda: False, current_git_sha=_git_sha_stub()
        )

    row = pg_conn.execute(
        schema.strategies.select().where(schema.strategies.c.id == STRATEGY_ID)
    ).fetchone()
    assert row.approved_hash is None
    assert row.git_sha == "old-sha"


def test_approve_live_raises_for_unknown_strategy_id(pg_conn: Any) -> None:
    with pytest.raises(LiveApprovalError, match="no source file registered"):
        approve_live(pg_conn, "NO_SUCH_STRATEGY", git_is_clean=lambda: True)


def test_check_live_approval_passes_on_matching_hash_and_sha(pg_conn: Any) -> None:
    _seed_strategy_and_instrument(pg_conn, approved_hash=REAL_HASH, git_sha=FAKE_GIT_SHA)

    check_live_approval(
        pg_conn, STRATEGY_ID, [STRATEGY_ID], current_git_sha=_git_sha_stub(FAKE_GIT_SHA)
    )


def test_check_live_approval_raises_when_not_in_allow_list(pg_conn: Any) -> None:
    _seed_strategy_and_instrument(pg_conn, approved_hash=REAL_HASH, git_sha=FAKE_GIT_SHA)

    with pytest.raises(LiveApprovalError, match="LIVE_APPROVED_STRATEGY_IDS"):
        check_live_approval(
            pg_conn, STRATEGY_ID, [], current_git_sha=_git_sha_stub(FAKE_GIT_SHA)
        )


def test_check_live_approval_raises_on_hash_mismatch(pg_conn: Any) -> None:
    _seed_strategy_and_instrument(pg_conn, approved_hash="sha256:deadbeef", git_sha=FAKE_GIT_SHA)

    with pytest.raises(LiveApprovalError, match="does not match"):
        check_live_approval(
            pg_conn, STRATEGY_ID, [STRATEGY_ID], current_git_sha=_git_sha_stub(FAKE_GIT_SHA)
        )


def test_check_live_approval_raises_on_git_sha_mismatch(pg_conn: Any) -> None:
    _seed_strategy_and_instrument(pg_conn, approved_hash=REAL_HASH, git_sha=FAKE_GIT_SHA)

    with pytest.raises(LiveApprovalError, match="running git sha"):
        check_live_approval(
            pg_conn, STRATEGY_ID, [STRATEGY_ID], current_git_sha=_git_sha_stub("different-sha")
        )


def _ibkr_config(pg_conn: Any, fake: AutoFillFakeIB) -> IBKRConfig:
    return IBKRConfig(
        host="127.0.0.1", port=7497, client_id=1, db_conn=pg_conn, ib_factory=lambda: fake
    )


def test_build_live_loop_raises_before_constructing_broker_on_approval_failure(
    pg_conn: Any,
) -> None:
    _seed_strategy_and_instrument(pg_conn, approved_hash="sha256:deadbeef", git_sha=FAKE_GIT_SHA)
    fake = AutoFillFakeIB(fill_price=Decimal("1.10010"))
    strategy = _StubStrategy(None)

    with pytest.raises(LiveApprovalError, match="does not match"):
        build_live_loop(
            pg_conn,
            strategy,
            ibkr_config=_ibkr_config(pg_conn, fake),
            approved_ids=[STRATEGY_ID],
            current_git_sha=_git_sha_stub(FAKE_GIT_SHA),
        )

    assert fake.placed == []


def test_build_live_loop_assembles_and_runs_against_fake_ibkr(pg_conn: Any) -> None:
    _seed_strategy_and_instrument(pg_conn, approved_hash=REAL_HASH, git_sha=FAKE_GIT_SHA)
    pg_conn.execute(
        schema.broker_symbol_map.insert().values(
            instrument_id=INSTRUMENT_ID, broker_name="ibkr", broker_symbol="EURUSD"
        )
    )
    Portfolio(pg_conn).create_ledger(STRATEGY_ID, Decimal("1_000_000"), Decimal("0.5"))
    fake = AutoFillFakeIB(fill_price=Decimal("1.10010"))
    target = TargetPosition(
        strategy_id=STRATEGY_ID,
        instrument_id=INSTRUMENT_ID,
        native_size=Decimal("10000"),
        equity_value_gbp=Decimal("500.00"),
        timestamp=datetime.now(UTC),
    )
    strategy = _StubStrategy(target)

    loop = build_live_loop(
        pg_conn,
        strategy,
        ibkr_config=_ibkr_config(pg_conn, fake),
        # A large headroom here, not the small conservative DEFAULT_*, so this test
        # proves the assembly/wiring runs a request through to a real fill — the same
        # "big headroom for a passthrough wiring test" precedent WP11's own
        # test_loop.py uses (max_gross_exposure_gbp=1_000_000). Risk's own clamping
        # behaviour against a tight cap is already covered by quant_risk/tests/test_engine.py,
        # not re-tested here.
        max_gross_exposure_gbp=Decimal("1_000_000"),
        max_drawdown_pct=Decimal("0.5"),
        approved_ids=[STRATEGY_ID],
        current_git_sha=_git_sha_stub(FAKE_GIT_SHA),
    )
    results = loop.run([make_tick(instrument_id=INSTRUMENT_ID)])

    assert len(fake.placed) == 1
    assert len(results) == 1
    result = results[0]
    assert result.filled_qty == Decimal("10000")
    assert result.avg_fill_price == Decimal("1.10010")
    assert strategy.execution_results == [result]
