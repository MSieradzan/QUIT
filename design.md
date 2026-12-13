# Quant Trading System — Technical Design Spec

Status: concretizes `plan.md` (v2) for implementation, now across all five phases. Where `plan.md` named a module or a type ("`common/` dataclasses: `Instrument`, `Tick`, ...") this document gives it actual fields, actual table columns, and actual method signatures. Nothing here overrides a decision in `plan.md` — every section below cross-references the `plan.md` line it concretizes. Phases 4-5 (live IBKR, FastAPI/React dashboard, alerting, scale-out) now get the same structural treatment as Phases 1-3, with particular attention to where extension points live (broker connections, alert sinks) so adding the next one later follows an established pattern instead of inventing a new shape each time.

A few choices below aren't yet decided in `plan.md` and are called out inline as **Assumption** — flagged so they can be vetoed rather than silently baked in.

---

## 1. Project structure and technology stack

Technology choices are unchanged from `plan.md`'s Tooling & Libraries table — this section only turns the module list (`plan.md` lines 146-160) into an actual file tree.

```
QUIT/
├── pyproject.toml                 # uv workspace root: [tool.uv.workspace] members = ["quant/*"]
├── uv.lock
├── docker-compose.yml             # local Postgres + MLflow
├── .env                           # gitignored
├── .env.example                   # committed, every key as a placeholder
├── live_algos.env                 # gitignored
├── live_algos.env.example
├── alembic.ini
├── alembic/
│   └── versions/
├── .github/
│   └── workflows/
│       └── ci.yml
└── quant/
    ├── common/
    │   ├── pyproject.toml
    │   ├── src/quant_common/
    │   │   ├── __init__.py
    │   │   ├── types.py           # Instrument, Tick, TargetPosition, Order, Fill, Position, ExecutionResult
    │   │   ├── enums.py           # InstrumentClass, Side, OrderStatus
    │   │   └── testing.py         # factory helpers shared by every module's tests
    │   └── tests/
    ├── data/
    │   ├── pyproject.toml
    │   ├── src/quant_data/
    │   │   ├── ingestion.py
    │   │   ├── registry.py        # instrument registry (Postgres-backed)
    │   │   ├── storage.py         # DuckLake/Parquet tick storage
    │   │   └── replay.py          # Replay interface used by both backtesters
    │   └── tests/
    ├── research/
    │   ├── src/quant_research/
    │   │   ├── features.py        # rolling MA, rolling volatility
    │   │   └── sweep.py           # hyperparameter sweep + walk-forward harness
    │   └── tests/
    ├── strategy/
    │   ├── src/quant_strategy/
    │   │   ├── base.py            # Strategy ABC
    │   │   └── ma_vol.py          # first strategy: 5-min MA + volatility rule
    │   └── tests/
    ├── backtest/
    │   ├── vector/
    │   │   ├── src/quant_backtest_vector/
    │   │   └── tests/
    │   └── event/
    │       ├── src/quant_backtest_event/
    │       └── tests/             # hypothesis-based lookahead property test lives here
    ├── evaluation/
    │   ├── src/quant_evaluation/
    │   │   └── metrics.py         # pure functions: sharpe, sortino, drawdown, markouts, MC, cost stress
    │   └── tests/
    ├── reporting/                 # custom reporting/artifacts — see "Reporting/artifacts" below
    │   ├── pyproject.toml         # own deps (plotting/templating), kept out of evaluation/ and common/
    │   ├── src/quant_reporting/
    │   │   ├── artifacts.py       # equity curve chart, tear sheet HTML, cost-stress table
    │   │   └── mlflow_sink.py     # renders + logs the artifact set to an MLflow run
    │   └── tests/
    ├── portfolio/
    │   ├── src/quant_portfolio/
    │   │   └── ledger.py
    │   └── tests/
    ├── risk/
    │   ├── src/quant_risk/
    │   │   └── engine.py
    │   └── tests/
    ├── execution/
    │   ├── src/quant_execution/
    │   │   ├── broker.py          # Broker ABC + AccountState
    │   │   ├── brokers/           # one file per broker — see "Broker and alert-sink locations" below
    │   │   │   ├── __init__.py    # BROKER_REGISTRY, get_broker(name, config)
    │   │   │   ├── paper.py       # PaperBroker (Phase 3)
    │   │   │   └── ibkr.py        # IBKRBroker (Phase 4)
    │   │   ├── order_engine.py    # idempotency, netting
    │   │   ├── reconciliation.py  # Phase 4: Postgres-vs-broker discrepancy detection
    │   │   └── loop.py            # orchestration loop: Strategy -> Portfolio -> Risk -> Broker; also halt/resume
    │   └── tests/
    │       └── brokers/           # per-broker test suite, mirrors brokers/ (see §4)
    └── monitoring/
        ├── src/quant_monitoring/
        │   ├── cli.py              # Phase 1-3: terminal view
        │   ├── api/                # Phase 4: FastAPI backend
        │   │   ├── main.py
        │   │   └── routes.py
        │   ├── web/                # Phase 4: React/TS/Vite/Tailwind dashboard (separate npm project)
        │   └── alerting/           # Phase 4-5: one file per alert sink, same pattern as brokers/
        │       ├── __init__.py     # AlertSink ABC, ALERT_SINK_REGISTRY
        │       ├── console.py      # Phase 4: visual/console-only
        │       ├── slack.py        # Phase 5
        │       └── discord.py      # Phase 5
        └── tests/
```

Each module's `pyproject.toml` declares only the dependencies it actually needs (e.g. `backtest/vector` depends on `vectorbt`/pandas; nothing else does); the root `pyproject.toml` ties them into one workspace with one `uv.lock`.

### Broker and alert-sink locations — the extension pattern

Concretizes `plan.md` decision 8 ("extensible interface") and the Phase 5 "more brokers" note (line 232). Every integration with an external system-of-record lives in its own file inside a small `.../<kind>s/` package — one file per concrete implementation, registered in that package's `__init__.py`. `execution/.../brokers/` and `monitoring/.../alerting/` both follow this shape:

- `brokers/paper.py` → `PaperBroker(Broker)` (Phase 3). `brokers/ibkr.py` → `IBKRBroker(Broker)` (Phase 4, built on `ib_async`).
- `alerting/console.py` → visual/console-only sink (Phase 4, per `plan.md` decision 9). `alerting/slack.py` / `alerting/discord.py` → webhook sinks (Phase 5).

**To add a new broker:** create `brokers/<name>.py` implementing the `Broker` ABC (§3.2) end to end; add it to `BROKER_REGISTRY` in `brokers/__init__.py`; add its connection config keys to `.env.example`; add a test module under `execution/tests/brokers/<name>/` following §4's pattern. Nothing outside `execution/` changes — `Portfolio`, `Risk`, and the orchestration loop in `loop.py` only ever see the `Broker` interface, never a concrete class.

**To add a new alert sink:** same shape, one level up — implement `AlertSink` (§3.5), register it in `ALERT_SINK_REGISTRY`, done. The dashboard and CLI publish `AlertEvent`s to whichever sinks are registered; they never know which ones are active.

This is also where Phase 5's "more strategies/instruments/brokers" (`plan.md` line 232) cashes out structurally: a new strategy is a new file in `strategy/`, a new broker is a new file in `brokers/`, a new instrument is a new row in `instruments` (§2.2) — none of it requires touching `Portfolio`, `Risk`, or the orchestration loop, because all three only ever depend on the `Strategy`/`Broker` interfaces (§3), never on a concrete implementation.

### Reporting/artifacts — why a separate module

Concretizes "full customised reporting/artifacts" — not named in `plan.md`, flagged here as an **addition**, not a reinterpretation of an existing decision. Yes: a separate top-level module, `quant/reporting/`, not folded into `evaluation/`. Two reasons:

- **Dependency isolation.** `evaluation/metrics.py` is a pure-function library on numpy/scipy only (`plan.md`'s Tooling table) and is imported by the *live* pipeline (`plan.md` decision 5) — it has to stay lightweight and side-effect-free. Rendering charts/HTML needs a plotting + templating stack (this spec proposes **plotly** for charts, since its JSON spec is directly reusable by the Phase 4 React dashboard — one charting implementation, not two — and **jinja2** for HTML tear sheets); that weight has no business being pulled into a process that just wants to compute a Sharpe ratio.
- **Reuse across consumers.** The same render functions back two call sites at different times: `research/sweep.py` logs a rendered report per sweep run to MLflow now (§3.10, WP7); the Phase 4 FastAPI backend renders the same report on demand from live Postgres data later (WP16). One implementation serving both, mirroring the "one shared library for backtest and live" pattern `plan.md` decision 5 already establishes for `evaluation/` itself.

`reporting/` depends on `evaluation/`'s output types and `common/`'s dataclasses, never the other way — `evaluation/` has no idea `reporting/` exists, so the pure-function library stays provable in isolation.

> **Assumption:** plotly + jinja2 as the rendering stack, and MLflow's artifact API (`mlflow.log_figure`/`log_text`) as where backtest-side reports land. Not stated in `plan.md`'s Tooling table; flagged for veto before `reporting/pyproject.toml` is written.

---

## 2. Database schema and shared data models

### 2.1 `common/` dataclasses (concretizes `plan.md` line 148 and decision 0)

All timestamp fields are UTC, timezone-aware `datetime` per `plan.md`'s Time standardization convention (line 70). All money/quantity fields use `Decimal`, never `float`.

> **Assumption:** `Decimal` over `float` for price/quantity/money fields. Not stated in `plan.md`; chosen because this system reconciles against a real broker account (`plan.md` line 131) and float drift compounds badly there. Revisit only if a specific numeric library downstream forces a cast to float at its boundary (e.g. numpy/vectorbt arrays) — in that case the conversion happens at that boundary, not in `common/`.

```python
# quant/common/src/quant_common/enums.py
class InstrumentClass(Enum):
    FX = "fx"
    CRYPTO = "crypto"

class Side(Enum):
    BUY = "buy"
    SELL = "sell"

class OrderStatus(Enum):
    PENDING = "pending"
    PARTIAL = "partial"
    FILLED = "filled"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
```

```python
# quant/common/src/quant_common/types.py

@dataclass(frozen=True)
class Instrument:
    id: str                          # canonical symbol, e.g. "EUR/USD", "BTC/USDT"
    instrument_class: InstrumentClass
    base_ccy: str
    quote_ccy: str
    tick_size: Decimal
    lot_size: Decimal
    # no broker/venue field — symbol mapping per broker is a separate, still-open concern (plan.md line 117)

@dataclass(frozen=True)
class Tick:
    instrument_id: str
    timestamp: datetime              # UTC, tz-aware
    bid: Decimal
    ask: Decimal
    bid_size: Decimal | None = None
    ask_size: Decimal | None = None

@dataclass(frozen=True)
class TargetPosition:
    strategy_id: str
    instrument_id: str
    native_size: Decimal             # signed: + long, - short; instrument-native units
    equity_value_gbp: Decimal        # normalized value in the fixed base currency (plan.md decision 0)
    timestamp: datetime

@dataclass
class Order:
    order_id: str                    # UUID; also the idempotency key (plan.md decision 8)
    strategy_id: str
    instrument_id: str
    side: Side
    requested_qty: Decimal
    status: OrderStatus
    broker_order_id: str | None      # set once broker acknowledges; many order_ids -> one broker_order_id when netted
    created_at: datetime
    updated_at: datetime

@dataclass(frozen=True)
class Fill:
    fill_id: str
    order_id: str                    # which internal order this fill is allocated to
    qty: Decimal
    price: Decimal
    fill_time: datetime

@dataclass
class Position:
    strategy_id: str
    instrument_id: str
    net_qty: Decimal
    avg_price: Decimal
    updated_at: datetime

@dataclass(frozen=True)
class ExecutionResult:
    """The feedback-loop payload (plan.md line 93-94): what actually happened to a
    requested trade, fed back to the strategy before its next on_tick call."""
    order_id: str
    status: OrderStatus
    filled_qty: Decimal
    avg_fill_price: Decimal | None
    rejection_reason: str | None     # populated when Portfolio/Risk shrank or rejected the request
```

> **Assumption:** `Tick` is a single quote-style shape (bid/ask + sizes) shared by FX and crypto, rather than two different tick shapes. `plan.md` requires feature/strategy code to be identical between backtest and live (line 250) and names "one `Strategy` interface" as a hard requirement (decision 3) — a single `Tick` shape is what makes that possible without per-venue branching. This assumes the crypto feed exposes top-of-book bid/ask, not trade-prints-only; if the chosen crypto vendor (still open, `plan.md` line 138) only offers trade prints, this needs revisiting before `data/ingestion.py` is written.

### 2.2 Postgres schema (concretizes `plan.md` decisions 6, 7, 8 and lines 85-87)

Defined as SQLAlchemy Core `Table` objects (not full ORM, per `plan.md` line 25), migrated via alembic.

| Table | Key columns | Notes |
|---|---|---|
| `instruments` | `id (pk, text)`, `instrument_class`, `base_ccy`, `quote_ccy`, `tick_size (numeric)`, `lot_size (numeric)` | Mirrors `Instrument`. No broker column (`plan.md` line 117, 139). |
| `strategies` | `id (pk)`, `version`, `git_sha`, `approved_hash`, `enabled (bool)`, `stage (text)` | Backs `live_algos.env` gating (`plan.md` lines 44-53): `approved_hash`/`git_sha` are what `quant approve-live` writes and what the live engine re-checks at startup. |
| `strategy_ledgers` | `strategy_id (fk)`, `cash_gbp (numeric)`, `realized_pnl_gbp`, `unrealized_pnl_gbp`, `reinvestment_factor (numeric)`, `updated_at` | Portfolio's per-strategy virtual ledger (`plan.md` decision 6). One row per strategy, not derived from the broker account. |
| `orders` | `order_id (pk, text/uuid)`, `strategy_id (fk)`, `instrument_id (fk)`, `side`, `requested_qty (numeric)`, `status`, `broker_order_id (text, nullable, indexed)`, `created_at`, `updated_at` | `order_id` is the idempotency key. `broker_order_id` is many-to-one: several `orders` rows can share one `broker_order_id` when netted (`plan.md` line 87). |
| `fills` | `fill_id (pk)`, `order_id (fk -> orders.order_id)`, `broker_fill_id (text, nullable)`, `qty (numeric)`, `price (numeric)`, `fill_time` | A netted broker fill is split across the contributing `orders` rows proportionally to requested size (`plan.md` line 87) — each split lands as its own `fills` row against the right `order_id`. |
| `positions` | `strategy_id (fk)`, `instrument_id (fk)`, `net_qty (numeric)`, `avg_price (numeric)`, `updated_at` | Per-strategy virtual position, PK `(strategy_id, instrument_id)`. |
| `broker_positions` | `instrument_id (fk)`, `net_qty (numeric)`, `as_of` | Raw broker-reported state, kept separate from `positions` specifically so reconciliation (next table) has two independent figures to compare (`plan.md` decision 8). |
| `reconciliation_log` | `id (pk)`, `instrument_id (fk)`, `postgres_qty`, `broker_qty`, `discrepancy`, `resolved (bool)`, `detected_at`, `resolved_at` | One row per detected Postgres-vs-broker mismatch; while `resolved = false`, risk/sizing code reads whichever of `postgres_qty`/`broker_qty` implies the higher risk (`plan.md` lines 131, 280). |
| `risk_events` | `id (pk)`, `scope (global/strategy)`, `reason`, `action`, `triggered_at`, `cleared_at` | Records halt-new-orders-only events (`plan.md` decision 7). |
| `live_evaluation_metrics` | `id (pk)`, `strategy_id (fk)`, `computed_at`, `window_start`, `window_end`, `pnl`, `sharpe`, `sortino`, `max_drawdown`, `win_rate`, `metrics (jsonb)` | Live/production evaluation results (`plan.md` decision 5, line 125) — the system-of-record monitoring reads from. `metrics` jsonb holds the open-ended list (markouts, cost-stress results) rather than one column per metric. |
| `broker_symbol_map` | PK `(instrument_id (fk), broker_name)`, `broker_symbol (text)` | **Resolves** the previously open "broker-specific symbol mapping" question (`plan.md` lines 35, 139). Each concrete `Broker` implementation (brokers/ pattern, §1) translates between the venue-agnostic `Instrument.id` and its own symbol via a lookup against this table — `Instrument` itself stays broker-agnostic (`plan.md` line 117), and adding a broker never means adding a column anywhere. |

Risk events double as the manual halt/resume mechanism (Phase 4 task 4.6, §3.8) — no separate "control" table: a manual halt is just another `risk_events` row (`scope='global'`, `reason='manual'`), so it exercises the exact same halt-new-orders-only code path (`plan.md` decision 7) as an automatic breach, by construction rather than by a second implementation.

The structured decision log (`plan.md` lines 60-67) stays as structlog JSON lines on disk — deliberately **not** a Postgres table, per `plan.md`'s explicit "first and only observability mechanism" framing (line 66).

> **Assumption:** the instrument registry is a Postgres table (`instruments`, above), not a DuckLake table. `plan.md` lists "instrument registry" under `data/` (line 149) without saying which store backs it. Reasoning: it's small, relational reference data queried by `data/`, `portfolio/`, `risk/`, and `execution/` alike — Postgres is already the shared relational store for exactly this kind of cross-module lookup, whereas DuckLake is positioned in `plan.md` specifically for high-volume tick storage (line 17).

### 2.3 DuckLake/Parquet schema (concretizes `plan.md` decision 1)

Single `ticks` table, partitioned by instrument + month (sub-partition by week deferred until volume demands it, per `plan.md` line 117):

| Column | Type |
|---|---|
| `instrument_id` | text |
| `ts` | timestamp (UTC) |
| `bid` | decimal |
| `ask` | decimal |
| `bid_size` | decimal, nullable |
| `ask_size` | decimal, nullable |

Mirrors the `Tick` dataclass exactly — `data/storage.py` is a thin mapping layer, not a transformation layer, so backtest/live reads never diverge from what was ingested.

---

## 3. API contracts and shared interfaces

### 3.1 `Strategy` (concretizes `plan.md` decision 3, lines 60-67, 93-94)

```python
# quant/strategy/src/quant_strategy/base.py
class Strategy(ABC):
    id: ClassVar[str]
    version: ClassVar[str]
    required_lookback: ClassVar[timedelta]   # declared; data feed must satisfy it (plan.md line 121)

    @abstractmethod
    def on_tick(self, tick: Tick, history: Sequence[Tick]) -> TargetPosition | None:
        """Called on every tick. Returns the requested trade, or None to do nothing.
        Must be pure w.r.t. `history` — no reaching outside it for future data."""
        ...

    def on_execution_result(self, result: ExecutionResult) -> None:
        """Feedback hook (plan.md line 93-94): told what actually happened to its last
        requested trade before the next on_tick call. Default no-op; override to keep
        internal state (e.g. believed position) in sync with reality."""
        return None

    def log_decision(self, tick: Tick, target_position: TargetPosition | None, reason: str) -> None:
        """Concrete, not overridden: emits the structured decision-log line
        (plan.md lines 60-67) via structlog on every call, order or not."""
        ...
```

One class, used unmodified by the event backtester, paper trading, and live (`plan.md` decision 3/4). `on_tick`'s `history: Sequence[Tick]` argument — rather than letting the strategy query a replay/live feed itself — is what makes the hypothesis lookahead property test (§4 below) tractable: the test only has to prove the output is a pure function of `history` up to time T.

### 3.2 `Broker` (concretizes `plan.md` decision 8)

```python
# quant/execution/src/quant_execution/broker.py
class Broker(ABC):
    @abstractmethod
    def place_order(self, order: Order) -> None: ...

    @abstractmethod
    def cancel_order(self, order_id: str) -> None: ...

    @abstractmethod
    def get_positions(self) -> list[Position]: ...

    @abstractmethod
    def get_account_state(self) -> AccountState: ...

    @abstractmethod
    def on_fill(self, callback: Callable[[Fill], None]) -> None:
        """Registers a callback invoked whenever a fill is received."""
        ...

@dataclass(frozen=True)
class AccountState:
    cash: Decimal
    equity: Decimal
    margin_used: Decimal
```

`PaperBroker(Broker)` additionally takes injectable noise/delay parameters and an independent price model (`plan.md` decision 8) — its constructor, not the `Broker` interface, is where that lives, so `IBKRBroker` (Phase 4) implements the same four methods without them.

### 3.3 `Portfolio` and `Risk` (concretizes `plan.md` lines 78-82)

```python
# quant/portfolio/src/quant_portfolio/ledger.py
class Portfolio:
    def check_feasibility(self, strategy_id: str, target_position: TargetPosition) -> TargetPosition:
        """Clamps the requested size down to what the strategy's own virtual pot can
        afford. Never scales up (plan.md line 79)."""
        ...

    def record_fill(self, fill: Fill) -> None: ...
    def get_ledger(self, strategy_id: str) -> StrategyLedger: ...

# quant/risk/src/quant_risk/engine.py
class Risk:
    def check(self, strategy_id: str, target_position: TargetPosition) -> TargetPosition:
        """Scales down further against account-level exposure. Never scales up
        (plan.md line 80) — only ever makes things more conservative."""
        ...

    def is_halted(self) -> bool: ...
```

The engine (`execution/loop.py`) calls them in sequence — Portfolio then Risk, per `plan.md` line 82 — with the Portfolio-vs-Risk *precedence* itself left as a config setting (`plan.md` decision 7) for cases beyond this default ordering.

### 3.4 Evaluation metrics (concretizes `plan.md` decision 5)

Pure functions in `evaluation/metrics.py`, each taking a trade/return history and returning a value or small dataclass — no shared state, no class:

```python
def sharpe(returns: Sequence[Decimal]) -> float: ...
def sortino(returns: Sequence[Decimal]) -> float: ...
def max_drawdown(equity_curve: Sequence[Decimal]) -> Decimal: ...
def win_rate(trades: Sequence[Fill]) -> float: ...
def markouts(trades: Sequence[Fill], horizons: Sequence[timedelta]) -> dict[timedelta, Decimal]: ...
def cost_stress(trades: Sequence[Fill], multipliers: Sequence[float]) -> dict[float, Metrics]: ...
def monte_carlo_bootstrap(returns: Sequence[Decimal], n_runs: int) -> MonteCarloResult: ...
def monte_carlo_block(returns: Sequence[Decimal], block_size: int, n_runs: int) -> MonteCarloResult: ...
```

Same functions back both the backtest pipeline (results -> MLflow) and the live pipeline (results -> `live_evaluation_metrics`, §2.2) — per `plan.md` decision 5, it's one shared library either way.

### 3.5 Alerting (concretizes `plan.md` decision 9, lines 133, 232)

```python
# quant/monitoring/src/quant_monitoring/alerting/__init__.py
@dataclass(frozen=True)
class AlertEvent:
    severity: Literal["info", "warning", "critical"]
    source: str                 # e.g. "risk", "reconciliation"
    message: str
    occurred_at: datetime

class AlertSink(ABC):
    @abstractmethod
    def send(self, event: AlertEvent) -> None: ...
```
`ConsoleSink` (Phase 4, visual-only per `plan.md` decision 9) and `SlackSink`/`DiscordSink` (Phase 5, webhook-based) all implement this one method; callers (risk engine, reconciliation) publish `AlertEvent`s without knowing which sinks are registered — same registry pattern as `brokers/` (§1).

### 3.6 `IBKRBroker` and reconciliation (concretizes `plan.md` decision 8, lines 25-27, 131)

```python
# quant/execution/src/quant_execution/brokers/ibkr.py
class IBKRBroker(Broker):
    """Implements Broker via ib_async. Connection lifecycle (connect/
    disconnect/reconnect) is internal — not part of the Broker surface, so
    it never leaks into Portfolio/Risk/loop.py. Symbol translation goes
    through broker_symbol_map (§2.2); IBKRBroker never hardcodes a mapping."""
    def __init__(self, config: IBKRConfig) -> None: ...
    # place_order / cancel_order / get_positions / get_account_state / on_fill:
    # exactly the four Broker methods (§3.2), no additional public surface.
```

```python
# quant/execution/src/quant_execution/reconciliation.py
@dataclass(frozen=True)
class Discrepancy:
    instrument_id: str
    postgres_qty: Decimal
    broker_qty: Decimal

def reconcile(positions: list[Position], broker_positions: list[Position]) -> list[Discrepancy]: ...
def higher_risk_figure(discrepancy: Discrepancy, side: Side) -> Decimal:
    """Returns whichever of postgres_qty/broker_qty implies the larger exposure
    on the given side — the figure risk/sizing code must use while unresolved
    (plan.md decision 8, line 280)."""
    ...
def resolve(discrepancy_id: str) -> None: ...  # marks reconciliation_log.resolved = true
```

### 3.7 FastAPI read-only endpoints (concretizes `plan.md` decision 9, line 133)

| Route | Reads | Notes |
|---|---|---|
| `GET /strategies` | `strategies` | id, stage, enabled, version |
| `GET /strategies/{id}/positions` | `positions` | per-strategy virtual positions |
| `GET /strategies/{id}/metrics` | `live_evaluation_metrics` | |
| `GET /positions` | `positions` + `broker_positions` | side-by-side, for the reconciliation view |
| `GET /risk/events` | `risk_events` | includes manual halts (§2.2) |
| `GET /orders` | `orders` (+ `fills`) | filterable by `strategy_id`, `status` |

All read-only, straight against Postgres/DuckLake — **no write routes**. This is deliberate: `plan.md` line 133 states monitoring never calls into the trading engine, so emergency controls (next) are a separate surface, not a dashboard button.

### 3.8 Emergency controls (concretizes `plan.md` task 4.6)

A CLI command, not a dashboard endpoint, so the "monitoring never calls into the engine" boundary (§3.7) stays intact:
```
quant control halt --reason "..."      # inserts a risk_events row (scope=global, reason=manual)
quant control resume                   # sets cleared_at on that row
```
`Risk.is_halted()` (§3.3) checks for any open (`cleared_at IS NULL`) `risk_events` row — manual and automatic halts are literally the same mechanism, so manual halt is verified-by-construction to only block new orders, never force-flatten (`plan.md` decision 7).

### 3.9 `IBKRBroker`-specific surface not covered above

Anything genuinely IBKR-specific beyond the four `Broker` methods (contract lookup quirks, TWS/Gateway connection settings, `ib_async` event-loop integration) stays internal to `brokers/ibkr.py` and isn't part of this spec's interface contracts — it's an implementation detail of one file in the registry pattern from §1, by design.

### 3.10 Reporting/artifacts (concretizes the custom-reporting addition, §1)

```python
# quant/reporting/src/quant_reporting/artifacts.py
def equity_curve_chart(equity_curve: Sequence[Decimal]) -> PlotlyFigure: ...
def tear_sheet_html(metrics: Metrics, trades: Sequence[Fill]) -> str: ...
def cost_stress_table(cost_stress_result: dict[float, Metrics]) -> str: ...  # HTML table
```

```python
# quant/reporting/src/quant_reporting/mlflow_sink.py
def log_backtest_report(run_id: str, metrics: Metrics, trades: Sequence[Fill]) -> None:
    """Renders the standard artifact set via artifacts.py and logs each one to the
    given MLflow run (mlflow.log_figure / mlflow.log_text). Called once per run from
    research/sweep.py (every sweep iteration) and from the event backtester's
    single-run entry point."""
    ...
```

For live strategies (Phase 4), the FastAPI backend (§3.7) calls the same `artifacts.py` functions directly against `live_evaluation_metrics` + `fills` and returns the rendered output on demand — reports are never persisted as a separate blob, so there is exactly one rendering implementation for both backtest and live, not two.

---

## 4. Testing infrastructure and configuration

- **Layout**: each module's `tests/` mirrors its `src/` layout (e.g. `strategy/tests/test_base.py` next to `strategy/src/quant_strategy/base.py`). Root `pyproject.toml` sets `[tool.pytest.ini_options] testpaths = ["quant"]` so `uv run pytest` from the repo root picks up every module in one pass.
- **Shared fixtures**: `common/src/quant_common/testing.py` holds factory helpers (`make_tick(**overrides)`, `make_instrument(**overrides)`, etc.) imported by every other module's tests, so test data construction doesn't drift module to module.
- **Hypothesis lookahead check** (concretizes the Tooling table's hypothesis row and `plan.md` line 16/262): lives in `backtest/event/tests/test_no_lookahead.py`. Generates random tick sequences via a hypothesis `@composite` strategy, runs a `Strategy` over a prefix ending at time T, then re-runs it after mutating only ticks after T, and asserts the output at T is unchanged. Run against every concrete `Strategy` subclass registered in `strategy/`, not just the MA/vol one, so it stays a general safety net as strategies are added.
- **Postgres in tests**: a `pg_conn` pytest fixture opens a connection to a `quant_test` database (a docker-compose service, separate from the dev DB) and wraps each test in a transaction that's rolled back on teardown — tests never leave rows behind or depend on run order.
- **MLflow in tests**: fixtures set `mlflow.set_tracking_uri(f"file://{tmp_path}")` — tests never write to the real local MLflow server.
- **DuckLake/DuckDB in tests**: an in-memory DuckDB connection or a `tmp_path`-backed Parquet directory, matching `data/storage.py`'s real interface so the same code path is exercised.
- **CI** (`.github/workflows/ci.yml`): single job — `uv sync --all-packages` → `ruff check .` → `mypy` → `pytest`, with a `postgres` service container (GitHub Actions `services:` block) for the DB-touching tests. Runs on every push, per `plan.md` line 32/174.
- **mypy**: configured at the workspace root; `common/` (the foundation types everything else imports) is checked strictly from the start, other modules can start looser and tighten later.
- **Per-broker test suite** (concretizes `plan.md` task 4.3): `execution/tests/brokers/<name>/` runs restart/disconnect/duplicate-message scenarios against a fake transport (a stand-in for `ib_async`'s socket layer, not the real IB Gateway), so this suite runs in CI without a live IBKR connection. Every broker added under `brokers/` (§1) gets its own such directory — the suite is part of what "adding a broker" means, not a one-off for IBKR.
- **Reconciliation tests**: table-driven tests over `reconciliation.py`'s `higher_risk_figure` (§3.6) — fixed cases pairing a Postgres/broker mismatch with the expected conservative figure, covering both long and short sides.
- **FastAPI**: `TestClient` against the same `pg_conn` transactional fixture used elsewhere, so route tests don't need a second DB story.
- **React/TS dashboard**: out of scope for this pass — left as a Phase 4 implementation detail (`plan.md` line 227), picked up (Vitest/Playwright or similar) when that package is actually built.

---

## 5. Breakdown into independent work packages

`plan.md`'s Build Order (lines 168-230) already lists numbered tasks with a "Depends on" column. This section regroups those Phase 1-3 tasks into coarser **work packages**, chosen so each package's dependency is "needs an interface from §3 frozen," not "needs another package's implementation finished" — meaning two people can build against a stub/fake of the other's interface instead of blocking on each other.

| Package | Scope (maps to plan.md tasks) | Needs |
|---|---|---|
| **WP0 — Foundations** | 1.1-1.6: repo skeleton, `common/` dataclasses (§2.1), Postgres schema (§2.2) + migrations, DuckLake setup (§2.3), MLflow setup, CI/test scaffold (§4) | — (must land first; its *interfaces* — the dataclasses, table names, `Strategy`/`Broker` ABC signatures — need to be frozen even before every item inside WP0 is fully implemented, since every other package codes against them) |
| **WP1 — Data pipeline** | 1.7, 2.1-2.3: vendor decision, tick ingestion, instrument registry, replay interface | WP0 types + DuckLake schema |
| **WP2 — Research/Features** | 2.4: rolling MA, rolling volatility | WP0 types only — can run fully parallel to WP1 against synthetic ticks |
| **WP3 — Strategy** | 2.5-2.6: `Strategy` ABC implementation + first MA/vol rule | WP2 features + the `Strategy` contract (§3.1, part of WP0) |
| **WP4 — Event backtester** | 2.7: tick-by-tick, real `Strategy`, simple fill model | WP1's replay interface + WP3's `Strategy` contract — buildable against fakes of both before either is finished |
| **WP5 — Vector backtester** | 2.8: fast re-implementation of the MA rule for screening | WP1 replay + WP3's MA-rule logic only |
| **WP6 — Evaluation metrics** | 2.9-2.11: metrics library, cost stress, Monte Carlo (§3.4) | WP0 types only — fully independent, can start immediately alongside WP0 |
| **WP7 — Sweep harness** | 2.12-2.13: grid sweep + MLflow logging, walk-forward mode | WP4, WP5, WP6, WP21, WP0's MLflow setup |
| **WP8 — Execution/Broker** | 3.1-3.3: `Broker` ABC (§3.2), `PaperBroker`, idempotent order engine + netting | WP0 types/schema only |
| **WP9 — Portfolio** | 3.4-3.5: virtual ledger, reinvestment rule (§3.3) | WP0 schema/types only |
| **WP10 — Risk** | 3.6-3.7: pre-trade check, halt-new-orders-only, precedence config (§3.3) | WP9's interface (a stub satisfies this) |
| **WP11 — Orchestration loop** | 3.8: wire `Strategy -> Portfolio -> Risk -> Broker` into one runnable loop (`execution/loop.py`) | WP3, WP8, WP9, WP10 all interface-complete — the integration/join point; pair-programmed, done last among Phase 1-3 work since it's where the interfaces actually get tested against each other |
| **WP12 — Live eval + CLI monitoring** | 3.9-3.10: periodic metrics against live/paper state, terminal view | WP6 + WP11's running loop |
| **WP13 — Symbol mapping + `IBKRBroker`** | 4.1: `broker_symbol_map` table (§2.2) + real `IBKRBroker` (§3.6) | WP8's `Broker` ABC |
| **WP14 — Reconciliation** | 4.2: Postgres-vs-broker discrepancy detection, higher-risk-figure resolution (§3.6) | WP13, WP8's order engine |
| **WP15 — Broker fault-tolerance test suite** | 4.3: restart/disconnect/duplicate-message tests against `IBKRBroker` (or a fake of it) | WP13, WP14 |
| **WP16 — FastAPI backend** | 4.4: read-only endpoints (§3.7) over Postgres + DuckLake | WP12 (live eval pipeline must exist to have something to read), WP21 (reuses its render functions for on-demand reports) |
| **WP17 — React/TS dashboard** | 4.5: positions, P&L, strategy/deployment status, alerts | WP16 |
| **WP18 — Emergency controls** | 4.6: `quant control halt`/`resume` CLI (§3.8) | WP10's halt mechanism, WP13 |
| **WP19 — Live deployment** | 4.7: small live deployment, explicit approval, conservative limits | WP13-WP18, all |
| **WP20 — Scale-out: more brokers/strategies, alert sinks** | Phase 5: additional `brokers/<name>.py` / `alerting/<name>.py` files (§1), Slack/Discord sinks, more instruments | WP17, WP19 — structurally just new files in the existing registries, per the extension pattern in §1 |
| **WP21 — Reporting/artifacts** | New (§1, §3.10): `reporting/` module — equity-curve chart, tear-sheet HTML, cost-stress table, MLflow artifact logging | WP0 types + WP6's metrics output shapes (`Metrics`, `MonteCarloResult`) — independent of WP1-WP5, can start as soon as WP6's output types are frozen |

---

## 6. Dependencies between work packages

| Package | Depends on | Ready(R)/Complete(C)/Dependencies(D)
|---|---|
| WP0 | — | R |
| WP1 | WP0 | D |
| WP2 | WP0 | D |
| WP3 | WP2 | D |
| WP4 | WP1, WP3 | D |
| WP5 | WP1, WP3 | D |
| WP6 | WP0 | D |
| WP7 | WP4, WP5, WP6, WP21 | D |
| WP8 | WP0 | D |
| WP9 | WP0 | D |
| WP10 | WP9 | D |
| WP11 | WP3, WP8, WP9, WP10 | D |
| WP12 | WP6, WP11 | D |
| WP13 | WP8 | D |
| WP14 | WP13, WP8 | D |
| WP15 | WP13, WP14 | D |
| WP16 | WP12, WP21 | D |
| WP17 | WP16 | D |
| WP18 | WP10, WP13 | D |
| WP19 | WP13, WP14, WP15, WP16, WP17, WP18 | D |
| WP20 | WP17, WP19 | D |
| WP21 | WP0, WP6 | D |

```
            ┌─> WP1 ─┬─> WP4 ─┐
            │        │        ├─> WP7
WP0 ─┬──────┼─> WP2 ─> WP3 ─┬─┘
     │      └────────────────> WP5 ─┘
     ├─> WP6 ─────────────┬─────────────────────> WP7 (above)
     ├─> WP21 (needs WP0, WP6's output types) ─────┴────────────────────┐
     ├─> WP8 ─┬─────────────────────┐                                  │
     │        └─> WP13 ─┬─> WP14 ─┬─> WP15 ─┐                          │
     │                  └─> WP18 ─┘         │                          │
     └─> WP9 ─> WP10 ──────────┘            │                          │
                                WP3 ─────────┼─> WP11 ─> WP12 ─> WP16 ─┴─> WP17 ─┐
                                              │                                  │
                               WP13,WP14,WP15,WP16,WP17,WP18 ──────────────> WP19 ─> WP20
```

Reading this: after **WP0** lands (its interfaces frozen, not necessarily every line of it written), **WP1, WP2, WP6, WP8, WP9** can all start in parallel — four independent tracks. **WP21** (reporting) joins that same first wave, since it only needs WP6's output types, not WP6's full implementation. **WP3** follows WP2; **WP4/WP5** follow WP1+WP3; **WP10** follows WP9. **WP7** is the first join point (needs both backtesters, metrics, and reporting). **WP11** is the second and larger join point — it needs all of strategy, execution, portfolio, and risk interface-complete, which is why `plan.md` already flags it as "pairing recommended" (line 213). **WP12** is last among Phase 1-3, needing both the metrics library and a running loop to evaluate.

Into Phase 4: **WP13** (symbol mapping + `IBKRBroker`) only needs the `Broker` ABC from WP8, so it can start as soon as that interface is frozen — it doesn't wait for `PaperBroker` or the full paper-trading loop to be finished. **WP14/WP15** (reconciliation, fault-tolerance tests) follow WP13. **WP16/WP17** (FastAPI, dashboard) follow the Phase 1-3 live-eval pipeline (WP12) and reuse WP21's render functions for on-demand reports, independently of the broker track. **WP18** (emergency controls) only needs WP10's halt mechanism plus WP13. **WP19** (live deployment) is the final join of the entire broker + monitoring + control tracks — "both, together," per `plan.md` line 229. **WP20** (Phase 5 scale-out) is structurally light by design: each addition is a new file in an existing registry (§1), not new wiring.
