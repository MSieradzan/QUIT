# Quant Trading System — Design Plan (v2)

Status: design finalized, pre-code. This supersedes the open-questions version — all questions have been resolved (answers folded into the decisions below; original Q&A kept at the bottom for reference). A tooling/library pass has now also been done (see dedicated section below) so Phase 1 can start with concrete dependencies, not just module names.

---

## Tooling & Libraries

Python 3.12+, managed as a **uv workspace** monorepo: one root `pyproject.toml` defining the workspace, each module under `quant/` (`common/`, `data/`, `research/`, `strategy/`, `backtest/`, `evaluation/`, `portfolio/`, `risk/`, `execution/`, `monitoring/`) as its own workspace member with its own `pyproject.toml`, so modules declare their own dependencies but share one lockfile and one `uv sync`.

| Area | Choice | Why / notes |
|---|---|---|
| Dependency/env management | **uv** | Fast, single lockfile, native workspace support for a multi-module monorepo. |
| Linting/formatting | **ruff** | One tool for both, fast, replaces flake8+black+isort. |
| Type checking | **mypy** (or pyright) | Dataclass-heavy codebase benefits from static checks at module boundaries. |
| Testing | **pytest** + **hypothesis** | pytest as the runner; hypothesis specifically for the automated lookahead check (Q16) — property-based: generate random tick sequences, assert a strategy's output at time T never changes when future ticks are altered. |
| Data storage | **DuckDB + DuckLake** | Committed to DuckLake for catalog + snapshot/versioning, accepting it's a newer, less battle-tested tool, in exchange for built-in reproducible experiment snapshots as per doc.tex's original intent. |
| Data format | **Parquet** | Underlying file format for DuckLake tables. |
| In-memory data handling | **polars** (pandas as fallback where a library expects it, e.g. vectorbt) | Faster than pandas for the volumes expected from tick data; use pandas only where a dependency (vectorbt) requires it. |
| Experiment tracking | **MLflow** (local server) | As planned in doc.tex — params, metrics, artifacts, model registry later if needed. |
| Hyperparameter sweeps | **Manual grid search to start** (plain Python loop + MLflow logging), **Optuna** added later once sweep sizes/complexity justify smarter-than-brute-force search | Matches your answer: start simple and legible, graduate to Optuna (which has native MLflow integration) once needed. |
| Vector backtester base | **vectorbt** | Numba-accelerated vectorized backtesting library; used only in `backtest/vector/` for fast parameter screening — its conventions don't leak into the Strategy interface or the event backtester. |
| Event backtester | **Custom**, built directly on the one `Strategy` interface | No existing library fits "runs the exact same class as live" well enough to justify the dependency; this is the one piece we want full control over since it's the trusted path. |
| Evaluation metrics | **Custom pure-function library**, using **numpy/scipy** for stats and resampling (bootstrap + block Monte Carlo) | Existing metrics libraries (e.g. empyrical, quantstats) are thin wrappers we'd fight more than benefit from, given the specific metrics list (markouts, multi-factor cost stress) doc.tex asks for. |
| Transactional DB | **PostgreSQL** | As planned; **SQLAlchemy Core** (not full ORM) + **alembic** for migrations — Core keeps query control explicit, which matters for a system that must reconcile against a live broker. |
| Postgres driver | **psycopg3** (sync) to start; revisit **asyncpg** if/when the live engine goes fully async | Keep Phase 1-3 simple; async only once the live loop actually needs it. |
| Broker integration | **ib_async** | Actively maintained fork of ib_insync; same async API, safer long-term than the now-unmaintained original. |
| Live engine concurrency | **asyncio** | ib_async itself is asyncio-based, so the live engine naturally follows; avoids mixing threading and async. |
| Monitoring backend | **FastAPI** + **uvicorn** | As planned; read-only endpoints over Postgres/DuckLake. |
| Monitoring frontend | **React + TypeScript + Vite**, styled with **Tailwind** | As planned; Vite for fast local dev, Tailwind to avoid hand-rolling CSS for a small internal dashboard. |
| Containerized local services | **Docker Compose** | One `docker-compose.yml` for local Postgres + MLflow; DuckLake/DuckDB stays file-based, no container needed. |
| CI | **GitHub Actions** | Standard choice, assumes code ends up on GitHub; revisit only if you're not using GitHub. |
| Logging | **structlog** | Structured logs matter once reconciliation/risk events need to be traced after the fact. |

**Still open / revisit later:** broker-specific symbol mapping storage (flagged earlier, unrelated to tooling), and whether `asyncpg` replaces `psycopg3` once the live engine is async throughout.

---

## Cross-Cutting Concerns

These aren't a module — they're conventions/mechanisms every module has to respect. Called out separately so they don't get forgotten once implementation starts.

### Deployment-stage gating (`live_algos.env`)
doc.tex is explicit that moving between Research → Backtest → Evaluate → Paper → Live "should be deliberate, not just a switch someone accidentally leaves on." Mechanism:
- A dedicated **`live_algos.env`** file (separate from the general `.env`), listing exactly which strategies are authorized to run live, plus an integrity hash per strategy:
  ```
  STRATEGY_MA_VOL_V1_ENABLED=true
  STRATEGY_MA_VOL_V1_HASH=sha256:7f3a9c...
  STRATEGY_MA_VOL_V1_GIT_SHA=a1b2c3d
  ```
- A small CLI step (`quant approve-live <strategy>`) generates this entry: refuses to run unless the git working tree is clean, computes the strategy file's hash, records the hash + current commit SHA.
- On live startup, the engine re-hashes the strategy file in use and compares it against the recorded hash. **Mismatch = refuse to start that strategy live.** This forces a deliberate re-approval any time the strategy code changes after being approved, and ties the running code back to an exact, traceable commit (also closes the reproducibility gap — the hash + git SHA in `live_algos.env` cross-references the "code version" MLflow already logs for backtests).
- Paper trading can optionally use the same mechanism at a lower bar (e.g. hash check warns but doesn't block), since the risk of a mismatch there is lower.

### Secrets & config
- **`.env`** for all secrets/config (DB URL, broker credentials, MLflow tracking URI) — gitignored.
- **`.env.example`** committed, listing every required key with a placeholder value, so setup is copy-paste-and-fill rather than guesswork.
- **`live_algos.env`** is conceptually separate from `.env`: `.env` is "how do I connect to things," `live_algos.env` is "what am I allowed to actually run live." Keeping them separate means rotating a DB password never risks also silently re-enabling a strategy, and vice versa.

### Decision logging (required part of the `Strategy` interface)
Every call into a strategy — whether or not it produces an order — must emit one structured log line. Proposed as a base-class responsibility (`Strategy.log_decision(...)`), not left to each strategy to remember:
```
[timestamp] [algo=MA_VOL_V1] [algo_version=1.2.0] [reason="5m MA crossed above 10m, vol below threshold"] [order=BUY 10000 EURUSD]
```
- Fields: `timestamp` (UTC), `algo` (strategy id), `algo_version`, `reason` (human-readable justification — also where a model-based strategy would put its signal/score), `order` (the resulting order, or `None` if it chose to do nothing — "did nothing, and here's why" is just as important to capture as "did something").
- Implemented via **structlog**, emitted as JSON lines so they're queryable later without inventing a separate observability stack yet. This is deliberately the *first* and, for now, *only* observability mechanism — extend it later (e.g. shipping these logs somewhere queryable at scale) only once volume actually demands it, rather than building log aggregation infra speculatively.
- This log is also your primary live-debugging tool before any dashboard exists: "why did it place that order at 14:32?" should always be answerable by grepping this log, never by reading the strategy's source and guessing.

### Time standardization
- All timestamps in `common/` types are UTC, timezone-aware `datetime` objects — no naive datetimes anywhere in the codebase.
- Conversion to a local timezone happens only at the display layer (CLI output, dashboard), never in storage, computation, or logging.
- Instrument trading-session/calendar awareness (FX sessions vs crypto's 24/7 trading) is a `data/`-layer concern layered on top of this UTC convention, not a separate time system.

### Orchestration loop lives in `execution/`
No separate `engine/` module — `execution/` already owns the `Broker` interface and order engine, so it also owns the run loop: pull a tick → call `Strategy.on_tick` → pass the result to `Portfolio` (sizing/capping) → `Risk` (pre-trade check) → `Broker`. This was previously only implied by task 3.8 ("wire it together"); now it's explicit that this orchestration responsibility belongs to `execution/`, not a module of its own.

### Order sizing & trade approval pipeline
The **Strategy decides the size** it wants, based on market data only (it has no knowledge of its own pot's current equity) — part of `TargetPosition`, using whatever internal sizing logic it wants (fixed, volatility-scaled, whatever). This produces a **requested trade**, not an order yet. The `execution/` engine then runs that requested trade through two sequential gates before it becomes a real order:
1. **Portfolio** checks feasibility against the strategy's own virtual pot (can it actually afford this size, given its ledger and local limits?) — clamps down if not, never scales up.
2. **Risk** checks it against account-level exposure (does this push total exposure across all strategies too high?) — scales down further if needed, consistent with the halt-new-orders-only philosophy (Risk only ever makes things more conservative, never more aggressive).

Only after passing both does the engine hand the (possibly reduced) order to the order engine for netting/dispatch to the broker. So the full path is: `Strategy → (requested trade) → engine → Portfolio (pot feasibility) → Risk (account exposure) → order engine (netting) → Broker`.

### Order netting across strategies
When multiple strategies target the same instrument at the same time (e.g. strategy A wants +1 lot EURUSD, strategy B wants -0.6 lot EURUSD), the order engine **nets them into a single order to the broker** (here: +0.4 lot) to reduce transaction costs, rather than sending two offsetting orders. Each strategy's **virtual ledger in Portfolio still tracks its own position independently** — netting is purely an execution-layer optimization against the one real broker account; it must never leak into or distort each strategy's own P&L/position accounting.

**Order ID matching for netted orders:** every order row carries two IDs — its own internal `order_id` (one per strategy's requested trade, used as the idempotency key) and a `broker_order_id` (set once the broker acknowledges it). This is a **many-to-one relationship**: several internal `order_id`s (one per contributing strategy) can point at the same `broker_order_id` when their requests were netted into one broker-facing order. When that broker order fills, the fill is allocated back to each contributing internal `order_id` **proportionally, on a weighted basis matching each strategy's share of the original requested sizes** — e.g. a 1 : 0.5 split of requested sizes gets the same 1 : 0.5 split of however much of the net order actually filled (a 30%-filled net order splits into 0.3 and 0.15, not two independent 30% fills recomputed from scratch).

**Still open (deferred, needs deciding at Phase 3 design time, not now):**
- Whether the strategy feedback loop (above) is synchronous (blocks the strategy's next `on_tick` on the previous order's outcome) or asynchronous (outcome delivered whenever ready, strategy checks it at the start of its next call).
- Whether a retried netted order (e.g. after a disconnect) re-nets against whatever is currently pending, or retries the exact original netted quantity — these can differ if another strategy's request arrived in between.

### Feedback loop: Strategy must learn the real outcome
A strategy cannot be fire-and-forget — if Portfolio or Risk shrinks or rejects its requested trade (or it ends up partially filled, or netted against another strategy), the **strategy must be told what actually happened**, not just the market data for the next tick. Reasoning: a moving-average strategy that thinks it's long because it "decided" to buy, but whose buy was shrunk to zero by Risk, would then try to sell a position it never actually holds. Mechanism: the engine feeds the actual resulting order/fill (or the rejection, with reason) back to the strategy before its next `on_tick` call, so the strategy's internal state always reflects reality, not just its own intent. This is the same event that gets written to the decision log (`reason` field covers "why Portfolio/Risk shrank or rejected this"), so the audit trail and the strategy's own feedback are one mechanism, not two.

### Vector backtester scope — not universal
Given writing both a real `Strategy` and a separate vectorbt-based version of the same rule is real ongoing duplicated work, the vector backtester is **only built for strategies simple enough to vectorize easily** (e.g. plain moving-average crossovers). Anything stateful or ML-based skips the vector backtester entirely and goes straight to the event backtester for screening too — slower, but avoids writing a second implementation that may not even be feasible to vectorize. This means `backtest/vector/` is opportunistic, not a required step for every strategy.

### Stage-promotion criteria — judgement call, not a hardcoded checklist
Moving a strategy from backtest → paper → live is a human decision based on looking at the evaluation metrics (Sharpe/Sortino, drawdown, cost-stress survival, walk-forward results, Monte Carlo agreement), not a hardcoded minimum-bar checklist. The `live_algos.env` hash-gating mechanism still enforces that the *mechanical* switch to live is deliberate; it just doesn't encode *when* a strategy has earned that switch. Revisit once a few strategies' worth of real results exist, if judgement calls prove inconsistent.

### Order types — market only for v1
No limit/stop orders yet. Strategies only ever express "get me in/out now." Keeps the order engine and both backtesters' fill simulation simple (fill at next-tick price, fixed spread) — add limit/stop once the basic pipeline is proven end-to-end and a strategy actually needs them.

### Market calendars — deferred, single-instrument-class assumption
No instrument-calendar handling yet. For now, no single strategy trades both FX and crypto at once, so FX weekend gaps vs crypto's continuous trading aren't reconciled against each other — each instrument class's data simply has whatever timestamps it has. Revisit if/when a strategy needs to reason across mixed calendars.

### Carry costs (swap/funding) — ignored for now
Intraday-only assumption: positions are assumed closed before any overnight swap (FX) or funding-rate (crypto perpetuals) charge would apply. The evaluation cost model does not account for these yet. Revisit the moment a strategy actually holds positions overnight.

---

## Decisions Locked In

0. **Shared types (`common/`)**: plain `dataclasses` for now (revisit `pydantic` once live broker I/O needs stricter validation). `Instrument` stays minimal/venue-agnostic — no broker/vendor field, no versioning for now. `TargetPosition` carries both the instrument-native order size (e.g. 1 BTC, or 10,000 EURUSD units) and a normalized equity value in a **fixed base currency, GBP**.

1. **Data**: tick-by-tick is the primary granularity (intraday/medium-frequency, not HFT/UHFT). Bars derived on demand, not stored separately. Storage partitioned by instrument + month, sub-partition by week later if volume demands it. Instrument registry excludes broker identity — symbol mapping per broker is a separate, still-open concern. Tick data vendor/source not yet chosen (candidate: IBKR's own feed, since IBKR is also the first execution target — unconfirmed).

2. **Research**: features are computed in-process, ephemeral, never persisted — same feature *code* shared between backtest and live so logic never diverges, even though values differ. First model: a simple rule using 5-minute moving averages + volatility. The real goal is an **automated hyperparameter sweep harness**: sweep parameter ranges (not one combination), auto-log every run to MLflow, look for a stable "plateau" of good parameters rather than one lucky point. Includes a **walk-forward mode**: tune on a rolling window, test out-of-sample on the next window, slide forward — catches a strategy that only worked because it was fit to one lucky stretch of history.

3. **Strategy**: exactly **one** `Strategy` interface, tick-by-tick, used unmodified in live trading, paper trading, and the event-driven backtester. Each strategy declares a required lookback window (e.g. 5/10 min) that the data feed must satisfy. Parameters are swept, not hand-picked.

4. **Backtesting — architectural pivot**: the **event-driven backtester runs the real `Strategy` class unmodified** — this is the trusted/"real" backtester and the only one that can run live/paper too. The **vector backtester is a separate, faster re-implementation**, used only to screen parameter ranges quickly (e.g. sweep 50 MA lengths fast); any promising result must be confirmed by running the real strategy through the event backtester before being trusted. This makes lookahead structurally impossible in the path that actually matters. Cost modelling must support multi-factor stress testing (re-run at 1x/2x/3x assumed transaction cost to check profitability survives worse costs).

5. **Evaluation**: shared metrics library (P&L, drawdown, win rate, markouts, Sharpe/Sortino, cost stress, Monte Carlo) used by both backtest and live pipelines. Monte Carlo runs **both** bootstrap and block resampling — agreement across both is the bar for trusting a result. Backtest/research runs log to MLflow; live/production evaluation results go to a separate Postgres table (the system-of-record monitoring reads from).

6. **Portfolio**: per-strategy **virtual ledgers** (not derived from the broker account), managed by an order/trade engine. Initial allocation is a fixed cash amount per strategy, with a configurable proportional-reinvestment rule (e.g. a 0.5 or 0.75 factor applied to realized profit growth, not flat compounding or equal split).

7. **Risk**: checked **synchronously at order-placement time** (acceptable overhead at these trade speeds). On a global-risk breach, the system halts **new order placement only** — existing open positions continue to be managed normally (stops/take-profits still function), no force-flatten. Portfolio-vs-Risk precedence is left as a **configurable setting**, not fixed, since the right answer may change.

8. **Execution**: first broker integration is **Interactive Brokers**, behind a `Broker` interface built for extension. `PaperBroker` must support injectable noise/delay and independently-modelled price movement (not just mirroring the live feed), so paper testing can probe robustness. Idempotency keys/client order IDs for duplicate-message handling are a **must-have from day one**. Reconciliation: on a Postgres-vs-broker position discrepancy, flag it and keep trading, but while unresolved, risk/sizing calculations use **whichever figure implies the higher risk** (more conservative), not a fixed "trust broker" or "trust Postgres" rule.

9. **Monitoring**: terminal/CLI only through research, backtest, and most of paper trading. FastAPI (read-only) + React/TS dashboard built once live positions are worth watching continuously — monitoring never calls into the trading engine. Alerting starts visual-only; Slack/Discord webhook added once live trading is real.

10. **Repo structure**: single monorepo, directory-per-module, split into separate repos later only if justified.

## Still Open (not blocking Phase 1)
- Exact tick-data vendor/source.
- Broker-specific symbol mapping mechanism (Instrument registry intentionally excludes broker identity).
- Exact shape of the Portfolio/Risk precedence config.

---

## Module Layout

```
quant/
  common/        # Instrument, Tick, TargetPosition, Order, Fill, Position (dataclasses)
  data/          # tick ingestion, DuckLake/Parquet storage (instrument+month), instrument registry, replay
  research/      # feature library, hyperparameter sweep harness + walk-forward mode, MLflow logging
  strategy/      # single Strategy interface, tick-by-tick, declares required lookback window
  backtest/
    vector/      # fast approximate screener, separate implementation, sweep pre-filter only
    event/       # tick-by-tick, runs the real Strategy class unmodified — the trusted backtester
  evaluation/    # shared metrics library; backtest pipeline -> MLflow; live pipeline -> Postgres
  portfolio/     # per-strategy virtual ledger + order/trade engine, proportional reinvestment
  risk/          # synchronous pre-trade check; global breach halts new orders only; config precedence
  execution/     # Broker interface (IBKR first), PaperBroker w/ injectable noise/delay, idempotent order engine, reconciliation
  monitoring/    # CLI first; FastAPI (read-only) + React/TS dashboard from paper-trading phase onward
```

---

## Build Order, broken into shareable tasks

Each phase is split into tasks you can divide between the two of you. Tasks within a phase are mostly parallel-safe except where marked **(blocks: ...)**. "Owner: either" means it doesn't matter who picks it up.

### Phase 1 — Foundations

| # | Task | Depends on | Owner |
|---|------|-----------|-------|
| 1.1 | Repo skeleton: create the `quant/` directory layout above, package configs (pyproject/requirements per module or shared) | — | either |
| 1.2 | `common/` dataclasses: `Instrument`, `Tick`, `TargetPosition`, `Order`, `Fill`, `Position` | 1.1 | either |
| 1.3 | Test scaffold (pytest config, CI workflow running tests on push) | 1.1 | either |
| 1.4 | Local Postgres running (docker-compose or local install) + initial schema for orders/fills/positions | 1.1 | person A |
| 1.5 | Local MLflow server running (docker-compose or local) | 1.1 | person B |
| 1.6 | Local DuckLake/DuckDB + Parquet storage set up, pointed at a local folder | 1.1, 1.2 | person B |
| 1.7 | Decide tick-data vendor/source (resolve open question) — spike/evaluate IBKR feed vs alternatives | — | either |

**Suggested split:** Person A takes Postgres + schema (1.4) and CI (1.3); Person B takes MLflow + DuckLake (1.5, 1.6); both review `common/` types (1.2) together since everything depends on them.

### Phase 2 — Research working

| # | Task | Depends on | Owner |
|---|------|-----------|-------|
| 2.1 | Tick ingestion for the chosen vendor (1.7) into `data/`, normalized into `Tick` | 1.2, 1.7 | person A |
| 2.2 | Instrument registry (venue-agnostic) with at least one FX pair + one crypto instrument defined | 1.2 | person A |
| 2.3 | Replay interface: "give me ticks for instrument X between T0 and T1" used by both backtesters | 2.1 | person A |
| 2.4 | Feature library: rolling moving average, rolling volatility, callable from both backtest and live | 1.2 | person B |
| 2.5 | `Strategy` interface/base class + required-lookback declaration | 1.2 | person B |
| 2.6 | First strategy: 5-min MA + volatility rule, implemented against the Strategy interface | 2.4, 2.5 | person B |
| 2.7 | Event backtester: steps tick-by-tick, calls the real Strategy, simple fill model (next-tick price, fixed spread) | 2.3, 2.5 | person A |
| 2.8 | Vector backtester: fast approximate re-implementation of the same rule logic, for parameter screening | 2.3, 2.6 | person B |
| 2.9 | Evaluation metrics library: P&L, drawdown, win rate, Sharpe/Sortino, markouts (pure functions over trade history) | 1.2 | either |
| 2.10 | Multi-factor cost stress testing in the event backtester (1x/2x/3x transaction cost) | 2.7, 2.9 | either |
| 2.11 | Monte Carlo: bootstrap + block resampling, both reported side by side | 2.9 | either |
| 2.12 | Hyperparameter sweep harness: run a parameter grid through event (and/or vector) backtester, log each run to MLflow | 2.6, 2.7, 2.8, 2.9 | either **(blocks: 2.13)** |
| 2.13 | Walk-forward mode added to the sweep harness (rolling tune/test windows) | 2.12 | either |

**Suggested split:** Person A owns the data path (ingestion → registry → replay → event backtester); Person B owns the strategy/research path (features → Strategy interface → first strategy → vector backtester). Evaluation (2.9-2.11) and the sweep harness (2.12-2.13) are natural "pair together" tasks since they sit on top of both paths.

### Phase 3 — Event backtest confirmed + paper trading

| # | Task | Depends on | Owner |
|---|------|-----------|-------|
| 3.1 | `Broker` abstract interface (`place_order`, `cancel_order`, `get_positions`, `get_account_state`, fill updates) | 1.2 | person A |
| 3.2 | `PaperBroker` implementation with injectable noise/delay and independent price modelling | 3.1 | person A |
| 3.3 | Order engine: order lifecycle tracking + idempotency keys/client order IDs | 3.1 | person A |
| 3.4 | Portfolio: per-strategy virtual ledger (starting cash, equity, realized/unrealized P&L) | 1.2 | person B |
| 3.5 | Portfolio: configurable proportional-reinvestment rule | 3.4 | person B |
| 3.6 | Risk: synchronous pre-trade check, global exposure/drawdown limits | 1.2, 3.4 | person B |
| 3.7 | Risk: halt-new-orders-only behaviour on breach, Portfolio/Risk precedence as a config setting | 3.6 | person B |
| 3.8 | Wire Strategy → Portfolio → Risk → PaperBroker into one runnable paper-trading loop | 3.2, 3.3, 3.5, 3.7, 2.6 | either **(pairing recommended)** |
| 3.9 | Live evaluation pipeline: periodic metrics run against Postgres live/paper state, written to its own Postgres table | 2.9, 3.8 | either |
| 3.10 | CLI monitoring: terminal view of paper-trading positions, P&L, strategy status | 3.8 | either |

**Suggested split:** Person A owns execution/broker-side (3.1-3.3); Person B owns portfolio/risk-side (3.4-3.7); pair up for wiring the full loop together (3.8) since that's where the interfaces actually get tested against each other.

### Phase 4 — Live readiness

| # | Task | Depends on | Owner |
|---|------|-----------|-------|
| 4.1 | `IBKRBroker` real implementation against `Broker` interface | 3.1 | person A |
| 4.2 | Reconciliation: detect Postgres-vs-broker discrepancy, flag it, use the higher-risk figure while unresolved | 4.1, 3.3 | person A |
| 4.3 | Restart/disconnect/duplicate-message test suite against `IBKRBroker` (or a mock of it) | 4.1, 4.2 | person A |
| 4.4 | FastAPI backend: read-only endpoints over Postgres + DuckLake | 3.9 | person B |
| 4.5 | React/TS dashboard: positions, P&L, strategy/deployment status, alerts | 4.4 | person B |
| 4.6 | Emergency controls: manual halt/resume, verified against the halt-new-orders-only behaviour from 3.7 | 3.7, 4.1 | either |
| 4.7 | Small live deployment with explicit approval and risk limits set conservatively | 4.1-4.6 all | both, together |

### Phase 5 — Scale out
More strategies/instruments/brokers; Slack/Discord webhook alerting; revisit data sync approach and repo split only if actually needed by then. Not broken into tasks yet — revisit once Phase 4 is live.

---

## Appendix: Full Q&A from design discussion

### 0. Shared Types
1. Instrument versioning — not needed yet; keep minimal, it just represents the asset.
2. TargetPosition units — instrument-native size AND a normalized GBP equity value.
3. Dataclasses vs pydantic — dataclasses now, pydantic later if needed.

### 1. Data
4. Data source — undecided; want tick-by-tick, can derive OHLC from it if needed.
5. Bars vs ticks — tick-by-tick, intraday focus.
6. Partitioning — instrument + month, possibly sub-partitioned by week.
7. Multi-vendor instruments — registry should not store which broker an order is from.

### 2. Research
8. Feature computation location — lives in code, ephemeral per run, not persisted; naturally differs backtest vs live since it depends on price, but the code computing it is shared.
9. Model registry formality — want heavy automation: write a strategy, sweep hyperparameters, auto-store and evaluate with a range of metrics.
10. First model — simple statistical rule, 5-minute moving averages + volatility; complexity grows later.

### 3. Strategy
11. Interface granularity — tick data, not aiming for HFT/UHFT speeds.
12. Statefulness — sliding-window requirements (5/10 min) for volatility/other params.
13. Parameterization — yes, hyperparameters swept across ranges to find a stable plateau, not one lucky combination.

### 4. Backtesting
14. Vector vs event relationship — resolved via follow-up: one Strategy class used unmodified in both live and event backtest; vector backtester is a separate fast re-implementation for screening only, confirmed via event backtest before trusting.
15. Fill/slippage model — want multi-factor cost stress testing (1x/2x/3x transaction cost).
16. Automated lookahead check — wanted, and resolved architecturally: the one-Strategy-class-everywhere design makes lookahead structurally much harder to introduce in the first place.

### 5. Evaluation
17. Monte Carlo method — both bootstrap and block resampling, want agreement across both.
18. Live evaluation storage — MLflow for test/research runs, a separate Postgres table for live/production.
19. Walk-forward testing — included as a sweep-harness mode (rolling tune/test window splits).

### 6. Portfolio
20. Virtual ledger structure — yes, virtual ledgers via an order/trade engine.
21. Portfolio vs Risk precedence — left configurable/variable, may change later.
22. Initial allocation — fixed cash amount per strategy, with a configurable proportional-reinvestment factor (e.g. 0.5 or 0.75) as profit grows.

### 7. Risk
23. Sync vs async — synchronous check at order-placement time.
24. Auto-halt scope — resolved via follow-up: halts new orders only, existing positions stay open and managed normally.

### 8. Execution
25. First broker — Interactive Brokers, with an extensible interface; PaperBroker needs injectable noise/delay and independent price modelling.
26. Reconciliation — flag discrepancy and keep trading; resolved via follow-up: use whichever of Postgres/broker implies the higher risk while unresolved.
27. Idempotency — must-have from day one.

### 9. Monitoring
28. CLI-first timing — yes, terminal-based until paper/live trading, then build out a dashboard.
29. Alerting — simple/visual to start, Slack/Discord webhook once live trading is real.

### Follow-up round (base currency, halt scope, reconciliation trust)
- Base currency: GBP, fixed (not configurable) for now.
- Halt scope: confirmed — halt blocks new orders only, existing positions keep being managed.
- Reconciliation trust: confirmed — use whichever figure (Postgres or broker) implies the higher risk while the discrepancy is unresolved.
