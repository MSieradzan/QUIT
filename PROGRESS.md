# QUIT — Work Package Progress Tracker

Live tracker for WP0-WP21, as broken down in `design.md` §5/§6. Update this file as part of
the same PR that changes status — don't let it drift behind the code. Only edit your own
WP's row (and the row of a WP you're explicitly unblocking by completing yours); see
`CLAUDE.md` §1 for why.

**Status values:** `BLOCKED` (a dependency isn't ready) · `READY` (dependencies satisfied,
unclaimed) · `IN_PROGRESS` (a worktree/branch exists, work underway) · `IN_REVIEW` (PR open,
local verification in §3 of `CLAUDE.md` passed) · `COMPLETE` (merged to `main`, CI green).

As of now: WP0, WP1, WP2, WP3, WP4, WP5, WP6, WP8 and WP9 are merged to `main`. `design.md`
and `plan.md` are final; `CLAUDE.md` exists. WP1's `replay.py` interface (`Replay.get_ticks`,
returning `list[Tick]`) is frozen for WP4/WP5. WP2's `features.py` interface
(`rolling_moving_average`/`rolling_volatility`, windowed `Decimal | None`) was frozen for
WP3's `ma_vol.py`. WP3's `Strategy` ABC (`base.py`) and `MAVolStrategy` (`ma_vol.py`) are now
complete and frozen for WP4/WP5/WP11 — WP4 and WP5 were `READY` (both were `BLOCKED` on
WP1+WP3; WP1 was already `COMPLETE`). **WP4 is now `COMPLETE`**: `quant_backtest_event`'s
`run_backtest`/`run_backtest_from_replay` and `backtest/event/tests/test_no_lookahead.py`
are merged to `main`. **WP5 is now `COMPLETE`**: `quant_backtest_vector`'s vectorized MA/vol
screener (`run_vector_backtest`/`run_vector_backtest_from_replay`) is merged to `main`.
**WP6 is now `COMPLETE`**: `quant_evaluation.metrics`'s full function set is merged to
`main`, and `Metrics`/`MonteCarloResult` are frozen — **WP21 is now unblocked** (it only
ever needed these output-type shapes, not WP6 finished, but WP6 finished first anyway). WP7
remains `BLOCKED` — WP4, WP5 and WP6 are all done; it only still needs WP21. **WP8 is now
`COMPLETE`**: `quant_execution`'s `Broker` ABC/`AccountState`, `PaperBroker`, and the
idempotent/netting `OrderEngine` are merged to `main` — **WP13 is now unblocked** (it only
ever needed the `Broker` ABC frozen in §3.2, now implemented and tested). **WP13 is now
`COMPLETE`**: `quant_execution.brokers.ibkr`'s `IBKRBroker` is merged to `main` —
**WP14 is now unblocked** (it needed WP13 + WP8, both done; WP18 still also needs WP10,
so it stays `BLOCKED`). **WP9 is now `COMPLETE`**: `quant_portfolio`'s `Portfolio` virtual
ledger (`check_feasibility`, `record_fill`, `get_ledger`, plus the non-frozen `create_ledger`
seeding helper) is merged to `main` — **WP10 is now unblocked** (it only ever needed WP9's
`Portfolio` interface, now implemented and tested). **WP14 is now `COMPLETE`**:
`quant_execution.reconciliation`'s `Discrepancy`/`reconcile`/`higher_risk_figure`/`resolve`,
plus the non-frozen `record_discrepancies`/`get_open_discrepancies` persistence helpers, are
merged to `main` — **WP15 is now unblocked** (it needed WP13 + WP14, both done). **WP21 is
now `COMPLETE`**: `quant_reporting`'s `artifacts.py`/`mlflow_sink.py` are merged to `main` —
**WP7 is now unblocked** (it only ever needed WP4, WP5, WP6 and WP21, all done). WP16 still
also needs WP12, so it stays `BLOCKED` on that alone. **WP10 is now `COMPLETE`**:
`quant_risk.engine`'s `Risk` (`check`'s exposure clamp + drawdown auto-halt, `is_halted`) is
merged to `main` — **WP11 is now unblocked** (it needed WP3/WP8/WP9/WP10, all done; pairing
still recommended, `plan.md` line 213) and **WP18 is now unblocked** (it needed WP10 + WP13,
both done). **WP7 is now `COMPLETE`**: `quant_research.sweep`'s grid sweep
(`run_grid_sweep`) and walk-forward harness (`run_walk_forward_sweep`) are merged to `main`,
logging via WP21's `mlflow_sink.log_backtest_report` rather than a second MLflow
integration — it has no listed dependents in `design.md` §6 (a terminal node), so nothing is
newly unblocked by it. **WP11 is now `COMPLETE`**: `quant_execution.loop`'s
`OrchestrationLoop` (wiring `Strategy -> Portfolio -> Risk -> Broker`, Portfolio-vs-Risk
precedence as a config setting, halt/resume verified through the loop by test) is merged to
`main` — **WP12 is now unblocked** (it needed WP6 + WP11, both now `COMPLETE`). **WP12 is now
`COMPLETE`**: `quant_monitoring`'s periodic live-evaluation computation (`live_eval.py`,
writing `live_evaluation_metrics` rows via WP6's `quant_evaluation.metrics`) and its `click`-
based `cli.py` terminal view (reading the same table plus `positions`/`strategies`) are
merged to `main` — **WP16 is now `READY`** (it needed WP12 + WP21, both now `COMPLETE`).
**WP15 is now `COMPLETE`**: the `execution/tests/brokers/ibkr/` fault-tolerance suite
(restart/disconnect/duplicate-message scenarios against a fake transport) is merged to
`main`, along with the minimal reconnect-on-disconnect and duplicate-fill-dedup logic the
suite exercises in `brokers/ibkr.py`/`order_engine.py` — see its `§4` entry below for why
that went beyond "tests only." It has no solo dependents — **WP19** still also needs
WP16/WP17/WP18, so it stays `BLOCKED` on those three. **WP18 is now `COMPLETE`**:
`quant_risk.control`'s `quant-control halt`/`resume` CLI (design.md §3.8) is merged to
`main` — it has no solo dependents either; **WP19** still also needs WP16 and WP17, so it
stays `BLOCKED` on those two. **WP16 is now `COMPLETE`**: `quant_monitoring.api`'s read-only
FastAPI backend (design.md §3.7's frozen 6-route table) is merged to `main` — **WP17 is now
unblocked** (it only ever needed WP16, now `COMPLETE`). **WP19** is now down to a single
remaining blocker, WP17 (WP13/WP14/WP15/WP16/WP18 are all `COMPLETE`). **WP17 is now
`COMPLETE`**: `quant_monitoring`'s `web/` React/TS/Vite/Tailwind dashboard (design.md §1) —
strategies/positions/P&L/orders/alerts views, consuming WP16's 6 routes only — is merged to
`main`, with its own `npm test` (Vitest + React Testing Library) CI job — **WP19 now has
zero remaining blockers** (WP13/WP14/WP15/WP16/WP17/WP18 are all `COMPLETE`). **WP19 is now
`COMPLETE`**: `quant_execution.live`'s approval-gating mechanism (`approve_live`/
`check_live_approval`, plan.md's hash + git-sha gate) and `build_live_loop`'s
`IBKRBroker`/`OrchestrationLoop` assembly with conservative `Risk` defaults, plus the
`quant-live approve`/`run` CLI, are merged to `main` — **WP20 is now unblocked** (its other
dependency, WP17, was already `COMPLETE`). **WP20 is now `COMPLETE`**:
`quant_monitoring.alerting`'s `AlertSink` foundation (previously entirely unbuilt despite
being in every Phase-4 WP's file tree) plus `ConsoleSink`/`SlackSink`/`DiscordSink`, and two
more default instruments (`GBP/USD`, `ETH/USDT`) in `quant_data.registry`, are merged to
`main` — it has no dependents (`design.md` §6's terminal node); all 21 work packages are now
`COMPLETE`.

---

## 1. Status table

| WP | Status | Branch | Depends on | Blockers |
|---|---|---|---|---|
| WP0 — Foundations | COMPLETE | `wp0-foundations` (merged) | — | none |
| WP1 — Data pipeline | COMPLETE | `wp1-data-pipeline` (merged) | WP0 | none |
| WP2 — Research/Features | COMPLETE | `wp2-research-features` (merged) | WP0 | none |
| WP3 — Strategy | COMPLETE | `wp3-strategy` (merged) | WP2 | none |
| WP4 — Event backtester | COMPLETE | `wp4-event-backtester` (merged) | WP1, WP3 | none |
| WP5 — Vector backtester | COMPLETE | `wp5-vector-backtester` (merged) | WP1, WP3 | none |
| WP6 — Evaluation metrics | COMPLETE | `wp6-evaluation-metrics` (merged) | WP0 | none |
| WP7 — Sweep harness | COMPLETE | `wp7-sweep-harness` (merged) | WP4, WP5, WP6, WP21 | none |
| WP8 — Execution/Broker | COMPLETE | `wp8-execution-broker` (merged) | WP0 | none |
| WP9 — Portfolio | COMPLETE | `wp9-portfolio` (merged) | WP0 | none |
| WP10 — Risk | COMPLETE | `wp10-risk` (merged) | WP9 | none |
| WP11 — Orchestration loop | COMPLETE | `wp11-orchestration-loop` (merged) | WP3, WP8, WP9, WP10 | none |
| WP12 — Live eval + CLI monitoring | COMPLETE | `wp12-live-eval-cli` (merged) | WP6, WP11 | none |
| WP13 — Symbol mapping + `IBKRBroker` | COMPLETE | `wp13-ibkr-broker` (merged) | WP8 | none |
| WP14 — Reconciliation | COMPLETE | `wp14-reconciliation` (merged) | WP13, WP8 | none |
| WP15 — Broker fault-tolerance suite | COMPLETE | `wp15-broker-fault-tolerance` (merged) | WP13, WP14 | none |
| WP16 — FastAPI backend | COMPLETE | `wp16-fastapi-backend` (merged) | WP12, WP21 | none |
| WP17 — React/TS dashboard | COMPLETE | `wp17-react-dashboard` (merged) | WP16 | none |
| WP18 — Emergency controls | COMPLETE | `wp18-emergency-controls` (merged) | WP10, WP13 | none |
| WP19 — Live deployment | COMPLETE | `wp19-live-deployment` (merged) | WP13, WP14, WP15, WP16, WP17, WP18 | none |
| WP20 — Scale-out | COMPLETE | `wp20-scale-out` (merged) | WP17, WP19 | none |
| WP21 — Reporting/artifacts | COMPLETE | `wp21-reporting-artifacts` (merged) | WP0, WP6 | none |

---

## 2. Recommended execution order (≤3 concurrent workers)

Derived from the dependency graph in `design.md` §6, by longest-path level from WP0 and by
downstream fan-out (how many other WPs a given WP directly or indirectly unblocks) — used to
break ties when more than 3 WPs are simultaneously ready. A worker picks up the next-highest
priority `READY` item as soon as it finishes one; this is a priority queue, not fixed
calendar waves.

**Wave 0 — single-threaded gate.** `WP0` only. Everything else is `BLOCKED` on it, and its
pieces (dataclasses, enums, Postgres schema, DuckLake setup, MLflow setup, CI scaffold) are
small and interdependent enough that splitting them across 3 agents risks exactly the
inconsistency WP0 exists to prevent. Recommend one agent (or the user) completes it,
possibly in sub-steps, before any other worktree is created. Do not start Wave 1 worktrees
until WP0 is `COMPLETE` on `main`.

**Wave 1 — first parallel front (3 workers).** Once WP0 is `COMPLETE`, five WPs become
`READY` at once: WP1, WP2, WP6, WP8, WP9. Only 3 workers, so prioritize by downstream
fan-out:
1. **WP2** (unlocks WP3 → WP4, WP5, WP11 → most of the rest of the graph)
2. **WP8** (unlocks WP11, WP13 → WP14, WP15, WP18, WP19 — the entire broker/execution track)
3. **WP9** (unlocks WP10 → WP11 → WP12 → WP16 → WP17 → WP19 → WP20 — the critical path)

Queue next, picked up as soon as a worker frees: **WP6**, then **WP1** (WP1's only
dependents, WP4/WP5, are gated on WP3 anyway, so it's the least urgent of the five — fine to
start last).

**Wave 2 — rolling, as each Wave-1 item lands:**
- WP2 done → **WP3** ready.
- WP9 done → **WP10** ready.
- WP8 done → **WP13** ready.
- WP6's output types frozen (not necessarily all of WP6) → **WP21** ready; low effort, slot
  it in opportunistically — it unblocks WP7 and WP16 later.

**Wave 3 — as Wave-2 items land:**
- WP1 + WP3 done → **WP4**, **WP5** ready (two independent backtesters — good pair for 2 of
  the 3 workers simultaneously).
- WP3 + WP8 + WP9 + WP10 done → **WP11** ready — the biggest integration join in Phases 1-3.
  `plan.md` line 213 flags this as pairing-recommended; if only 3 workers exist, consider
  dedicating 2 of them to WP11 together rather than splitting across unrelated WPs here.
- WP13 + WP8 done → **WP14** ready.
- WP10 + WP13 done → **WP18** ready.

**Wave 4:**
- WP4 + WP5 + WP6 + WP21 done → **WP7** ready.
- WP6 + WP11 done → **WP12** ready.
- WP13 + WP14 done → **WP15** ready.

**Wave 5:** WP12 + WP21 done → **WP16** ready.

**Wave 6:** WP16 done → **WP17** ready.

**Wave 7 — second big join.** WP13, WP14, WP15, WP16, WP17, WP18 all done → **WP19** ready
(live deployment — the join of the entire broker + monitoring + control tracks, `plan.md`
line 229: "both, together"). Treat as carefully as WP11; don't rush it to hit a schedule.

**Wave 8:** WP17 + WP19 done → **WP20** ready (Phase 5 scale-out — structurally light, new
registry files per `design.md` §1, not new wiring).

Critical path (the longest chain, sets the minimum total length regardless of worker count):
`WP0 → WP9 → WP10 → WP11 → WP12 → WP16 → WP17 → WP19 → WP20` (a parallel chain through
`WP0 → WP2 → WP3 → WP11 → ...` is the same length). Keep this chain continuously staffed —
if a worker is ever idle with nothing else `READY`, pulling the next item on this chain is
the right default.

---

## 3. Acceptance criteria per work package

Summarized from `design.md`; the cited section is the authoritative version if anything
here is ambiguous.

**WP0 — Foundations** (§1, §2.1, §2.2, §2.3, §4)
- Repo tree matches `design.md` §1 exactly (module names, `pyproject.toml` per module, uv
  workspace root).
- `common/src/quant_common/types.py` and `enums.py` match §2.1 field-for-field.
- Alembic migrations create every table in §2.2 (`instruments`, `strategies`,
  `strategy_ledgers`, `orders`, `fills`, `positions`, `broker_positions`,
  `reconciliation_log`, `risk_events`, `live_evaluation_metrics`, `broker_symbol_map`).
- DuckLake `ticks` table per §2.3, partitioned instrument+month.
- `docker-compose.yml` brings up Postgres + local MLflow.
- `.github/workflows/ci.yml` runs `uv sync --all-packages` → `ruff check` → `mypy` →
  `pytest` with a Postgres service container.
- `common/src/quant_common/testing.py` factory helpers exist for every §2.1 dataclass.

**WP1 — Data pipeline** (§1, §2.2, §2.3)
- `ingestion.py`, `registry.py` (Postgres-backed instrument registry), `storage.py`
  (DuckLake/Parquet), `replay.py` (shared replay interface) all present and tested.
- Vendor decision for tick data documented (`plan.md` line 138, still open).
- Replay interface is what both WP4 and WP5 build against — confirm its shape satisfies
  both before marking complete.

**WP2 — Research/Features** (§1)
- `features.py`: rolling MA, rolling volatility as pure functions over synthetic ticks (no
  dependency on WP1's real ingestion).

**WP3 — Strategy** (§3.1) — checked off, see §4 below
- [x] `Strategy` ABC in `base.py` matches §3.1's signature exactly: `on_tick`,
  `on_execution_result` (default no-op), concrete `log_decision`, class vars `id`,
  `version`, `required_lookback`.
- [x] `ma_vol.py`: first concrete strategy (5-min MA + volatility rule) subclassing it.
- [ ] Passes the hypothesis no-lookahead test (added in WP4, run against every `Strategy`
  subclass — coordinate with whoever has WP4). Not checkable yet: `test_no_lookahead.py`
  doesn't exist until WP4 is picked up. `MAVolStrategy.on_tick` is built as a pure function
  of `(tick, history)` with no mutable instance state feeding the signal, specifically so it
  passes that test once written — see §4 below for the reasoning. Whoever picks up WP4
  should run it against `MAVolStrategy` as the first/only registered subclass.

**WP4 — Event backtester** (§1, §4) — checked off, see §4 below
- [x] Tick-by-tick replay against a real `Strategy`, simple fill model.
- [x] `backtest/event/tests/test_no_lookahead.py`: hypothesis property test passes against
  every registered `Strategy` subclass.

**WP5 — Vector backtester** (§1)
- Fast vectorized re-implementation of the MA/vol rule for screening, same semantics as the
  event backtester's logic for that strategy.

**WP6 — Evaluation metrics** (§3.4) — checked off, see §4 below
- [x] `metrics.py` pure functions matching §3.4 signatures exactly: `sharpe`, `sortino`,
  `max_drawdown`, `win_rate`, `markouts`, `cost_stress`, `monte_carlo_bootstrap`,
  `monte_carlo_block`.
- [x] `Metrics` / `MonteCarloResult` dataclass fields defined and frozen — this was the actual
  blocker for WP21, not the rest of WP6; both now live in `quant_evaluation.metrics`.
- [x] No shared state, no class — importable by both backtest and live paths per decision 5.

**WP7 — Sweep harness** (§1)
- `sweep.py`: grid sweep + walk-forward mode, logs to MLflow via WP21's `mlflow_sink.py`
  (not a second, ad-hoc MLflow integration).

**WP8 — Execution/Broker** (§3.2, §1) — checked off, see §4 below
- [x] `Broker` ABC + `AccountState` match §3.2 exactly — exactly the 4 methods, no more.
- [x] `PaperBroker` implements it with injectable noise/delay + independent price model in its
  own constructor, not the interface.
- [x] `order_engine.py`: idempotent by `order_id`, handles the many-orders-to-one-broker-order
  netting split described in §2.2's `fills` table note.

**WP9 — Portfolio** (§3.3) — checked off, see §4 below
- [x] `ledger.py`: `check_feasibility` clamps only, never scales up; `record_fill`,
  `get_ledger` per §3.3.
- [x] Reinvestment rule implemented per `plan.md`'s decision 6.

**WP10 — Risk** (§3.3)
- `engine.py`: `check` scales down only, never up; `is_halted()` reads open `risk_events`
  rows (§2.2); Portfolio-vs-Risk precedence is a config value, not hardcoded ordering.

**WP11 — Orchestration loop** (§3.3, §1) — checked off, see §4 below
- [x] `loop.py` wires `Strategy → Portfolio → Risk → Broker` exactly in that sequence (§3.3).
- [x] Halt/resume (WP18's CLI) hits the same code path through this loop — verified by test,
  not by inspection.
- [x] Interfaces from WP3/WP8/WP9/WP10 are consumed as given — this WP does not modify any of
  them.

**WP12 — Live eval + CLI monitoring** (§2.2, §1) — checked off, see §4 below
- [x] Periodic metrics computation (via WP6) written to `live_evaluation_metrics`.
- [x] `cli.py` terminal view reads the same table.

**WP13 — Symbol mapping + `IBKRBroker`** (§2.2, §3.6)
- `broker_symbol_map` migration added (§2.2 schema, PK `(instrument_id, broker_name)`).
- `brokers/ibkr.py`: `IBKRBroker(Broker)` implements exactly the 4 `Broker` methods via
  `ib_async`; connection lifecycle stays internal; symbol translation goes through
  `broker_symbol_map`, never a hardcoded mapping.

**WP14 — Reconciliation** (§3.6) — checked off, see §4 below
- [x] `reconciliation.py`: `Discrepancy`, `reconcile`, `higher_risk_figure`, `resolve` match
  §3.6 exactly.
- [x] Writes/reads `reconciliation_log` (§2.2).

**WP15 — Broker fault-tolerance suite** (§4) — checked off, see §4 below
- [x] `execution/tests/brokers/<name>/`: restart/disconnect/duplicate-message scenarios
  against a fake transport, not a live IB Gateway connection — must run in CI.

**WP16 — FastAPI backend** (§3.7) — checked off, see §4 below
- [x] Routes match the §3.7 table exactly: `GET /strategies`, `/strategies/{id}/positions`,
  `/strategies/{id}/metrics`, `/positions`, `/risk/events`, `/orders`.
- [x] Read-only — no write routes, by design (§3.7's note on the monitoring/engine boundary).
- [x] Reuses WP21's `artifacts.py` functions directly for on-demand reports; no second render
  implementation.

**WP17 — React/TS dashboard** (§1, §4) — checked off, see §4 below
- [x] Positions, P&L, strategy/deployment status, alerts, consuming WP16's routes only.
- [x] Dashboard testing (Vitest/Playwright or similar) picked up here — explicitly out of
  scope for the rest of this spec (§4).

**WP18 — Emergency controls** (§3.8) — checked off, see §4 below
- [x] `quant-control halt --reason "..."` / `quant-control resume` CLI per §3.8 — writes/
  clears `risk_events` row(s), scope=global, action=halt_new_orders.
- [x] No dashboard write route added anywhere to accomplish this (§3.7's boundary holds).

**WP19 — Live deployment** (`plan.md` task 4.7) — checked off, see §4 below
- [x] `approve_live`: refuses on a dirty git tree, else records file hash + git sha onto
  `strategies.approved_hash`/`git_sha` (§2.2).
- [x] `check_live_approval`: mismatch (allow-list, file hash, or git sha) = refuse to start
  (plan.md line 52).
- [x] `build_live_loop`: assembles `IBKRBroker` + `Portfolio` + `Risk` (conservative,
  overridable defaults) + `OrderEngine` into a real `OrchestrationLoop`, verified by running
  it against a fake IB client, not by inspection.
- [x] No real IBKR Gateway connection attempted anywhere in this WP's own tests (confirmed
  with the user — no real account/credentials exist in this environment).

**WP20 — Scale-out** (§1) — checked off, see §4 below
- [x] Additional `alerting/<name>.py` files, more instruments — each addition is a new file +
  one registry line, no changes to `Portfolio`/`Risk`/`loop.py`. (No new broker/strategy was
  added — user-confirmed scope decision, see §4: neither `plan.md` nor `design.md` names a
  concrete second broker or strategy, and `plan.md` line 232 explicitly leaves Phase 5 "not
  broken into tasks yet".)

**WP21 — Reporting/artifacts** (§1, §3.10) — checked off, see §4 below
- [x] `artifacts.py`: `equity_curve_chart`, `tear_sheet_html`, `cost_stress_table` match §3.10
  exactly.
- [x] `mlflow_sink.py`: `log_backtest_report` renders + logs via `MlflowClient.log_figure`/
  `log_text` against the given `run_id`.
- [x] Depends only on WP0's types and WP6's `Metrics`/`MonteCarloResult` shapes — not on WP6's
  full implementation.

---

## 4. Verification status

**WP0** (branch `wp0-foundations`, merged to `main` at `6e94bd4`) — `COMPLETE`, 2026-12-13:
- `uv sync --all-packages`: clean, all 12 workspace members resolve and install.
- `ruff check .`: clean.
- `mypy quant` (strict): clean, 19 source files.
- `pytest`: 13/13 passed, including against a live Postgres (see below).
- `scripts/init_ducklake.py`: runs, creates `ticks` table with the exact columns/types
  from `design.md` §2.3 (verified via `DESCRIBE ticks`).
- `docker compose up -d postgres`, then against the real container:
  - `alembic upgrade head` / `downgrade base` / `upgrade head` again: all clean, no errors.
  - Confirmed all 11 tables from `design.md` §2.2 exist via `psql \dt`.
  - `pg_conn` fixture exercised end-to-end (`test_pg_conn_fixture.py`): insert + read-back
    inside the transaction, then a second test proving the rollback left no row behind.
  - Confirmed `pg_conn` skips (not fails) when pointed at an unreachable Postgres.
- Pushed to `origin/main`. First CI run (`8f3a3d1`'s predecessor) failed: the "Create
  quant_test database" step only created an empty database — nothing applied the alembic
  migration to it before pytest ran, so the live `pg_conn` test hit `UndefinedTable`.
  Reproduced locally, fixed by adding an "Apply migrations" step before the pytest step in
  `ci.yml`, verified locally, repushed as `8f3a3d1` — **CI is green on `origin/main`.**

**WP1** (branch `wp1-data-pipeline`, merged to `main`) — `COMPLETE`, 2026-12-14:
- Added `quant/data/src/quant_data/{ingestion,registry,storage,replay}.py` and
  `quant/data/tests/` (mirrors `src/`), per `design.md` §1/§2.2/§2.3. No files outside
  `quant/data/` touched besides this `PROGRESS.md` update.
- `storage.py`: thin mapping layer over a DuckDB `ticks` table (own idempotent
  `ensure_schema`, matching `scripts/init_ducklake.py`'s column shape exactly); handles the
  naive-UTC <-> tz-aware-UTC boundary so every `Tick` leaving this module is UTC tz-aware.
  `quant/data/pyproject.toml` gained its own `duckdb>=1.1` dependency (it imports it directly;
  previously only available via the root dev group).
- `registry.py`: Postgres-backed instrument registry over `quant_common.schema.instruments`
  (`upsert_instrument`, `get_instrument`, `list_instruments`), plus `seed_default_instruments`
  registering one FX pair (`EUR/USD`) and one crypto pair (`BTC/USDT`) — plan.md task 2.2.
- `ingestion.py`: vendor-agnostic `normalize_tick_row` + a concrete `ingest_csv` /
  `ingest_csv_to_storage` path. **Tick-data vendor decision is still open** (plan.md line 138,
  design.md §1 "Still open") — documented in the module docstring rather than silently picked;
  the API is shaped so a real vendor client only has to produce rows matching `TickRow`.
- `replay.py`: **frozen interface for WP4/WP5** — `Replay(con).get_ticks(instrument_id, start,
  end) -> list[Tick]`, chronological order, `start` inclusive/`end` exclusive. A plain list
  satisfies both: the event backtester (WP4) iterates it tick-by-tick as-is, the vector
  backtester (WP5) bulk-converts it to arrays itself. WP4/WP5 can build against this shape
  directly (real `storage.py`-backed, not a fake) since WP1 is now complete.
- `uv sync --all-packages`: clean. `ruff check .`: clean. `mypy quant` (strict): clean, 23
  source files.
- `docker compose up -d postgres`, `alembic upgrade head` against both `DATABASE_URL` and
  `TEST_DATABASE_URL`, then `pytest`: 31/31 passed (13 pre-existing + 18 new WP1 tests),
  including the `pg_conn`-backed registry tests against the real container.
- Manual sanity check: `storage.connect()` round-tripped a tick through the real
  `./ducklake` path (not just the `tmp_path` test fixture).

**WP2** (branch `wp2-research-features`, merged to `main`) — `COMPLETE`, 2026-12-14:
- Added `quant/research/src/quant_research/features.py` and `quant/research/tests/` (new,
  mirrors `src/`) only — `research/sweep.py` is WP7's scope, not touched here. No
  `pyproject.toml` change needed (only `quant_common.Tick` + stdlib `decimal`/`datetime`).
- `features.py`: `mid_price(tick) -> Decimal`, `rolling_moving_average(ticks, window) ->
  Decimal | None`, `rolling_volatility(ticks, window) -> Decimal | None` (sample stdev,
  ddof=1, of tick-to-tick mid-price returns). Pure functions over a chronologically-ordered
  `Sequence[Tick]`, windowed relative to the last tick's timestamp; `None` means "not enough
  data in the window" (empty history for the MA, fewer than two returns for volatility) —
  never raises, never silently returns 0. Window length is caller-supplied, not hardcoded;
  the 5-min/10-min figures are `ma_vol.py`'s choice (WP3), not this module's.
- **Frozen for WP3**: `ma_vol.py` builds its 5-min/10-min MA crossover + volatility gate
  directly against these three functions.
- Tests built entirely on synthetic ticks via `quant_common.testing.make_tick` — no
  dependency on `quant_data`/WP1's real ingestion, per this WP's acceptance criterion.
- `uv sync --all-packages`: clean. `ruff check .`: clean. `mypy quant` (strict): clean, 24
  source files. `pytest`: 9 new tests passed (33 passed overall in this run; the 7 skips are
  the pre-existing pg_conn-dependent WP0/WP1 tests skipping because no Postgres container was
  up in this worktree session — irrelevant to WP2's pure in-memory functions).

**WP3** (branch `wp3-strategy`, merged to `main` at `933be84`) — `COMPLETE`, 2026-12-14:
- Added `quant/strategy/src/quant_strategy/{base,ma_vol}.py` and `quant/strategy/tests/`
  (new, mirrors `src/`) only, plus `quant/strategy/pyproject.toml` gaining `structlog` and
  `quant-research` as dependencies (and the resulting `uv.lock` update) — the cross-cutting
  files this WP's dependency change actually touches, per `CLAUDE.md` §1. No other module's
  files touched.
- `base.py`: `Strategy` ABC matches §3.1 field-for-field. `log_decision` is concrete and
  built on `structlog.wrap_logger(..., processors=[JSONRenderer()])` constructed locally in
  the module (not a global `structlog.configure()` call, to avoid an import-time side effect
  on logging config decided elsewhere) — emits one JSON line per `on_tick` call, order or
  not, with `timestamp` taken from the **tick's** timestamp (not wall clock, so backtest
  decision logs reflect simulated time), `algo`, `algo_version`, `reason`, and `order` (a
  short `"BUY/SELL <qty> <instrument>"` string, or `None`).
- `ma_vol.py`: `MAVolStrategy` — 5-min/10-min MA crossover gated by a `vol_threshold`
  (constructor param, along with `trade_size`; both are the actual hyperparameters WP7's
  sweep harness will vary later). `required_lookback` is fixed at `timedelta(minutes=10)`
  (the longest window) since it's a `ClassVar` per the frozen interface, not
  instance-configurable.
- **No-lookahead by construction**: `on_tick` computes "previous" MAs from `history` alone
  and "current" MAs from `history` plus the current tick, and compares them to detect a
  crossover — no mutable instance state feeds the signal, so the result is a pure function
  of `(tick, history)` regardless of call order. This is what the hypothesis test WP4 will
  add is expected to exercise; not run here since that test file doesn't exist yet (see §3
  above).
- Tests (`test_base.py`, `test_ma_vol.py`) built entirely on synthetic ticks via
  `quant_common.testing.make_tick`/`make_target_position`/`make_execution_result` — no
  dependency on `quant_data` or a real feed.
- `uv sync --all-packages`: clean (resolved via `py -3.13 -m uv`; plain `uv` isn't on `PATH`
  in this environment but the same binary is reachable that way — noted here in case another
  agent hits the same `uv: command not found`). `ruff check .`: clean. `mypy quant` (strict):
  clean, 26 source files. `uv run pytest` equivalent (`.venv\Scripts\pytest.exe`): 43 passed,
  7 skipped (same pre-existing `pg_conn`-dependent skips as WP1/WP2, no Postgres container up
  in this session) — 10 of the 43 are this WP's new tests. Ran both in the `wp3-strategy`
  worktree before merging and again on `main` after the fast-forward merge (`main` hadn't
  moved since branching, so no rebase was needed).
- **Unblocks**: WP4 and WP5 (both were waiting on WP1 + WP3; WP1 was already `COMPLETE`) —
  both now `READY`, see §1. WP11 still also needs WP8/WP9/WP10, all still `READY`/unclaimed.

**WP4** (branch `wp4-event-backtester`, merged to `main`) — `COMPLETE`, 2026-12-14:
- Added `quant/backtest/event/src/quant_backtest_event/backtester.py` and
  `quant/backtest/event/tests/{test_backtester,test_no_lookahead}.py` only — no other
  module's files touched.
- `backtester.py`: `run_backtest(strategy, ticks) -> BacktestResult` is the pure, DB-free
  core loop — no `Broker`/`Portfolio`/`Risk` involved (that join is WP11's, once WP8/WP9/WP10
  land); this is plan.md task 2.7's simpler, self-contained fill simulation. `BacktestResult`
  reuses `quant_common.types.Order`/`Fill` directly (no parallel dataclass), plus an
  `equity_curve: list[Decimal]` (one mark-to-market entry per tick, shaped to match
  `design.md` §3.4's `max_drawdown(equity_curve: Sequence[Decimal])` signature directly) and
  `final_net_qty`. **Fill model**: a decision made on tick *T* fills at tick *T+1*'s price —
  ask if buying, bid if selling — using the bid/ask spread already on `Tick` itself as the
  "fixed spread" plan.md task 2.7 asks for, rather than inventing a second spread parameter.
  A decision on the final tick has no *T+1* and is correctly left as an unfilled, still
  `PENDING` order rather than being specially dropped. `strategy.on_execution_result(...)` is
  called with the real fill outcome before the next `on_tick` call, per plan.md's "strategy
  must learn the real outcome" feedback-loop requirement. `run_backtest_from_replay(...)` is
  a thin wrapper driving this over WP1's frozen `Replay.get_ticks`.
- `test_backtester.py`: unit tests against a deterministic test-local stub `Strategy` (fill
  price selection, execution-result feedback and its contents, the unfilled-last-tick edge
  case, equity-curve shape/mark-to-market), plus one smoke test round-tripping
  `run_backtest_from_replay` through a real in-memory `Replay`/`storage` with `MAVolStrategy`.
- `test_no_lookahead.py`: the hypothesis property test design.md §4 describes, run directly
  against `Strategy.on_tick` via a small local replay loop that mirrors `run_backtest`'s own
  history-building contract exactly (`history` = every tick strictly before the current one).
  `STRATEGIES_UNDER_TEST = [MAVolStrategy]` — no strategy registry module exists yet (per the
  WP3 note above), so this list is where a future strategy gets added, as test-file
  bookkeeping rather than a change to `quant_strategy/`. Generates chronological tick
  sequences via a hypothesis `@composite`, draws a cutoff index and per-tick price offsets
  for everything after it, and asserts the decision at the cutoff is identical between the
  original and the mutated-after-cutoff sequence. Ran with `--hypothesis-show-statistics`:
  100 passing examples (11 invalid, hypothesis's own internal filtering, not a test failure).
- `uv sync --all-packages`: clean (via `py -3.13 -m uv`, same `PATH` workaround WP3 noted).
  `ruff check .`: one import-order finding in `test_backtester.py`, fixed via `ruff check
  --fix`; clean after. `mypy quant` (strict): clean, 27 source files. `uv run pytest`: 51
  passed, 7 skipped (same pre-existing `pg_conn`-dependent skips as WP1-WP3, no Postgres
  container up in this session) — 8 of the 51 are this WP's new tests.
- `main` had not moved since the worktree was branched (`d4f548f`, verified via
  `git merge-base`), so no rebase was needed before merging.
- **Unblocks**: nothing further yet — WP7 still needs WP5, WP6, WP21 as well. WP5 (vector
  backtester) remains independently `READY`, unaffected by this WP.

**WP6** (branch `wp6-evaluation-metrics`, merged to `main` at `90aa609`) — `COMPLETE`,
2026-12-17:
- Added `quant/evaluation/src/quant_evaluation/metrics.py` and
  `quant/evaluation/tests/test_metrics.py` only, plus `quant/evaluation/pyproject.toml`
  gaining a direct `numpy` dependency (and the resulting `uv.lock` update) and
  `quant_evaluation/__init__.py` (previously empty) re-exporting the public names — the
  cross-cutting files this WP's dependency change actually touches, per `CLAUDE.md` §1. No
  other module's files touched.
- `metrics.py`: all eight §3.4 functions (`sharpe`, `sortino`, `max_drawdown`, `win_rate`,
  `markouts`, `cost_stress`, `monte_carlo_bootstrap`, `monte_carlo_block`), pure functions, no
  shared state, no class.
- **`Metrics`/`MonteCarloResult` fields frozen** (the actual WP21 blocker, not the rest of
  WP6): `Metrics` mirrors `design.md` §2.2's `live_evaluation_metrics` columns (`pnl`,
  `sharpe`, `sortino`, `max_drawdown`, `win_rate`) plus `markouts: dict[timedelta, Decimal] |
  None` for that table's open-ended `metrics` jsonb catch-all. `MonteCarloResult` is a
  distribution summary (`mean`/`median`/`percentile_5`/`percentile_95`/`runs`) shared by both
  `monte_carlo_bootstrap` and `monte_carlo_block`, so "agreement across both" (plan.md
  decision 5) is a comparison of two instances of the same shape. Both land in
  `quant_evaluation.metrics`, not `common/` — they're evaluation output types, not shared
  domain primitives.
- **Flagged assumption, user-confirmed before implementation** (`win_rate`/`markouts`/
  `cost_stress` all take only `Sequence[Fill]`, which carries no `Side` and no post-trade
  market price): sort `trades` by `fill_time`, pair into round-trips
  `(trades[0], trades[1]), (trades[2], trades[3]), ...` (a trailing unpaired fill is dropped);
  `win_rate` = fraction of round-trips where exit price beat entry price; `markouts` is
  computed per-fill using later fills in the same sorted sequence as the only available
  market-price proxy (no replay/tick data reaches this module); `cost_stress` reuses the same
  pairing and an internal assumed cost rate (`_ASSUMED_COST_RATE = Decimal("0.0001")`, 1bp of
  notional per round-trip, since neither `Fill` nor `Order` carries an actual cost figure to
  stress) scaled by each multiplier. All documented in the module docstring.
- `sharpe`/`sortino` take `returns: Sequence[Decimal]` as per-period fractional returns, no
  annualization/risk-free-rate param (signature frozen with no extra args); degenerate cases
  (< 2 points, zero variance, < 2 downside points for sortino) return `0.0`, never raise.
  Decimal→float conversion happens at numpy's boundary inside the function only.
- `monte_carlo_bootstrap`/`monte_carlo_block` use `numpy`'s `default_rng` directly (no seed
  param, frozen signature) — genuinely randomized, so `test_metrics.py` asserts statistical
  properties (`percentile_5 <= median <= percentile_95`, `len(runs) == n_runs`) rather than
  exact values for those two.
- `uv sync --all-packages`: clean. `ruff check .`: one import-order finding, fixed via `ruff
  check --fix`; clean after. `mypy quant` (strict): clean, 28 source files. `uv run pytest`:
  73 passed, 7 skipped (same pre-existing `pg_conn`-dependent skips as WP1-WP4, no Postgres
  container up in this session) — 22 of the 73 are this WP's new tests.
- `main` had not moved since the worktree was branched (`f8d04bf`, verified via `git
  merge-base`), so no rebase was needed; merged via fast-forward. Full verification (sync,
  ruff, mypy, pytest) re-run on `main` after the merge — all clean, same 73 passed/7 skipped.
- **Unblocks**: **WP21** — it only ever needed WP6's output-type shapes (now frozen), not a
  finished WP6, but WP6 finished first anyway. WP7 still needs WP5 and WP21.
**WP5** (branch `wp5-vector-backtester`, merged to `main`) — `COMPLETE`, 2026-12-17:
- Added `quant/backtest/vector/src/quant_backtest_vector/backtester.py` and
  `quant/backtest/vector/tests/test_vector_backtester.py` only (test file named
  `test_vector_backtester.py`, not `test_backtester.py`, specifically to avoid a pytest
  module-basename collision with `backtest/event/tests/test_backtester.py` — neither
  `tests/` directory has an `__init__.py`, so pytest's default import mode requires unique
  basenames across the whole `quant/` tree; renaming on this side was the minimal fix,
  nothing in `backtest/event/` touched). Also added `vectorbt`/`pandas`/`numpy` to
  `quant/backtest/vector/pyproject.toml`'s dependencies, and `pandas-stubs` to the root
  `pyproject.toml`'s shared `dev` dependency group (same pattern as WP3/WP4 adding
  `structlog`/nothing new respectively — an additive, shared-file dependency bump, not a
  restructuring of the dev group). No `[tool.mypy]` override was needed: this installed
  `vectorbt==1.2.2` (with `numba==0.68.1`/`llvmlite==0.50.0`, both with working `cp313`
  wheels) ships its own type information, so strict mypy passed against it with no
  `ignore_missing_imports` escape hatch — **the vectorbt/Python-3.13 compatibility risk
  flagged before starting did not materialize**, so no pandas/numpy-only fallback was
  needed either.
- `backtester.py`: `run_vector_backtest(ticks, strategy: MAVolStrategy) -> VectorBacktestResult`
  is a vectorized re-implementation of `ma_vol.py`'s exact MA-crossover + vol-gate rule,
  reading `MAVolStrategy.FAST_WINDOW`/`SLOW_WINDOW`/`VOL_WINDOW` (class vars) and
  `vol_threshold`/`trade_size` (instance attrs) directly off a passed-in strategy instance
  rather than re-declaring separate parameters, so the screener can't drift out of sync with
  the real strategy's declared config. Crossover detection is a shift-by-one comparison of
  each time-windowed rolling-average series against itself (`fast`/`slow` computed via
  `pandas.Series.rolling(window, closed="both")`, `closed="both"` chosen to approximate
  `features.py`'s inclusive `>= cutoff` window convention as closely as pandas' own windowing
  allows) — proven algebraically equivalent to `ma_vol.py`'s "prev MA (from `history` alone)
  vs. curr MA (`history` + current tick)" comparison, since those are just two consecutive
  points of the same rolling series. Fill timing matches WP4's event backtester exactly: the
  signal array is shifted by one tick before being applied, so a signal from ticks `[0..t]`
  fills at tick `t+1`'s ask (buy) or bid (sell), and a signal on the final tick is dropped by
  the shift (never filled) — same as the event backtester leaving it `PENDING`. Position/order
  simulation itself runs through `vbt.Portfolio.from_orders(..., size_type="Amount",
  direction="Both", init_cash=float("inf"))` (the tooling table's locked-in engine for this
  module); `init_cash=inf` is deliberate — this layer has no Portfolio/Risk feasibility
  checking yet (that's WP9/WP10), so orders must never be rejected for insufficient virtual
  cash, matching WP4's own unconstrained cash bookkeeping. `equity_curve` is **not** read from
  `portfolio.value()` (which assumes a finite starting cash pool and would be infinite here)
  — it's computed directly from the same signed-size/fill-price cumulative cash+position
  arithmetic the event backtester uses, then cast to `Decimal` at this float/numpy-library
  boundary (`design.md` §2.1's explicitly-allowed cast point). Module docstring states plainly
  this is an **approximate** screener (plan.md's own word for it) — rule-equivalent to
  `MAVolStrategy`, not byte-for-byte exact at time-window tie boundaries — so a later, small
  numeric divergence from the event backtester isn't mistaken for a bug.
- `run_vector_backtest_from_replay(...)` is a thin wrapper over WP1's frozen
  `Replay.get_ticks`, mirroring `run_backtest_from_replay`'s shape in
  `quant_backtest_event.backtester`.
- `test_vector_backtester.py`: empty-ticks edge case; a clean upward crossover fills correctly
  (1 trade, `final_net_qty` up by `trade_size`); the same crossover shape gated to zero trades
  by a near-zero `vol_threshold`; a flat/no-crossover series produces zero trades and a flat
  equity curve; a crossover engineered to land on the very last tick never fills; a
  round-trip (up-crossover then down-crossover) cross-checked against the real
  `MAVolStrategy.on_tick` replayed tick-by-tick (same history-building loop
  `test_no_lookahead.py` uses) — asserts the vector screener's trade count and final net
  quantity agree with what the real strategy actually decided, demonstrating rule-equivalence
  rather than float-exact equivalence; and a `run_vector_backtest_from_replay` round trip
  through real in-memory `storage`/`Replay`. All cases built on deterministic synthetic ticks
  with clear margins around window boundaries (no exact-tie edge cases), consistent with the
  "approximate screener" framing above. Before writing the real module, the exact same
  up-then-down scenario and the edge cases above were validated interactively against
  `MAVolStrategy.on_tick`'s real output to confirm signal-tick/direction/net-quantity
  agreement, per this WP's manual-sanity-check requirement.
- `uv sync --all-packages`: clean, 162 packages resolved (via `py -3.13 -m uv`, same `PATH`
  workaround WP3/WP4 noted). `ruff check .`: two `E501` line-length findings in the new files
  (one in `backtester.py`, one in the test file), fixed; clean after. `mypy quant` (strict):
  clean, 28 source files. `uv run pytest`: 58 passed, 7 skipped (same pre-existing
  `pg_conn`-dependent skips as WP1-WP4, no Postgres container up in this session) — 7 of the
  58 are this WP's new tests.
- `main` had not moved since the worktree was branched (`f8d04bf`, verified via
  `git merge-base`), so no rebase was needed before merging.
- **Unblocks**: nothing by itself — WP7 still needs WP6 and WP21, neither claimed yet.

**WP8** (branch `wp8-execution-broker`, merged to `main`) — `COMPLETE`, 2026-12-17:
- Added `quant/execution/src/quant_execution/{broker,order_engine}.py` and
  `quant/execution/src/quant_execution/brokers/paper.py`, filled in the previously-empty
  `quant/execution/src/quant_execution/{__init__,brokers/__init__}.py`, and
  `quant/execution/tests/{test_broker,test_order_engine,brokers/test_paper}.py` only.
  `quant/execution/pyproject.toml` already declared `quant-common` (and
  `quant-strategy`/`quant-portfolio`/`quant-risk` for WP11's future `loop.py`) from WP0's
  scaffolding — no dependency change needed; `broker.py`/`order_engine.py`/`brokers/paper.py`
  only import `quant_common` + stdlib. No other module's files touched.
- `broker.py`: `Broker` ABC (`place_order`, `cancel_order`, `get_positions`,
  `get_account_state`, `on_fill`) + `AccountState`, verbatim from §3.2 — the frozen interface
  for `PaperBroker` here and `IBKRBroker` (WP13) later.
- `brokers/paper.py`: `PaperBroker(Broker)` — fills are synchronous and full: `place_order`
  computes a fill price from an injected `PriceModel` (a small `Protocol`, plus a
  `ConstantPriceModel` default) + slippage noise, stamps `fill_time = order.created_at +
  fill_delay`, and invokes `on_fill` callbacks immediately — deterministic under an injected
  `random.Random`, no real waiting, matching how the event backtester (WP4) simulates fills
  without an event loop. Injectable noise/delay/price-model live in this constructor, not the
  `Broker` interface, per `plan.md` decision 8, so `IBKRBroker` implements the same 5 methods
  without them. **Flagged, documented interface quirk (not a redesign)**: `get_positions()`
  returns `list[Position]` per the frozen §3.2 signature even though broker-account-level
  positions have no per-strategy breakdown (§2.2's `broker_positions` table has no
  `strategy_id` column at all) — `PaperBroker` fills `strategy_id=""` for its own positions
  and documents why inline.
- `brokers/__init__.py`: `BROKER_REGISTRY: dict[str, type[Broker]]` + `get_broker(name,
  config) -> Broker`, exactly as named in `design.md` §1's tree comment. Only `"paper"` is
  registered — `"ibkr"` is WP13's append-only addition, `brokers/ibkr.py` not created here.
- `order_engine.py`: `OrderEngine(broker)` — `submit(orders)` is idempotent by `order_id`
  (a repeated `order_id` across calls is a no-op, not a second broker order), nets orders
  sharing an `instrument_id` into one broker-facing `Order` (signed-size sum; `Side.BUY` if
  net positive else `SELL`), cancels a net-to-zero group without ever calling
  `broker.place_order`, and registers itself via `broker.on_fill` to split an incoming `Fill`
  back across the contributing internal orders by weighted original `requested_qty` — verified
  against `plan.md`'s own worked example (1 : 0.5 weights, a 30%-filled net order splitting
  into 0.3/0.15, not two independently-recomputed 30% fills). Each contributing `Order.status`
  becomes `PARTIAL`/`FILLED` relative to *its own* requested size (correct: if netting against
  an offsetting strategy shrinks what's actually sent to the broker, neither side's full
  request was filled, even once the broker order itself is 100% filled). **In-memory/DB-free**
  by design — like WP4's backtester, it holds no Postgres connection; persisting `orders`/
  `fills` rows during live/paper trading is the orchestration loop's job (WP11, which depends
  on WP8 and will consume `OrderEngine` as its in-memory component), not assigned to this WP.
- Tests use a `FakeBroker` test double (in `test_order_engine.py`, not exported) that never
  auto-fills, specifically so partial/delayed fills can be driven explicitly to exercise the
  netting/allocation math in isolation from `PaperBroker`'s own (separately-tested)
  synchronous-fill behaviour. No Postgres needed by any WP8 test.
- `uv sync --all-packages`: clean, 1 new workspace member resolved (`quant-execution`,
  already a declared root-workspace member from WP0's scaffolding). `ruff check .`: one
  import-order finding in `test_broker.py`, fixed via `ruff check --fix`; clean after.
  `mypy quant` (strict): clean, 32 source files. `uv run pytest`: 93 passed, 7 skipped (same
  pre-existing `pg_conn`-dependent skips as WP1-WP6, no Postgres container up in this
  session) — 13 of the 93 are this WP's new tests.
- `main` had not moved since the worktree was branched (`712b7bd`, verified via `git log`),
  so no rebase was needed before merging. Full verification (sync, ruff, mypy, pytest)
  re-run on `main` after the merge — all clean, same 93 passed/7 skipped.
- **Unblocks**: **WP13** — it only ever needed the `Broker` ABC frozen in §3.2, now
  implemented and tested, not the rest of WP8's internals. WP11 still also needs WP9/WP10.

**WP13** (branch `wp13-ibkr-broker`, merged to `main`) — `COMPLETE`, 2026-12-17:
- **Finding before implementation**: `broker_symbol_map` (§2.2, PK `(instrument_id,
  broker_name)`) was already created by WP0's `0001_initial_schema` migration and already
  defined in `quant_common/schema.py` exactly as specified — no new migration was needed or
  added; this WP's actual remaining scope was the `IBKRBroker` implementation and its symbol
  translation logic.
- Added `quant/execution/src/quant_execution/brokers/ibkr.py` and
  `quant/execution/tests/brokers/test_ibkr.py` only, plus one append-only import + registry
  line in `quant/execution/src/quant_execution/brokers/__init__.py`
  (`"ibkr": IBKRBroker`), `ib_async>=1.0` added to `quant/execution/pyproject.toml`'s
  dependencies (and the resulting `uv.lock` update), and `IBKR_HOST`/`IBKR_PORT`/
  `IBKR_CLIENT_ID` placeholder keys added to `.env.example`. No other module's files touched;
  `broker.py`/`order_engine.py`/`paper.py`/`reconciliation.py`/`loop.py` untouched.
- `ibkr.py`: `IBKRBroker(Broker)` — **exactly** the 5 ABC methods (`place_order`,
  `cancel_order`, `get_positions`, `get_account_state`, `on_fill`) plus `__init__`, no other
  public method, per `CLAUDE.md` §2. Connection lifecycle (the `ib_async.IB` client's
  `connect` call, `execDetailsEvent` wiring) is constructor-internal — no public
  `disconnect`/`reconnect`; reconnect-on-failure is left to WP15's fault-tolerance scope, not
  this one. `IBKRConfig` (frozen dataclass: `host`, `port`, `client_id`, `db_conn: Connection`,
  `ib_factory: Callable[[], IBClient] = ibapi.IB`) follows the same two established patterns
  this codebase already uses: a caller-provided `Connection` for Postgres access
  (`quant_data/registry.py`'s pattern) and a constructor-injectable client factory for
  testability (`PaperBroker`/`PriceModel`'s pattern) — `ib_factory` defaults to the real
  `ib_async.IB` and is overridden by tests with a `FakeIB` double, so no real IB Gateway
  connection is needed anywhere in this WP's own tests.
- **Symbol translation** (§3.6): `place_order`/`get_positions` resolve/reverse-resolve
  `Instrument.id <-> broker_symbol` via a query joining `broker_symbol_map` and `instruments`
  (filtered to `broker_name="ibkr"`) — never a hardcoded mapping. `place_order` raises
  `KeyError` when no mapping row exists rather than silently falling back to anything.
  Contract-building is an internal, IBKR-specific quirk (§3.9): `InstrumentClass.FX` ->
  `ib_async.Forex(broker_symbol)` (e.g. `"EURUSD"`); crypto -> `ib_async.Crypto(base, "PAXOS",
  quote)` split from a `"BASE/QUOTE"`-shaped `broker_symbol` (e.g. `"BTC/USDT"`) — each
  broker is free to store whatever symbol shape it actually needs in `broker_symbol_map`,
  per design.md's intent for that table.
- Verified `ib_async`'s actual installed API (`IB.connect`/`placeOrder`/`cancelOrder`/
  `positions`/`accountSummary`/`openTrades`, `Forex`/`Crypto`/`MarketOrder`,
  `Execution`/`Fill`/`Position`/`AccountValue`'s real fields, `execDetailsEvent`'s
  `(trade, fill)` signature) by inspecting the installed package directly rather than
  assuming names from memory, per the plan's execution-time check. Notably, `ib_async`
  already types order quantities/fill prices/position sizes as `Decimal | None` (not
  `float`), so almost no float-boundary cast was needed at all — only `AccountValue.value`
  (a `str`) needed `Decimal(...)`.
- `order.side.value.upper()` + `order.requested_qty` (passed straight through as `Decimal`,
  `ib_async.MarketOrder` accepts `Decimal` natively) build the `ib_async.Order`, with
  `orderRef = order.order_id` stamped for traceability/future reconciliation — full
  idempotent-retry-on-reconnect handling is explicitly WP15's fault-tolerance scope, not
  built here.
- `get_positions`/`get_account_state` reuse `Position(strategy_id="", ...)` for the same
  documented reason `PaperBroker.get_positions` already does (`broker_positions` has no
  per-strategy breakdown), and map `accountSummary()`'s `TotalCashValue`/`NetLiquidation`/
  `MaintMarginReq` tags into `AccountState`.
- `test_ibkr.py`: a `FakeIB` test double (records calls, no network) covering: connects on
  construction; `place_order` resolves the right contract type for both FX and crypto and
  stamps `orderRef`; `place_order` raises without a mapping row; `cancel_order` cancels a
  matching open trade and no-ops otherwise; `get_positions` maps a known symbol back to its
  `instrument_id` and skips an unmapped one; `get_account_state` maps fake account-summary
  tags; `on_fill` receives a correctly-mapped `Fill` when the fake fires `execDetailsEvent`.
  Seeds real `instruments`/`broker_symbol_map` rows via the `pg_conn` fixture (not a mock of
  the schema), same style `quant_data/tests/test_registry.py` already uses.
- **Shared-infra note**: `quant_test`'s Postgres container (`docker compose up -d postgres`,
  already running — apparently brought up by a concurrent WP9 worktree session, visible as
  container `quit-wp9-postgres-1`) had no migrations applied yet when this WP's tests were
  first run (`relation "instruments" does not exist`, also failing WP1's pre-existing
  registry tests for the same reason — not caused by this WP). Ran `alembic upgrade head`
  against `TEST_DATABASE_URL` (idempotent, additive, needed by every agent's tests against
  this shared container, not specific to WP13) — fixed both the pre-existing WP1 failures and
  this WP's own DB-backed tests; no container was restarted or recreated.
- `uv sync --all-packages`: clean, `ib_async` (and its own transitive deps, e.g. `eventkit`)
  resolved. `ruff check .`: a handful of `E501` line-length findings in the new files, fixed;
  clean after. `mypy quant` (strict): clean, 33 source files — `ib_async` ships its own
  inline types, so no `ignore_missing_imports` override was needed. `uv run pytest`: 108
  passed (0 skipped, since the shared Postgres container was up and migrated in this
  session) — 8 of the 108 are this WP's new tests.
- `main` had not moved since the worktree was branched (`b2dc714`, verified via `git
  rev-parse`/`git log`), so no rebase was needed before merging. Full verification (sync,
  ruff, mypy, pytest) re-run on `main` after the merge.
- **Unblocks**: **WP14** — it needed WP13 + WP8's order engine, both now done, so it's
  `READY`. **WP18** still also needs WP10 (not done yet), so it stays `BLOCKED` on that
  alone.

**WP9** (branch `wp9-portfolio`, merged to `main`) — `COMPLETE`, 2026-12-17:
- Added `quant/portfolio/src/quant_portfolio/ledger.py` and
  `quant/portfolio/tests/test_ledger.py` only, plus `quant_portfolio/__init__.py`
  (previously empty) re-exporting `Portfolio`/`StrategyLedger` — same pattern WP6 used for
  `quant_evaluation/__init__.py`. No `pyproject.toml` change needed: `ledger.py` imports
  `sqlalchemy.engine.Connection` directly, the same way `quant_data/registry.py` does without
  declaring `sqlalchemy` itself — it's pulled in transitively via `quant-common`'s own
  dependency, already present in the shared workspace env. No other module's files touched.
- `ledger.py`: `StrategyLedger` (not a `common/` type — not in §2.1's frozen list, so it's
  defined locally here, same precedent as WP6's `Metrics`/`MonteCarloResult` living in
  `quant_evaluation.metrics` rather than `common/`) mirrors `strategy_ledgers`'s columns
  exactly. `Portfolio.__init__(self, conn: Connection)` holds a caller-owned `Connection`
  (same ownership pattern as `quant_data/registry.py` — this module never owns connection
  lifecycle). **Frozen-interface gap, resolved with the user before implementation** (not
  silently assumed, per `CLAUDE.md` §1): `record_fill(fill: Fill)` only receives a `Fill`
  (`fill_id`, `order_id`, `qty`, `price`, `fill_time`) — no `strategy_id`/`instrument_id`/
  `side` — so it looks those up by querying `orders` via `fill.order_id` (a precondition:
  WP11's future orchestration loop persists the order row before calling `record_fill`;
  raises `ValueError` if the order isn't found, exercised by a dedicated test).
- **Reinvestment formula, confirmed with the user this session** (plan.md decision 6 says a
  configurable factor applies to "realized profit growth," not flat compounding, but doesn't
  say how losses behave): `initial_allocation` is derived as `cash_gbp - realized_pnl_gbp`
  (no new column needed — `cash_gbp` only ever moves by realized P&L in this ledger).
  `available_pot = initial_allocation + realized_pnl_gbp` when `realized_pnl_gbp < 0` (a loss
  reduces the tradeable pot dollar-for-dollar — real capital is gone), else
  `available_pot = initial_allocation + reinvestment_factor * realized_pnl_gbp` (only a
  fraction of profit growth compounds back in). `check_feasibility` clamps
  `abs(target_position.equity_value_gbp)` against this pot, scaling both `native_size` and
  `equity_value_gbp` down by the same ratio when it's exceeded (sign preserved for shorts) —
  never scales up, per §3.3's "clamps only" contract.
- `create_ledger(strategy_id, initial_cash_gbp, reinvestment_factor)` — **confirmed with the
  user as an acceptable small addition** alongside the frozen 3-method interface, to seed
  `plan.md` decision 6's "fixed cash amount per strategy" starting point (same precedent as
  WP1's `seed_default_instruments`/WP8's `get_broker`). Upserts, so re-seeding in tests is
  idempotent.
- `record_fill`'s position/P&L math: `new_net_qty = old_net_qty + signed_qty` always (signed
  addition handles opening, adding, partial-closing and flip-through-zero uniformly); same
  direction add → weighted-average cost basis, zero realized P&L; opposite direction →
  realizes P&L only on the `min(abs(old), abs(new fill))` portion that actually closes
  existing exposure, cost basis of any *same-signed* leftover is unchanged, and a
  flip-through-zero's leftover opens fresh at the fill price. **Flagged assumption**
  (documented in the module docstring, same pattern WP6 used for its own open modeling
  questions — not a stop, since it only affects one derived, non-authoritative column):
  `unrealized_pnl_gbp` has no live price feed reaching this interface (only `Fill`s, never
  ticks), so after each fill it's replaced by the mark-to-that-fill's-price unrealized P&L of
  *only the instrument just filled* — exact for a single-instrument strategy, and never used
  by `check_feasibility`'s clamp (which only reads `realized_pnl_gbp`), so a multi-instrument
  strategy's simplification here doesn't distort risk sizing.
- Tests build `strategies`/`instruments`/`orders` rows directly via `quant_common.schema`
  (no WP9 test precedent existed for this — `quant/common/tests/test_schema.py` explicitly
  defers "end-to-end behaviour against a real Postgres...to whichever WP's tests actually
  read/write these tables"), against the root `pg_conn` transactional fixture. Covers:
  ledger create/get round-trip and the not-found `ValueError`; `record_fill`'s not-found
  `ValueError`; opening, same-direction-add, partial-close, full-close and flip-through-zero
  position scenarios with exact expected P&L/avg-price/unrealized figures; `check_feasibility`
  passthrough-within-pot, never-scales-up, proportional clamp, and short-sign preservation;
  and a dedicated two-strategy test proving the reinvestment asymmetry itself (a +200 profit
  round-trip only grows the pot by `0.5 * 200`, a -300 loss round-trip reduces the pot by the
  full 300 — asserted as exact `Decimal` values, not just incidental coverage from the fill
  tests).
- Brought up `docker compose up -d postgres`, applied `alembic upgrade head` against both
  `DATABASE_URL` and `TEST_DATABASE_URL` (this session's local Postgres had no migrations
  applied yet — first WP this session to need a live container up). `uv sync --all-packages`:
  clean (via `py -3.13 -m uv`, same `PATH` workaround WP3-WP8 noted). `ruff check .`: 9 `E501`
  findings (long lines from inlined `make_fill(...)` calls in the new test file, plus one in
  `ledger.py`), fixed by wrapping/extracting; clean after. `mypy quant` (strict): clean, 33
  source files. `uv run pytest`: **113 passed, 0 skipped** — with a live Postgres up this
  session, the pre-existing `pg_conn`-dependent tests from WP0-WP8 (previously skipping in
  every prior WP's session) ran for real too, not just WP9's own 13 new tests.
- `main` moved to `6218889` (WP13, merged concurrently) while this worktree was in progress;
  rebased `wp9-portfolio` onto it before merging — only conflict was in this file's own
  narrative/status-table prose (both WPs' entries kept, see above), no overlap in actual
  code (WP13 touched `quant/execution/`, this WP touched only `quant/portfolio/`). Full
  verification (sync, ruff, mypy, pytest) re-run after the rebase — still clean, still 113
  passed/0 skipped.
- **Unblocks**: **WP10** — it only ever needed `Portfolio`'s interface frozen in §3.3, now
  implemented and tested, not WP9's internals. WP11 still also needs WP10.

**WP10** (branch `wp10-risk`, merged to `main`) — `COMPLETE`, 2026-12-17:
- Added `quant/risk/src/quant_risk/engine.py` and `quant/risk/tests/test_engine.py` only
  (`quant/risk/tests/` didn't exist yet), plus filling in the previously-empty
  `quant/risk/src/quant_risk/__init__.py` to re-export `Risk` — same pattern
  `quant_portfolio/__init__.py` uses for `Portfolio`. No `pyproject.toml` change needed:
  `engine.py` imports `sqlalchemy` + `quant_common.schema` directly, both already reachable
  transitively via `quant-common`, the same way `quant_portfolio/ledger.py` does. No other
  module's files touched.
- **Three design gaps, confirmed with the user before implementation** (same
  "confirmed with the user" precedent WP9 used for its own reinvestment-formula gap —
  `design.md` §3.3 only says `Risk.check` scales down against "account-level exposure";
  `plan.md` task 3.6 says "global exposure/**drawdown** limits," both; neither pins down a
  drawdown basis or what writes an automatic halt):
  1. **Scope**: enforce both a gross-exposure cap (clamp-only, never up) *and* a
     drawdown-based auto-halt — not exposure-only.
  2. **Drawdown basis**: drawdown-from-initial-capital, not a persisted peak/high-water-mark
     — `design.md`'s schema (frozen, §2.2) has no column for a peak and this WP isn't adding
     one. `total_initial = sum(cash_gbp - realized_pnl_gbp)` and
     `total_current = sum(cash_gbp + unrealized_pnl_gbp)` across every `strategy_ledgers` row
     give both figures from state that already exists (same derivation
     `quant_portfolio/ledger.py` already uses for `initial_allocation`).
  3. **Auto-halt mechanism**: on a breach, `check()` itself inserts one `risk_events` row
     (`scope="global"`, `reason="drawdown_breach"`, `action="halt_new_orders"`,
     `cleared_at=NULL`) — the same mechanism a manual halt (WP18's future
     `quant control halt`) will use, so `is_halted()` reads automatic and manual halts back
     identically, by construction (`design.md` §3.8). Idempotent: `is_halted()` short-circuits
     `check()` before the drawdown check runs again, so a persisting breach never inserts a
     second row.
- `engine.py`: `Risk(conn, max_gross_exposure_gbp, max_drawdown_pct)` — the two limits are
  constructor config, not part of the frozen §3.3 interface, same precedent as WP9's
  `Portfolio.create_ledger`/WP8's `get_broker` config params. `check()` order: (1) if
  `is_halted()`, return the position scaled to zero outright; (2) else clamp against aggregate
  gross exposure (`sum(abs(net_qty * avg_price))` over every `positions` row, all strategies,
  plus the incoming request — `avg_price` is GBP-denominated per `quant_portfolio/ledger.py`'s
  own documented assumption) via the same proportional-scale-down `replace(...)` shape
  `Portfolio.check_feasibility` uses, just account-wide instead of per-strategy; (3) if
  aggregate drawdown then breaches `max_drawdown_pct`, open the risk event and zero the
  (already-clamped) result; (4) else return the exposure-clamped result. `is_halted()` checks
  only `scope="global"` open rows — the frozen signature takes no `strategy_id`, so a
  strategy-scoped row (nothing writes one yet) can't sensibly be checked here.
- **Explicit non-goal, documented in the module docstring**: the Portfolio-vs-Risk precedence
  config `design.md` §3.3 and `plan.md` decision 7 describe belongs in `execution/loop.py`
  (WP11, not frozen anywhere yet) — not implemented here. `check()` makes no assumption about
  whether `Portfolio.check_feasibility` already ran on the `target_position` it's handed, which
  is what leaves room for a precedence config later without touching this file — satisfies
  `PROGRESS.md`'s "precedence is a config value, not hardcoded ordering" line without building
  WP11's loop.
- Tests build `instruments`/`strategies`/`positions`/`strategy_ledgers`/`risk_events` rows
  directly via `quant_common.schema` (no `quant_portfolio` dependency added — `quant/risk/`
  only depends on `quant-common`), against the root `pg_conn` fixture, using
  `quant_common.testing.make_target_position`. Covers: clean pass-through within both limits;
  proportional exposure clamp against other strategies' existing positions (never scales up);
  short-sign preserved when clamping; scale-to-exactly-zero when headroom is already exhausted;
  a drawdown breach zeroing the request and opening exactly one `risk_events` row with the
  right columns; a second `check()` call during a persisting breach not opening a second row;
  `is_halted()` false with no rows, true once one exists; a manually-inserted
  `scope="global", reason="manual"` row tripping `is_halted()`/zeroing `check()` identically to
  an automatic one (proving the shared-mechanism claim by test, not by inspection); a
  `scope="strategy"` row *not* tripping `is_halted()`; and a `cleared_at`-set row not tripping
  it either.
- `docker compose up -d postgres` found port 5432 already bound by a concurrent agent's
  `quit-wp9-postgres-1` container (still up and healthy) — removed this worktree's own
  `postgres` service container rather than fighting over the port, and pointed
  `DATABASE_URL`/`TEST_DATABASE_URL` at that shared instance instead (same shared-container
  situation WP13's entry already noted). Applied `alembic upgrade head` against
  `TEST_DATABASE_URL` (idempotent, no new migration needed — this WP adds no schema).
  `uv sync --all-packages`: clean. `ruff check .`: clean, no findings. `mypy quant` (strict):
  clean, 36 source files. `uv run pytest`: 148 passed, 0 skipped — 10 of the 148 are this WP's
  new tests (two test-authoring bugs caught and fixed before this run: three tests originally
  reused the default `EUR/USD` instrument for both the "other strategy" and the strategy under
  test, hitting a real `instruments_pkey` collision — fixed by seeding the other strategy's
  position under `GBP/USD` instead, same two-instrument pattern WP9's own
  `test_reinvestment_factor_applies_only_to_profit_not_loss` already uses).
- `main` moved to `8030d5a` (WP21, merged concurrently) while this worktree was in progress;
  rebased `wp10-risk` onto it before merging — clean rebase, no conflicts (WP21 touched only
  `quant/reporting/`, this WP touched only `quant/risk/`). Full verification (sync, migrate,
  ruff, mypy, pytest) re-run after the rebase — all clean, 154 passed/0 skipped (the 6 extra
  passes over the pre-rebase 148 are WP21's own tests, now present on top of `main`).
- **Unblocks**: **WP11** (orchestration loop) — it needed WP3/WP8/WP9/WP10, all now
  `COMPLETE` (pairing still recommended, `plan.md` line 213). **WP18** (emergency controls) —
  it needed WP10 + WP13, both now `COMPLETE`.

**WP14** (branch `wp14-reconciliation`, merged to `main` at `e457b00`) — `COMPLETE`,
2026-12-17:
- Added `quant/execution/src/quant_execution/reconciliation.py` and
  `quant/execution/tests/test_reconciliation.py` only, plus an append-only import/export
  addition to `quant/execution/src/quant_execution/__init__.py` (same pattern WP8 already
  established for `Broker`/`AccountState`/`OrderEngine`). No other module's files touched;
  `loop.py` (WP11, still `BLOCKED`), `quant_risk`, and `quant_portfolio` are untouched —
  wiring reconciliation into the live orchestration loop or the risk engine's own `check()`
  is deferred to WP11/WP19, the same way WP8 deferred order/fill persistence to WP11.
- **Finding before implementation**: `reconciliation_log` (§2.2) was already created by
  WP0's `0001_initial_schema` migration and already defined in `quant_common/schema.py`
  exactly as specified — no new migration needed, same situation WP13 found for
  `broker_symbol_map`.
- `reconciliation.py`: free functions, not a class (matches the shape `design.md` §3.6
  actually shows — unlike `Portfolio`/`Risk` in §3.3, that block has no `self`).
  `reconcile(positions, broker_positions) -> list[Discrepancy]` is pure/DB-free: sums the
  virtual per-strategy `positions` by `instrument_id` (several strategies can share one
  instrument) and compares against the broker's own strategy-less positions
  (`strategy_id=""`, the convention `PaperBroker`/`IBKRBroker.get_positions()` already use),
  treating an instrument missing from either side as an implicit zero there; exact
  `Decimal` inequality, no tolerance band, since both figures are ledger-derived rather than
  noisy measurements. `higher_risk_figure(discrepancy, side)` — **confirmed with the user
  before implementation** (not in `design.md`'s wording, which only says "whichever figure
  implies the larger exposure on the given side"): `side` is the side of the order being
  sized against the figure; `Side.BUY` → `max(postgres_qty, broker_qty)` (the more-long
  figure makes a new buy look riskiest against a long cap), `Side.SELL` → `min(...)`
  (the more-short figure, symmetrically).
- **Small additions alongside the frozen three** (same precedent as WP1's
  `seed_default_instruments`, WP8's `get_broker`, WP9's `create_ledger`), needed to satisfy
  this WP's "writes/reads `reconciliation_log`" criterion since `reconcile`/
  `higher_risk_figure` alone never touch the table: `record_discrepancies(conn,
  discrepancies, detected_at) -> list[str]` inserts one unresolved row per discrepancy
  (`id=uuid4()`, `discrepancy=broker_qty - postgres_qty`) and returns the generated ids;
  `get_open_discrepancies(conn) -> list[tuple[str, Discrepancy]]` reads back every
  `resolved=false` row. `resolve(conn, discrepancy_id)` — the `design.md` snippet's shown
  signature (`resolve(discrepancy_id: str) -> None`) can't actually flip a Postgres row
  without a connection, so it gains a leading `conn: Connection`, the same convention
  `quant_data/registry.py`'s free functions already use for DB-touching operations
  `design.md`'s abbreviated signatures don't spell out.
- `test_reconciliation.py`: `reconcile` — matching positions, single-strategy mismatch,
  multiple strategies summed against one broker figure (both matching and mismatched),
  instrument-only-on-one-side against an implicit zero (both directions), multiple
  instruments with only the mismatched one reported. `higher_risk_figure` — table-driven
  per the confirmed rule, both sides, both directions of which figure is conservative.
  `record_discrepancies`/`get_open_discrepancies`/`resolve` — round-tripped against the
  real `pg_conn` transactional fixture (seeding `instruments` rows for the FK), same style
  `quant_portfolio/tests/test_ledger.py` already uses; confirms a resolved discrepancy drops
  out of `get_open_discrepancies` and gets a `resolved_at` stamp, while a still-open one
  doesn't. Built on `quant_common.testing.make_position` (already existed, no new factory
  helper needed).
- `uv sync --all-packages`: clean (via `py -3.13 -m uv`, same `PATH` workaround prior WPs
  noted). `ruff check .`: four `E501` findings in the new test file, fixed (one pair
  deduplicated into a shared `_two_discrepancies()` helper rather than just re-wrapped,
  since the two test methods were constructing byte-for-byte identical fixture data); clean
  after. `mypy quant` (strict): clean, 35 source files. `uv run pytest`: **137 passed, 0
  skipped** (the shared Postgres container from a concurrent session — `quit-wp9-postgres-1`
  — was up and migrated against both `DATABASE_URL` and `TEST_DATABASE_URL` in this
  session) — 16 of the 137 are this WP's new tests.
- `main` had not moved since the worktree was branched (`d52fdc1`, verified via `git
  merge-base`), so no rebase was needed; merged via fast-forward (`e457b00`). Full
  verification (sync, ruff, mypy, pytest) re-run on `main` after the merge — all clean, same
  137 passed/0 skipped.
- **Unblocks**: **WP15** — it needed WP13 + WP14, both now `COMPLETE`, so it's `READY`.

**WP21** (branch `wp21-reporting-artifacts`, merged to `main`) — `COMPLETE`, 2026-12-17:
- Added `quant/reporting/src/quant_reporting/{artifacts,mlflow_sink}.py`,
  `quant/reporting/tests/{test_artifacts,test_mlflow_sink}.py`, and filled in the
  previously-empty `quant_reporting/__init__.py` (re-exports, same pattern
  `quant_evaluation`/`quant_portfolio` use) — plus `plotly`/`jinja2`/`mlflow` added as
  explicit dependencies of `quant/reporting/pyproject.toml` (same pattern WP5 used for
  `vectorbt`/`pandas`/`numpy`: this module imports them directly, not just via the root dev
  group). No other module's files touched.
- `artifacts.py`: `PlotlyFigure` is a PEP 695 `type PlotlyFigure = go.Figure` alias (not a
  plain variable assignment — mypy rejects using a bare variable as a type in an annotation).
  `equity_curve_chart` casts to `float` only at this plotly boundary (design.md §2.1's
  allowed cast point); empty input produces a valid empty figure, never raises.
  `tear_sheet_html`/`cost_stress_table` use inline `jinja2.Template` string constants (no new
  `templates/` directory — design.md's file tree lists only `artifacts.py`/`mlflow_sink.py`
  under `reporting/`). Both template variables are given an explicit `: Template` annotation —
  needed because jinja2's own `Template.__new__` is annotated to return `Any` (a documented
  upstream workaround for a Sphinx build issue, see `environment.py`), which would otherwise
  make every `.render()` call look like it returns `Any` under `mypy --strict`.
- **Flagged assumption, documented in both module docstrings** (same "frozen signature
  doesn't carry every input" situation `quant_evaluation.metrics` already resolved for
  `win_rate`/`markouts`/`cost_stress`): `log_backtest_report(run_id, metrics, trades)`'s
  frozen signature (design.md §3.10) has no `equity_curve`/`cost_stress_result` param, so the
  "standard artifact set" it logs is the pair actually constructible from `metrics`/`trades`
  alone — a `trades`-derived equity curve (same round-trip-pairing convention
  `metrics.cost_stress` already uses internally: sort by `fill_time`, pair into round trips,
  cumulative gross P&L) plus `tear_sheet_html(metrics, trades)`. `cost_stress_table` stays a
  standalone, directly-callable `artifacts.py` function for whichever caller already has a
  `cost_stress_result` (WP7's `sweep.py`, or a future WP16 route) — it was never one of the
  two artifacts `log_backtest_report` itself can build.
- `mlflow_sink.py`: `log_backtest_report` uses `mlflow.tracking.MlflowClient().log_figure`/
  `log_text` against the passed-in `run_id` — not the fluent `mlflow.log_figure`/`log_text`
  API, which requires an active run context; the run is opened by the caller
  (`sweep.py`/the event backtester), not here.
- **Pre-existing shared-fixture bug found and fixed**: root `conftest.py`'s
  `mlflow_tracking_uri` fixture (existing since WP0, apparently never actually exercised by
  any prior WP's tests) built its URI as `f"file://{tmp_path}"` — on Windows this parses as
  `file://C:\...`, which mlflow's `is_local_uri` treats `C` as a remote hostname and rejects.
  Fixed to `tmp_path.as_uri()` (produces the correct `file:///C:/...` form on Windows too),
  same category as WP13's precedent of fixing a shared-infra problem it hit (there: applying
  a missing migration to the shared test container) rather than working around it in one
  WP's own files — this one-line fix is what makes design.md §4's "MLflow tests point at a
  `tmp_path` file:// tracking URI" actually true on Windows, not a redesign of the fixture.
  `test_mlflow_sink.py` also needed `MLFLOW_ALLOW_FILE_STORE=true` set via `monkeypatch` (the
  installed mlflow version puts the file-store backend into "maintenance mode" by default —
  a runtime opt-out of that version's own behaviour, not a design.md requirement, so scoped to
  this one test rather than the shared fixture) and an explicit `mlflow.set_experiment(...)`
  call (a brand-new `tmp_path` file store has no default experiment "0" already on disk).
- `test_artifacts.py`: empty/non-empty equity curves; tear sheet HTML contains metrics values
  and one row per trade, including the markouts sub-table; cost-stress table has one row per
  multiplier. No DB, no real MLflow. `test_mlflow_sink.py`: a real `mlflow.start_run()` against
  the fixed `mlflow_tracking_uri` fixture, then asserts via `MlflowClient.list_artifacts`/
  `download_artifacts` that exactly `equity_curve.html` and `tear_sheet.html` were written and
  contain the expected content.
- Added one `[[tool.mypy.overrides]]` block to the root `pyproject.toml` for `module =
  "plotly.*"`, `ignore_missing_imports = true` — verified necessary first: `plotly` ships no
  `py.typed` marker (unlike `jinja2`/`mlflow`, both of which do), so `mypy --strict` fails on
  the plain import otherwise. The one cross-cutting file touch this WP needed, same category
  as WP3/WP5/WP13's additive dependency-group bumps.
- `uv sync --all-packages`: clean, 36 source files picked up by mypy afterward. `ruff check
  .`: clean (after fixing the `TypeAlias`-vs-`type`-keyword `UP040` finding by switching to
  the PEP 695 form). `mypy quant` (strict): clean, 36 source files. `uv run pytest`: **127
  passed, 0 skipped** (a live Postgres container from a previous WP9 session was still up and
  migrated, so the `pg_conn`-dependent tests ran for real too) — 6 of the 127 are this WP's
  new tests.
- `main` moved to `e457b00` (WP14, merged concurrently) while this worktree was in progress;
  rebased `wp21-reporting-artifacts` onto it before merging — clean rebase, no conflicts
  (WP14 touched only `quant/execution/`, this WP touched `quant/reporting/` plus the shared
  `conftest.py`/root `pyproject.toml`/`uv.lock`, no overlap). Full verification (sync, ruff,
  mypy, pytest) re-run after the rebase: `mypy quant` clean at 37 source files, `uv run
  pytest` **143 passed, 0 skipped** (WP14's own 16 new `test_reconciliation.py` tests now
  included alongside this WP's 6).
- **Unblocks**: **WP7** — it needed WP4, WP5, WP6 and WP21, all now `COMPLETE`, so it's
  `READY`. WP16 still also needs WP12 (not done yet), so it stays `BLOCKED` on that alone.

**WP7** (branch `wp7-sweep-harness`, merged to `main`) — `COMPLETE`, 2026-12-17:
- Added `quant/research/src/quant_research/sweep.py` and
  `quant/research/tests/test_sweep.py` only, plus `quant/research/pyproject.toml` gaining
  direct dependencies on `quant-backtest-event`, `quant-evaluation`, `quant-reporting`,
  `quant-strategy` (and the resulting `uv.lock` update) — the cross-cutting files this WP's
  dependency change actually touches, per `CLAUDE.md` §1. No other module's files touched;
  `quant_backtest_event`/`quant_backtest_vector`/`quant_evaluation`/`quant_reporting`/
  `quant_strategy` are consumed only as already-frozen interfaces.
- `design.md` §1 scopes this WP to `sweep.py` ("grid sweep + walk-forward mode, logs to
  MLflow via WP21's `mlflow_sink.py`") without giving it a concrete signature (unlike the
  frozen §3.x interfaces) — the shape below was designed here, consuming WP4/WP5/WP6/WP21 as
  given, not re-opening any of them.
- `sweep.py`: `run_grid_sweep(strategy_factory, param_grid, ticks, experiment_name) ->
  list[SweepResult]` runs every cartesian-product combination of `param_grid` through
  `quant_backtest_event.backtester.run_backtest` — the event backtester, not the vector one,
  since `run_backtest` is generic over any `Strategy` subclass (the vector backtester is
  `MAVolStrategy`-specific and explicitly documents itself as an approximate screener, not
  the trusted path; plan.md task 2.12 leaves the backtester choice as "either"). Each
  combination logs exactly one MLflow run: `mlflow.log_params` (stringified `Decimal`s),
  `mlflow.log_metric` per `Metrics` field, then `quant_reporting.mlflow_sink
  .log_backtest_report(run_id, metrics, result.fills)` — the one MLflow integration point,
  reused rather than duplicated, per this WP's acceptance criterion.
- **Flagged assumption, documented in the module docstring** (same "frozen signature doesn't
  pin every input" situation WP6/WP9/WP10/WP21 already resolved for their own gaps):
  `quant_evaluation.metrics.sharpe`/`sortino` take `returns: Sequence[Decimal]` with no
  pinned granularity; this layer only has `BacktestResult.equity_curve` (one mark-to-market
  entry per tick), so `_metrics_from_backtest` feeds them the curve's tick-to-tick deltas.
  `pnl` = the curve's final value; `max_drawdown` over the curve itself; `win_rate` over
  `result.fills`.
- `run_walk_forward_sweep(strategy_factory, param_grid, ticks, train_window, test_window,
  step, experiment_name) -> list[SweepResult]` (plan.md task 2.13, "rolling tune/test
  windows"): slides a window over `ticks` using the same half-open `[start, end)` slicing
  convention `Replay.get_ticks` already uses; per fold, runs the full grid on the train
  slice, **selects the highest-train-Sharpe candidate** (flagged assumption — plan.md
  doesn't pin a selection metric; Sharpe is the standard walk-forward tuning criterion and
  was already a computed field), re-runs only that winner on the held-out test slice, and
  logs one MLflow run per fold (test-window metrics, tagged with the fold's
  train/test window boundaries).
- **No `quant_strategy` hardcoding, but a real dependency on it**: the harness takes a
  `strategy_factory: Callable[..., Strategy]` rather than hardcoding `MAVolStrategy`, so it
  stays strategy-agnostic — but it still imports `quant_strategy.base.Strategy` for that
  type (the same type `run_backtest` itself requires), so `quant-strategy` is a direct
  dependency of `quant/research` after all, for the ABC type only, not a concrete strategy.
- `test_sweep.py`: a local test-double `Strategy` (`_BuyOnceStrategy` — buys once on the
  first tick it ever sees, `flip` controls direction) rather than a real
  `quant_strategy.ma_vol.MAVolStrategy`, to keep each scenario's expected equity curve exactly
  predictable. Covers: a 2x2 grid producing 4 distinct `SweepResult`s; a single-combination
  run's logged MLflow params/metrics and `log_backtest_report`'s two artifacts
  (`equity_curve.html`, `tear_sheet.html`) confirmed present via `MlflowClient.list_artifacts`
  — proving "via WP21's sink, not a second ad-hoc integration" by test, not inspection; an
  empty-ticks grid run never raising (zero pnl/win_rate/drawdown); a walk-forward run over a
  monotonically-rising synthetic price series where the long candidate (`flip=1`) has
  strictly higher train-window Sharpe than the short one in every fold, asserting both the
  winning params per fold and the exact fold count (`train=10m, test=5m, step=5m` over a
  30-minute series → 4 rolling folds, computed from the half-open-window arithmetic); and a
  too-short series producing zero folds rather than raising. Needed the same
  `MLFLOW_ALLOW_FILE_STORE=true` `monkeypatch` workaround `quant/reporting/tests
  /test_mlflow_sink.py` (WP21) already found necessary for this installed mlflow version's
  file-store "maintenance mode" — applied here via a module-local `autouse` fixture rather
  than repeating it per test.
- `docker compose up -d postgres` hit the same already-allocated-port situation WP9/WP10/WP13
  noted (`quit-wp9-postgres-1`, a concurrent session's container, still up and healthy) —
  removed this worktree's own `postgres` service container and pointed `DATABASE_URL`/
  `TEST_DATABASE_URL` at that shared instance instead; `alembic upgrade head` against it was
  a no-op (already at head). `uv sync --all-packages`: clean, all workspace members resolved.
  `ruff check .`: one import-order finding in the new test file, fixed via `ruff check
  --fix`; clean after. `mypy quant` (strict): one `no-any-return` finding (`run.info.run_id`
  typed `Any` by mlflow's own incomplete stubs), fixed with an explicit `str(...)` at that
  library boundary; clean after, 39 source files. `uv run pytest`: **159 passed, 0 skipped**
  — 5 of the 159 are this WP's new tests (154 baseline carried over from WP10's last
  recorded run, unchanged).
- `main` had not moved since the worktree was branched (`7980e2b`, verified via `git
  merge-base` against both `main` and `origin/main`), so no rebase was needed; merged via
  fast-forward.
- **Unblocks**: nothing — `design.md` §6's dependency graph has no WP depending on WP7; it's
  a terminal node.

**WP11** (branch `wp11-orchestration-loop`, merged to `main`) — `COMPLETE`, 2026-12-17:
- Added `quant/execution/src/quant_execution/loop.py` and
  `quant/execution/tests/test_loop.py` only, plus an append-only import/export addition to
  `quant/execution/src/quant_execution/__init__.py` (`OrchestrationLoop`, same pattern
  WP8/WP14 already established). No other file touched — `base.py`/`ma_vol.py`/`broker.py`/
  `order_engine.py`/`brokers/*.py`/`ledger.py`/`engine.py` are all consumed exactly as
  `design.md` §3 froze them, per this WP's own criterion that it doesn't modify any of them.
  No `pyproject.toml` change needed: `quant-strategy`/`quant-portfolio`/`quant-risk` were
  already declared dependencies of `quant-execution` from WP0's scaffolding (WP8's
  `PROGRESS.md` entry already flagged this as added "for WP11's future `loop.py`").
- No second agent was available to pair on this WP despite `plan.md` task 3.8's "pairing
  recommended" flag (`plan.md` line 213) — mitigated per the plan: self-review plus an
  explicit test proving the halt/resume path works through the loop itself, not by
  inspection (see below), rather than skipping that criterion.
- `loop.py`: `OrchestrationLoop(conn, strategy, portfolio, risk, order_engine, precedence=
  "portfolio_first")`. `process_tick(tick, history) -> ExecutionResult | None` — `None` if
  `strategy.on_tick` returns `None` (nothing to persist or feed back, since the strategy
  already logged its own "did nothing" reason via `log_decision`); otherwise applies
  `Portfolio.check_feasibility` and `Risk.check` **in the configured `precedence` order**.
  `run(ticks) -> list[ExecutionResult]` drives a tick sequence, building `history`
  incrementally the same way the event backtester (WP4) does — the tick itself is appended
  to `history` only *after* `process_tick` returns, so `on_tick` never sees its own tick in
  `history`.
- **Portfolio-vs-Risk precedence, built here as the config setting `design.md` §3.3 and
  `plan.md` decision 7 call for**: both `quant_portfolio.ledger.Portfolio`'s and
  `quant_risk.engine.Risk`'s own `PROGRESS.md` entries explicitly deferred this to
  `loop.py`, not themselves — `precedence: Literal["portfolio_first", "risk_first"]` picks
  which gate runs first; the other is applied to its (possibly already-clamped) result.
  Default is `design.md` §3.3's "Portfolio then Risk, per `plan.md` line 82".
- **Shrink-to-zero handling (the "strategy must learn the real outcome" feedback loop,
  plan.md's dedicated section)**: if the final `TargetPosition.native_size` is zero after
  both gates, nothing is sent to the broker — an audit `orders` row (`status=REJECTED`,
  `requested_qty` = the originally *requested* size before clamping, for a legible trail of
  what was asked for even though zero was ultimately sent) is written, and
  `strategy.on_execution_result` is called with a `REJECTED` `ExecutionResult` whose
  `rejection_reason` names whichever stage actually zeroed it (checked by inspecting the
  *first-applied* gate's own output: if that alone is already zero, it's the blocking stage,
  regardless of precedence order — the second gate applied to an already-zero target stays
  zero, by both gates' own "clamp only, never scale up, zero stays zero" contracts).
- **Halt/resume surfaces with no halt-specific code in this module** — the explicit
  `PROGRESS.md` acceptance criterion ("verify by test, not by inspection"): `Risk.check`
  already zeroes the target when `Risk.is_halted()` is true, whether the open `risk_events`
  row came from an automatic drawdown breach (`Risk.check` itself) or a manual
  `quant control halt` (WP18, not built yet, but the row shape — `scope="global"`,
  `cleared_at=NULL` — is frozen by `design.md` §3.8/§2.2). A halted tick is handled by the
  exact same shrink-to-zero path as any other zeroing. `test_loop.py`'s
  `test_manual_halt_blocks_new_orders_through_the_loop_and_resume_unblocks` manually inserts
  and then clears such a row and runs real ticks through a real `OrchestrationLoop`,
  asserting the request is rejected while halted and fills normally once resumed — proving
  the claim by running the loop, not by reading the code.
- **Persisting `orders`/`fills` during paper trading, done here** (both WP8's and WP9's own
  `PROGRESS.md` entries named this as this WP's job): an `orders` row is inserted *before*
  `order_engine.submit([order])` is called, because `Portfolio.record_fill` looks the order
  up by `fill.order_id` and needs it to already exist. `PaperBroker` fills synchronously
  inside `submit()`, mutating the exact `Order` object reference `OrderEngine` was given
  (object identity, not a copy) — so after `submit()` returns, the order's `status`/
  `broker_order_id` are already final; this loop writes them back to the `orders` row,
  inserts each fill from `order_engine.get_fills(order.order_id)` into `fills`, and calls
  `portfolio.record_fill(fill)` for each. The `ExecutionResult` fed back to the strategy
  carries the real filled quantity and a weighted-average fill price.
- **Scope, documented in the module docstring, not built speculatively** (`CLAUDE.md` §2):
  this loop drives exactly one `Strategy` instance per instance, submitting one order per
  tick; cross-strategy same-tick netting (`OrderEngine` already supports it, untouched here)
  isn't exercised or tested by this WP, and only `PaperBroker`'s synchronous-fill behaviour is
  — async/IBKR fill timing is Phase 4/WP19 scope.
- `test_loop.py`: a deterministic test-local `Strategy` double (always returns the same
  fixed `TargetPosition` or `None`, as directed — mirrors the stub-`Strategy` pattern
  `backtest/event/tests/test_backtester.py` already uses, since this WP tests the wiring
  between already-tested interfaces, not strategy logic or the no-lookahead property) against
  the real `pg_conn` transactional fixture (this module writes real `orders`/`fills`/
  `positions`/`strategy_ledgers`/`risk_events` rows through real `Portfolio`/`Risk`/
  `PaperBroker`/`OrderEngine` instances, so a fake connection wouldn't exercise the real
  thing — same justification WP9/WP10/WP14 used). Covers: a clean passthrough request that
  fills and is recorded into `positions`/`strategy_ledgers` correctly (including the
  non-obvious fact that `Portfolio`'s virtual ledger only moves `cash_gbp` by realized P&L,
  not the full fill notional — caught a wrong assumption in an early draft of this exact
  test, fixed before this run, not left as a known-wrong assertion); Portfolio clamping the
  request down to what it actually sends; Risk clamping further than Portfolio already did;
  a request shrunk to exactly zero by Portfolio (rejected, reason names "portfolio", no
  fill/ledger writes); the same zeroed by Risk instead (reason names "risk"); both
  `precedence` settings exercised via a case engineered so both gates alone would zero the
  request, confirming the *reported* blocking stage tracks whichever gate actually ran
  first; the halt/resume case described above; `on_tick` returning `None` (no DB writes, no
  feedback call); and a multi-tick `run()` call confirming `history` never includes the
  current tick.
- `docker compose up -d postgres` hit the same already-allocated-port situation WP9/WP10/
  WP13/WP7 noted (`quit-wp9-postgres-1`, a concurrent session's container, still up and
  healthy) — removed this worktree's own unstarted `postgres` service container and pointed
  `DATABASE_URL`/`TEST_DATABASE_URL` at that shared instance instead; `alembic upgrade head`
  against both was a no-op (already at head). `uv sync --all-packages`: clean, 40 source
  files picked up by mypy afterward. `ruff check .`: two findings in the new test file (an
  unused import, one `E501` long line), fixed; clean after. `mypy quant` (strict): clean, 40
  source files. `uv run pytest`: **169 passed, 0 skipped** (the shared Postgres container
  was up and migrated) — 10 of the 169 are this WP's new tests.
- `main` had not moved since the worktree was branched (`8e755a4`, verified via `git log`/
  `git merge-base`), so no rebase was needed; merged via fast-forward. Full verification
  (sync, ruff, mypy, pytest) re-run on `main` after the merge — all clean, same 169 passed/0
  skipped.
- **Unblocks**: **WP12** — it needed WP6 + WP11, both now `COMPLETE`, so it's `READY`.

**WP12** (branch `wp12-live-eval-cli`, merged to `main`) — `COMPLETE`, 2026-12-18:
- Added `quant/monitoring/src/quant_monitoring/{live_eval,cli}.py` and
  `quant/monitoring/tests/{test_live_eval,test_cli}.py` (new, `tests/` didn't exist yet),
  filled in the previously-empty `quant_monitoring/__init__.py` (re-exports, same pattern
  `quant_portfolio`/`quant_risk`/`quant_evaluation` already use), and
  `quant/monitoring/pyproject.toml` gaining `quant-evaluation` and `click>=8.1` as
  dependencies plus a `[project.scripts] quant-monitor = "quant_monitoring.cli:main"` entry
  (and the resulting `uv.lock` update) — the cross-cutting files this WP's dependency change
  actually touches, per `CLAUDE.md` §1. `quant_monitoring/alerting/`, `api/`, `web/` (Phase
  4-5) untouched; no other module's files touched.
- `design.md` gives WP12 no frozen signature the way §3.1-§3.3 do for WP3/WP8/WP9/WP10/WP11 —
  same situation WP7/WP9/WP10/WP14/WP21 were already in. Two genuinely open points were
  resolved with the user before implementation (same "confirmed with the user" precedent
  those WPs used), not silently assumed:
  1. **CLI framework**: `click` — the first CLI in this codebase; `plan.md` also anticipates
     `quant control halt`/`resume` (WP18, not built) and `quant approve-live` under one
     `quant` name later, but unifying those into a shared dispatcher is explicitly left out
     of this WP's scope — `quant-monitor` is its own console script, not a `quant` subcommand
     group.
  2. **"Periodic"**: a one-shot function (`run_live_evaluation`) computes and writes exactly
     one window's metrics per call; a `quant-monitor evaluate` subcommand triggers one run.
     Actual scheduling (cron, systemd timer, or a future ops/deployment WP) is left outside
     this module — no sleep-loop/daemon was built.
- `live_eval.py`: `compute_live_metrics(conn, strategy_id, window_start, window_end) ->
  Metrics` (pure read) is split from `record_live_metrics(...) -> str` (the write) the same
  way `quant_execution.reconciliation`'s `reconcile()`/`record_discrepancies()` already split
  pure computation from persistence; `run_live_evaluation(...)` composes both and is the one
  entry point the CLI (or a future cron trigger) actually needs. **No live equity-curve table
  exists for the live/paper path** (only `fills`, via `orders`), so `compute_live_metrics`
  queries `fills` joined to `orders` filtered to the strategy and to `fill_time` in
  `[window_start, window_end)` (half-open, same convention `Replay.get_ticks`/WP7's
  walk-forward slicing already use), then re-derives the same "trades-derived equity curve"
  convention `quant_reporting.mlflow_sink` and `research/sweep.py`'s own local
  `_metrics_from_backtest` already use independently (sort by `fill_time`, pair into round
  trips, cumulative gross P&L) — re-derived locally here rather than imported, since neither
  existing implementation exposes it as a public function, same "small precedented piece
  re-derived locally" pattern `sweep.py` itself already follows. `pnl` = curve's final value;
  `sharpe`/`sortino` over the curve's deltas; `max_drawdown` over the curve;
  `win_rate` over the window's fills directly via `quant_evaluation.metrics.win_rate`.
  `markouts` left `None` (same precedent: `sweep.py`'s own `_metrics_from_backtest` doesn't
  set it either — no horizon is specified anywhere for the live path). An empty window
  produces an all-zero `Metrics`, never raises, matching `metrics.py`'s own convention.
  `record_live_metrics` inserts one `live_evaluation_metrics` row with `metrics` jsonb left
  `{}` (the open-ended catch-all isn't populated, since markouts/cost-stress aren't computed
  here) and casts `Metrics`'s `float` sharpe/sortino/win_rate to `Decimal` at this
  Postgres-numeric-column boundary, same `Decimal(str(float_value))` pattern
  `quant_evaluation.metrics._summarize_runs` already uses at its own numpy boundary.
- `cli.py`: a `click` group `main` with two subcommands. `evaluate --strategy-id
  --window-start --window-end --database-url` calls `run_live_evaluation` inside
  `engine.begin()` (auto-commit) and prints the written row's id. `status [--strategy-id]
  --database-url` is the terminal view (`plan.md` task 3.10 — "positions, P&L, strategy
  status"): for each matching `strategies` row, prints stage/enabled/version, each
  `positions` row (or "no positions"), and the most recent `live_evaluation_metrics` row (or
  "no live_evaluation_metrics data yet") — a plain formatted multi-line string, no
  curses/TUI framework (`design.md` only asks for "terminal view"; `plan.md` line 133 already
  scopes richer visualization to the Phase 4 dashboard). The formatting logic is factored
  into a standalone `render_status(conn, strategy_id) -> str` specifically so tests can call
  it directly against a `pg_conn`-fixture connection, rather than only through the Click
  command's own `--database-url`-driven `create_engine` call. Both subcommands take
  `--database-url` via `envvar="DATABASE_URL"` (same convention `quant_data/registry.py`'s
  callers already use) and open/dispose their own connection for the call's lifetime — unlike
  `Portfolio`/`Risk`/`loop.py`, which take a caller-owned `Connection` because they're
  embedded in a bigger running process, a CLI invocation is its own process with no caller to
  hand it one. `click.DateTime()`-parsed window bounds are stamped UTC if naive (`_ensure_utc`)
  before reaching `run_live_evaluation`, consistent with `CLAUDE.md`'s "all timestamps UTC,
  tz-aware" rule.
- `test_live_eval.py`: against the real `pg_conn` transactional fixture (same justification
  WP9/WP10/WP11/WP14 used — this reads/writes real `fills`/`orders`/
  `live_evaluation_metrics` rows, a fake connection wouldn't exercise it). Covers: an empty
  window producing all-zero `Metrics`; a profitable round-trip's exact `pnl`/`win_rate`;
  fills entirely before the window and fills starting exactly at `window_end` both excluded
  (exclusive end verified explicitly); a fill starting exactly at `window_start` included
  (inclusive start verified explicitly); `record_live_metrics` round-tripped by reading the
  row back; `run_live_evaluation` end-to-end.
- `test_cli.py`: `render_status` tested directly against `pg_conn` (no strategies; stage +
  positions + latest metrics row all present; no positions yet + no metrics row yet; filters
  correctly by `--strategy-id`, each seeded via a dedicated `_seed_instrument` helper split
  out from `_seed_strategy` after an early draft's shared-instrument PK collision was caught
  and fixed — `strategies` itself has no FK to `instruments`, so only tests that also seed a
  `positions` row need the instrument). `evaluate`/`status` are additionally exercised
  end-to-end via `click.testing.CliRunner`, with `quant_monitoring.cli.create_engine`
  monkeypatched to a thin fake handing back the test's own `pg_conn` — a second real
  `create_engine` connection wouldn't see this transaction's uncommitted seed rows, so this
  is the only way to drive the actual Click commands (not just their formatting helper)
  against seeded data inside one test.
- **Manual sanity check** (`CLAUDE.md`'s UI/CLI-testing expectation, applied to a terminal
  tool): with a real local Postgres up (`docker compose up -d postgres`, `alembic upgrade
  head` against both `DATABASE_URL`/`TEST_DATABASE_URL`), seeded one strategy, one
  instrument, a profitable round-trip (`1.10000` -> `1.10100` on 10,000 units) and a
  position row directly via `quant_common.schema`, then ran the real installed
  `quant-monitor` console script: `quant-monitor evaluate --strategy-id sanity-strat
  --window-start ... --window-end ...` wrote a row and printed its id;
  `quant-monitor status --strategy-id sanity-strat` printed `stage=paper`, the position row,
  and `pnl=10.00000 ... win_rate=1.0` — matching the seeded round-trip exactly. Seed/cleanup
  data removed afterward; no `pg_conn`-fixture test was affected (wholly separate from the
  sanity check).
- `uv sync --all-packages`: clean, `quant-monitoring` resolved with its two new dependencies.
  `ruff check .`: two import-order findings (`__init__.py`, `cli.py`), fixed via `ruff check
  --fix`; clean after. `mypy quant` (strict): clean, 42 source files. `uv run pytest`: **181
  passed, 0 skipped** (a live Postgres container from this session was up and migrated) — 12
  of the 181 are this WP's new tests (one test-authoring bug caught and fixed before this
  run: `test_render_status_filters_by_strategy_id` seeded two strategies while `_seed_strategy`
  still also inserted the shared `EUR/USD` instrument each time, hitting a real
  `instruments_pkey` collision — fixed by the `_seed_instrument`/`_seed_strategy` split
  described above, not by working around the collision in the test itself).
- `main` had not moved since the worktree was branched (`5f00661`, verified via `git
  log`/`git fetch origin`), so no rebase was needed; merged via fast-forward. Full
  verification (sync, ruff, mypy, pytest) re-run on `main` after the merge — all clean, same
  181 passed/0 skipped.
- **Unblocks**: **WP16** (FastAPI backend) — it needed WP12 + WP21, both now `COMPLETE`, so
  it's `READY`.

**WP15** (branch `wp15-broker-fault-tolerance`, merged to `main`) — `COMPLETE`, 2026-12-18:
- Added `quant/execution/tests/brokers/ibkr/{conftest,ibkr_fakes,test_restart,
  test_disconnect,test_duplicate_message}.py` (new, per `design.md` §4/§4.3's
  `execution/tests/brokers/<name>/` path) — a self-contained `FaultyFakeIB` double (not
  imported from WP13's `test_ibkr.py`, so no cross-file coupling to that module's own
  double), plus `broker_factory`/`fake_ib`/`eurusd_mapping` fixtures in `conftest.py`. The
  shared double lives in `ibkr_fakes.py`, not `conftest.py` itself, specifically so test
  files can `import ibkr_fakes` directly for type hints without a bare `import conftest`
  risking a `sys.path` collision with the repo-root `conftest.py` (no `__init__.py`
  anywhere in this tree, so pytest's default import mode makes every test-directory module
  name global).
- **Scope finding, resolved with the user before implementation**: `design.md`'s own WP15
  acceptance criterion (§4) describes a test suite only. But WP13's and WP8's `§4` entries
  above explicitly say reconnect-on-failure and idempotent-retry-on-reconnect were left
  *unbuilt*, deferred to "WP15's fault-tolerance scope" — not just untested. Since no other
  WP was going to build that logic, and a test suite that only documents an unfixed
  duplicate-fill double-count bug can't itself be a passing, meaningful fault-tolerance
  suite, the user explicitly chose (over the alternative — tests-only, blocker filed for a
  human) to expand this WP to build the minimal fix alongside the tests. This is logged here
  because it's the one place this WP's diff touches files `CLAUDE.md` §1 would otherwise
  reserve for WP8/WP13 — not done silently.
- `brokers/ibkr.py`: added `isConnected()` to the `IBClient` Protocol; a new private
  `_ensure_connected()` (single reconnect attempt, called at the start of all four `Broker`
  methods) — connection lifecycle recovery stays internal per §3.9, no new public method.
  `place_order` is now also idempotent by `orderRef`: if `openTrades()` already has a trade
  with the given `order.order_id`, it's a no-op — covers a process restart replaying an
  order the broker already has open, which `OrderEngine`'s own `_seen_order_ids` can't catch
  if the replaying `OrderEngine` instance is a fresh one.
- `order_engine.py`: `_handle_fill` is now idempotent by `fill.fill_id` (for `IBKRBroker`
  this is the broker's own execution id, already passed through unchanged) via a
  `_seen_fill_ids` set — a redelivered execution report (duplicate-message, e.g. after a
  broker-side reconnect) is now a no-op instead of double-counting the fill. Deliberately
  *not* touched: `common/types.py`'s `Fill` (frozen per `CLAUDE.md` §1 — no field needed,
  the existing `fill_id` already carries the broker's execution id) and `loop.py`'s
  `broker_fill_id=None` (an audit-trail/traceability gap, not a correctness one, since the
  dedup now happens before a duplicate ever reaches persistence — left as a minor,
  non-blocking follow-up, not required by this WP's acceptance criteria).
- `test_ibkr.py` (WP13's file): minimal, mechanical addition only — `FakeIB.isConnected()`
  and a `_connected` flag, required to keep it structurally satisfying the now-larger
  `IBClient` Protocol; defaults to behaving exactly as before (always "connected" once
  `connect()` is called, which `__init__` already does), so none of WP13's existing
  assertions changed.
- New suite: `test_restart.py` (fresh `IBKRBroker` instance against a `FakeIB` pre-seeded
  with broker-side state — positions/open trades/account values — reflects that state
  correctly with no in-memory history; a pre-existing open order is still cancellable; a
  replayed already-placed order is a no-op; `reconciliation.reconcile()`/`higher_risk_figure`
  still resolve a discrepancy correctly across a restart), `test_disconnect.py` (a connect
  failure on construction propagates; an operation transparently reconnects before acting
  when the client has dropped; a reconnect attempt that itself fails propagates rather than
  being swallowed; `cancel_order` reconnects too), `test_duplicate_message.py` (bare
  `IBKRBroker.on_fill` relays a redelivered execution report unfiltered — dedup is
  deliberately not its job; wiring a real `OrderEngine` to it proves the redelivered
  execution is now absorbed without double-counting the fill or over-filling the order).
- `uv sync --all-packages`: clean. `ruff check .`: a handful of import-order/line-length
  findings in the new test files, fixed; clean after. `mypy quant` (strict): clean, 42
  source files (new test files are also covered — root `pyproject.toml`'s mypy config
  applies workspace-wide, not just to `src/`). `uv run pytest`: 191 passed, 0 skipped (a
  live Postgres container was up and migrated this session) — 10 of the 191 are this WP's
  new tests; re-ran `quant/execution/tests` alone (57 passed) to confirm zero regressions
  in WP8/WP11/WP13/WP14's existing tests after the `order_engine.py`/`ibkr.py` changes.
- `main` had not moved since the worktree was branched (`001d487`, verified via `git log`),
  so no rebase was needed; merged via fast-forward. Full verification (sync, ruff, mypy,
  pytest) re-run on `main` after the merge — all clean, same 191 passed/0 skipped.
- **Unblocks**: no WP depends on WP15 alone — **WP19** (live deployment) also still needs
  WP16, WP17 and WP18, so it stays `BLOCKED` on those three.

**WP18** (branch `wp18-emergency-controls`, merged to `main`) — `COMPLETE`, 2026-12-19:
- Added `quant/risk/src/quant_risk/control.py` and `quant/risk/tests/test_control.py` only,
  plus `quant/risk/pyproject.toml` gaining `click>=8.1` as a dependency and a
  `[project.scripts] quant-control = "quant_risk.control:main"` entry (and the resulting
  `uv.lock` update) — the cross-cutting files this WP's dependency change actually touches,
  per `CLAUDE.md` §1. No other module's files touched; `quant_risk/engine.py`,
  `quant_execution/`, and `quant_monitoring/` are untouched.
- **Module placement, resolved with the user before implementation**: `design.md` §1's file
  tree never lists a module for `quant control halt`/`resume` at all — a real gap, not a
  decision to override. Placed in `quant_risk` (not `quant_execution`, despite `loop.py`'s own
  tree comment "also halt/resume", and not a new top-level module) because `quant_risk/
  engine.py` already owns the `risk_events`/`is_halted()` semantics this CLI only ever
  writes/clears rows for, and already depended on nothing but `quant-common` — this is the
  first WP to add `click` to `quant_risk`, mirroring `quant_monitoring/cli.py`'s shape exactly
  (own `--database-url` option via `envvar="DATABASE_URL"`, own connection per invocation,
  `click.group()` named `main`). Not folded into a unified `quant` dispatcher spanning other
  WPs' commands — `quant_monitoring/cli.py` had already explicitly scoped that decision out as
  not its WP's to make, and it isn't this WP's either; `quant-control` is its own standalone
  console script, parallel to `quant-monitor`.
- `control.py`: `halt(conn, reason) -> tuple[str, bool]` — inserts a `risk_events` row
  (`scope="global"`, `action="halt_new_orders"`, `cleared_at=None`) unless one is already open,
  in which case it's a no-op returning the existing row's id and `inserted=False` — the same
  idempotency `Risk.check()`'s own automatic-breach path already has, applied here to the
  manual path too (not re-litigated as a new assumption, just extended consistently).
  `resume(conn) -> int` clears `cleared_at` on **every** currently-open `scope="global"` row,
  not just one. **Resolved reading of design.md's literal "sets cleared_at on that row"**
  (singular): since `Risk.is_halted()` treats any open global row as a halt regardless of
  `reason`, an automatic drawdown-breach row and a manual-halt row can be open at the same
  time, and clearing only one would leave the system still halted — documented in the module
  docstring as the resolved reading, same pattern prior WPs used for their own open points.
- CLI: `@click.group() def main()` with `halt --reason TEXT --database-url` and
  `resume --database-url` subcommands, each echoing the outcome (`"halted: opened risk_events
  row <id>"` / `"already halted: risk_events row <id> is still open"` /
  `"resumed: cleared N risk_events row(s)"` / `"not halted: nothing to clear"`).
- `test_control.py`: against the real `pg_conn` transactional fixture (writes/clears real
  `risk_events` rows, same justification `test_engine.py` already uses) — `halt` inserts the
  expected row; `halt` called twice is idempotent (same id, no second row); `resume` clears an
  open manual-halt row and returns `1`; `resume` with nothing open returns `0`; `resume`
  clears two simultaneously-open rows (one `reason="manual"`, one `reason="drawdown_breach"`)
  in one call, returning `2`. **Verified by test, not by inspection** (the precedent WP10/WP11
  set for "shared mechanism" claims): a real `quant_risk.engine.Risk` instance's
  `is_halted()` flips `True` after `halt()` and back to `False` after `resume()`, proving the
  CLI and the engine really do share one mechanism rather than two similar-looking ones. Both
  Click subcommands are additionally exercised end-to-end via `click.testing.CliRunner`, with
  `create_engine` monkeypatched to hand back the test's own `pg_conn` — identical pattern to
  `quant_monitoring/tests/test_cli.py`'s `_FakeEngine`/`_FakeConnCtx`.
- **Manual sanity check** (`CLAUDE.md`'s UI/CLI-testing expectation, applied to a terminal
  tool, same as WP12's precedent): with a real local Postgres up (`docker compose up -d
  postgres`, `alembic upgrade head` against both `DATABASE_URL`/`TEST_DATABASE_URL`), ran the
  real installed `quant-control` console script against the dev DB: `halt --reason "sanity
  check"` opened a row; a second `halt` call reported "already halted" against the same row
  id, not a new one; `resume` cleared it and reported `cleared 1`; a second `resume` call
  reported "not halted: nothing to clear". Sanity-check row removed from the dev DB afterward;
  no `pg_conn`-fixture test was affected.
- `uv sync --all-packages`: clean, `quant-risk` resolved with its one new dependency (via
  `py -3.13 -m uv`, the established `uv`-not-on-`PATH` workaround every prior WP this session
  noted). `ruff check .`: clean, no findings. `mypy quant` (strict): clean, 43 source files.
  `uv run pytest`: **201 passed, 0 skipped** (a live Postgres container from this session was
  up and migrated) — 10 of the 201 are this WP's new tests (191 baseline carried over from
  WP15's last recorded run, unchanged).
- `main` had not moved since the worktree was branched (`09e145a`, verified via `git
  rev-parse`/`git log`), so no rebase was needed; merged via fast-forward.
- **Unblocks**: no WP depends on WP18 alone — **WP19** (live deployment) also still needs
  WP16 and WP17, so it stays `BLOCKED` on those two (down from three, now that WP18 is done).

**WP16** (branch `wp16-fastapi-backend`, merged to `main`) — `COMPLETE`, 2026-12-19:
- Added `quant/monitoring/src/quant_monitoring/api/{main,routes}.py` (the file tree's two
  placeholders, previously empty) and `quant/monitoring/tests/api/test_routes.py` (new,
  mirrors `src/quant_monitoring/api/`) only, plus `quant/monitoring/src/quant_monitoring/
  api/__init__.py` (previously empty) re-exporting `app`, and `quant/monitoring/pyproject.toml`
  gaining `fastapi`, `uvicorn[standard]`, `quant-reporting` as dependencies and a
  `[project.scripts] quant-api = "quant_monitoring.api.main:run"` entry — the cross-cutting
  files this WP's dependency change actually touches, per `CLAUDE.md` §1. `cli.py`,
  `live_eval.py`, `alerting/`, `web/` are untouched; no other module's files touched.
- Two cross-cutting, repo-root additions, both needed because this is the first WP to bring
  FastAPI into the codebase, same "small precedented root-config addition" category as WP5's
  `pandas-stubs`/WP21's `plotly` mypy override: `httpx>=0.27` added to the root
  `pyproject.toml`'s shared `dev` group (FastAPI's own `TestClient` requires it — no module
  imports it directly, so it belongs in the shared group, not `quant_monitoring`'s own
  dependencies); a `[tool.ruff.lint.flake8-bugbear] extend-immutable-calls = ["fastapi.Depends",
  "fastapi.Query"]` entry (ruff's `B008` otherwise flags FastAPI's own `Depends(...)`/
  `Query(...)` default-argument idiom as the mutable-default-argument bug it's unrelated to).
- **On-demand report route, resolved with the user before implementation**: `design.md` §3.7
  freezes exactly 6 routes, none of them a report; §3.10 and this WP's own `PROGRESS.md`
  acceptance criteria both require reusing WP21's `quant_reporting.artifacts` renderers for an
  "on-demand report" anyway. Resolved (user-confirmed, recommended option) as a `?format=html`
  query param on `GET /strategies/{id}/metrics` — same route from the table, no 7th endpoint;
  `format=json` (the default) returns the row as JSON, `format=html` renders
  `tear_sheet_html(metrics, trades)` instead, 404 if the strategy has no
  `live_evaluation_metrics` row yet.
- `routes.py`: one `APIRouter`, exactly the six §3.7 routes, each a thin `select(...)` against
  `quant_common.schema` tables via an injected `Connection` (no ORM, per `CLAUDE.md` §2) —
  response shapes are small `pydantic.BaseModel`s defined locally in this file (view-layer
  types, not a new shared `quant_common` type). `get_connection` (a generator-function
  dependency, `DATABASE_URL`-backed, same envvar convention `quant_data/registry.py`/`cli.py`
  already use) lives here rather than in `main.py`, specifically to avoid a circular import
  between the two (`main.py` builds the app from this module's router; a route function needs
  the actual `get_connection` callable object, not just its result, since `Depends(...)` and
  tests' `app.dependency_overrides[...]` both key off object identity) — a minor, documented
  placement choice, not a new file beyond the two `design.md` §1 already lists.
  `/strategies/{id}/metrics`'s `?format=html` branch re-derives `live_eval.py`'s
  `_fills_in_window`-shaped query locally (that helper isn't exported) — same "small
  precedented piece re-derived locally" pattern `sweep.py`/`live_eval.py` themselves already
  established, rather than changing WP12's file for this WP. `/positions` groups `positions` +
  `broker_positions` per instrument (every strategy's row plus the single broker row, if any) —
  the side-by-side reconciliation shape `design.md`'s own route description names. `/orders`
  filters by `strategy_id`/`status` query params and nests each order's `fills`.
- `main.py`: builds the `FastAPI` app from `routes.py`'s router only — no write routes
  anywhere, per `plan.md` line 133. `run()` wraps `uvicorn.run(...)` for the `quant-api`
  console script, since a script entry must be a callable, not an ASGI app object.
- No DuckLake/tick-data route exists in the §3.7 table, so no DuckLake dependency was added
  here, despite that table's own "over Postgres + DuckLake" header — flagged rather than
  silently adding an unrequested route.
- `test_routes.py`: FastAPI's `TestClient` with `get_connection` overridden (a real generator
  function yielding the fixture connection, not a plain callable returning an iterator — the
  distinction matters, since FastAPI only runs a dependency's teardown half when the override
  is itself recognized as a generator function) to the real `pg_conn` transactional fixture
  (design.md §4), seeded via `quant_common.schema` directly, same style `test_cli.py` already
  uses. Covers: each of the 6 routes against seeded data and the empty-table case; the
  `?format=html` branch asserting real rendered HTML (containing the metrics values) comes
  back, and the 404-when-no-metrics-row case; `/orders`'s `strategy_id`/`status` filters and
  nested `fills`; `/positions`'s side-by-side shape with a strategy position, a broker
  position, and an instrument present on only one side.
- **Manual sanity check** (`CLAUDE.md`'s UI-testing expectation, applied to an API, same
  precedent WP12/WP18 used for CLI tools): with a real local Postgres up, seeded one
  instrument/strategy/position/broker-position/live-metrics-row/risk-event/order+fill, started
  the real installed `quant-api` console script, and hit all six routes plus
  `?format=html` via `curl` — every response matched the seeded data exactly, and the HTML
  branch returned a real rendered tear sheet. The server process was stopped afterward.
  Cleanup of the seeded rows from the dev `quant` database was blocked by this session's
  auto-mode safety classifier (a `DELETE` against a shared database read as a destructive
  action) — **left as a known, flagged loose end for a human to clean up**: the rows
  (`strategies.id='sanity-strat'`, `instruments.id='SANITY/USD'`, and their associated
  `positions`/`broker_positions`/`live_evaluation_metrics`/`risk_events`/`orders`/`fills`
  rows) are confined to the local dev `quant` database, not `quant_test`, so no `pg_conn`-
  fixture test is affected by them.
- Brought up `docker compose up -d postgres`; port 5432 was already bound by a concurrent
  WP18 session's `quit-wp18-postgres-1` container (same shared-container situation prior WPs'
  entries already noted) — removed this worktree's own unstarted `postgres` service container
  and pointed `DATABASE_URL`/`TEST_DATABASE_URL` at that shared instance instead; `alembic
  upgrade head` against both was a no-op (already at head). `uv sync --all-packages`: clean,
  171 packages resolved (via `py -3.13 -m uv`, the established workaround). `ruff check .`:
  one `B008` false-positive on FastAPI's `Depends(...)` idiom, fixed via the bugbear exemption
  above; clean after. `mypy quant` (strict): clean, 45 source files. `uv run pytest`: **211
  passed, 0 skipped** (the shared Postgres container was up and migrated) — 10 of the 211 are
  this WP's new tests (201 baseline carried over from WP18's last recorded run, unchanged).
- `main` moved to `7d016dc` (WP18, merged concurrently) while this worktree was in progress;
  rebased `wp16-fastapi-backend` onto it before merging — clean rebase, no conflicts (WP18
  touched only `quant/risk/`, this WP touched only `quant/monitoring/` plus the shared root
  `pyproject.toml`/`uv.lock`, no overlap). Full verification (sync, ruff, mypy, pytest) re-run
  after the rebase — all clean, 211 passed/0 skipped. Merged via fast-forward; full
  verification re-run again on `main` after the merge — same result.
- **Unblocks**: **WP17** (React/TS dashboard) — it only ever needed WP16, now `COMPLETE`, so
  it's `READY`. **WP19** (live deployment) is now down to a single remaining blocker, WP17.

**WP17** (branch `wp17-react-dashboard`, merged to `main`) — `COMPLETE`, 2026-12-19:
- Added `quant/monitoring/src/quant_monitoring/web/` (`design.md` §1: "React/TS/Vite/
  Tailwind dashboard, separate npm project") with its own `package.json`/`package-lock.json`,
  not folded into the uv workspace. No `quant/` Python files touched. Also added one new,
  additive `web` job to `.github/workflows/ci.yml` (the existing `test` job's steps are
  unchanged) — a deliberate, user-confirmed scope decision, since `design.md` names no CI
  wiring for this WP's own test layer and `CLAUDE.md` §1 doesn't list `ci.yml` as a WP17
  cross-cutting file; without it, this WP's Vitest suite would never run anywhere but a
  contributor's own machine.
- Stack: Vite + React 19 + TypeScript 7 + Tailwind v4 (via `@tailwindcss/vite`, no
  `tailwind.config.ts`/PostCSS needed at v4) + `oxlint` (the current `npm create vite`
  template's default linter, in place of eslint) — matches `design.md` §1's naming, using
  each tool's current major version rather than pinning to whatever was current when
  `design.md` was written.
- Four views in one SPA (`App.tsx` tab nav, no router — in-scope surface is small enough that
  `design.md` §5's "positions, P&L, strategy/deployment status, alerts" list maps cleanly
  onto `useState` tab state): **Strategies** (`GET /strategies`, each row expandable into its
  `GET /strategies/{id}/metrics` P&L and `GET /strategies/{id}/positions`), **Positions**
  (`GET /positions`, the strategy-vs-broker reconciliation view `design.md` §3.7 names),
  **Orders** (`GET /orders`, `strategy_id`/`status` filters, nested fills), **Alerts**
  (`GET /risk/events` — the only queryable alert/event data the read-only API exposes;
  `alerting/`'s `AlertSink`s are a separate publish-side mechanism this WP never reads from).
  No write path anywhere, consuming WP16's 6 routes exactly, nothing beyond them.
- `types.ts`/`api.ts` mirror `routes.py`'s `*Out` pydantic models field-for-field; Decimal
  columns arrive as JSON strings and are typed/displayed as `string`, never parsed to
  `number` for display (no client-side float math on money fields, in spirit of `CLAUDE.md`
  §2's Decimal rule even though it only binds Python modules by name) — `PositionsTable`
  intentionally shows each strategy's position next to the broker row rather than summing
  net quantities client-side for a derived mismatch flag, for the same reason.
  `GET /strategies/{id}/metrics`'s 404 ("no live_evaluation_metrics row yet", per
  `routes.py`) is treated as a legitimate empty state, not a fetch error.
- `usePolling.ts`: a small shared hook (fetch immediately, refetch every 5s) used by every
  view; callers memoize their fetcher with `useCallback(..., [relevantId])` so identity
  change — not an explicit deps array on the hook itself — is what restarts a poll with a
  fresh loading state. No `react-query` or router pulled in for four read-only polled views.
- Dashboard testing picked up here per `design.md` §4: Vitest + React Testing Library,
  mocking `global.fetch`, one file per component — 19 tests across 6 files, each covering
  loading, error, empty, and populated-data states against the exact `*Out` JSON shapes
  WP16's `test_routes.py` seeds. No Playwright/live-backend e2e layer — a scope call
  confirmed with the user, given the dashboard only reads WP16's existing routes (no write
  paths of its own to exercise end-to-end).
- Dev-to-API wiring is a Vite dev-server proxy (`vite.config.ts`: `/api` →
  `http://localhost:8000`, prefix stripped) — `quant_monitoring.api.main` (WP16, frozen) was
  not touched; no CORS middleware was added there.
- **Verification**: `npm run lint` (oxlint) clean; `npm run test -- --run` — 19/19 passed;
  `npm run build` (`tsc -b && vite build`) clean, production bundle built. Manual smoke
  check: brought up `docker compose up -d postgres`, applied migrations, ran the real
  installed `quant-api` console script and `npm run dev` side by side, confirmed the dev
  proxy round-trips real API responses (empty-state and seeded-row cases, verified via
  `curl` through `localhost:5173/api/...`) — seeded rows were removed from the dev `quant`
  database afterward, both server processes stopped. Workspace-wide regression (no Python
  files were touched by this WP, confirmed unaffected): `ruff check .` clean; `mypy quant`
  (strict) clean, 45 source files; `pytest` — **211 passed**, same count as WP16's last
  recorded run.
- No `main` changes landed between branching and merging this WP (`main` was still at
  `5142aaf`, the WP16-completion commit, throughout) — merged via fast-forward, no rebase
  needed. Both CI jobs (`test`, new `web`) expected green on `main`; `web` job added via this
  same PR so it runs on its own first push.
- **Unblocks**: **WP19** (live deployment) — its last remaining blocker was WP17; all six of
  WP13/WP14/WP15/WP16/WP17/WP18 are now `COMPLETE`, so WP19 is `READY`. **WP20** (scale-out)
  still also needs WP19, so it stays `BLOCKED` on that alone.

**WP19** (branch `wp19-live-deployment`, merged to `main`) — `COMPLETE`, 2026-12-19:
- Added `quant/execution/src/quant_execution/live.py` and
  `quant/execution/tests/test_live.py` only, plus an append-only import/export addition to
  `quant/execution/src/quant_execution/__init__.py` (`LiveApprovalError`/`approve_live`/
  `check_live_approval`/`build_live_loop`, same pattern WP8/WP11/WP14 already established)
  and `quant/execution/pyproject.toml` gaining `click>=8.1` as a dependency plus a
  `[project.scripts] quant-live = "quant_execution.live:main"` entry (and the resulting
  `uv.lock` update) — the cross-cutting files this WP's dependency change actually touches,
  per `CLAUDE.md` §1. No other module's files touched; `broker.py`/`order_engine.py`/
  `loop.py`/`brokers/ibkr.py`/`ledger.py`/`engine.py` are all consumed exactly as `design.md`
  §3 froze them, same "doesn't modify any of them" bar WP11 already set for itself.
- **Design gaps, confirmed with the user before implementation** (`design.md` §1's file tree
  never lists a module for this WP at all — same situation WP7/WP9/WP10/WP12/WP18 were
  already in):
  1. **No real IBKR account/credentials exist in this environment.** This WP's deliverable
     is the approval-gating mechanism and a live-engine entrypoint that assembles
     `IBKRBroker` + `OrchestrationLoop` with conservative `Risk` limits, proven entirely
     against a fake IB client (the same `IBKRConfig.ib_factory` injection point WP13/WP15
     already use) — it never attempts a real Gateway connection. It also does not start a
     real-time tick stream: no live/real-time tick source exists anywhere in this codebase
     yet (`data/ingestion.py` is CSV-based, `data/replay.py` reads historical ticks), and
     `design.md` scopes no such module here — building one would have been scope creep
     beyond "small live deployment". Actually running this against a live account, with a
     real feed, is left to the user, later, with real credentials.
  2. **Module placement**: `quant_execution/live.py` — not a new top-level module, because
     plan.md's "orchestration loop lives in `execution/`" convention already makes
     `execution/` the natural owner of a live-engine entrypoint. First CLI in this module,
     same "own standalone console script" precedent `quant_monitoring.cli`/`quant_risk.control`
     already established for their own first CLIs, not a unified `quant` dispatcher.
  3. **Strategy-id -> source-file resolution**: no strategy registry module exists yet (WP3/
     WP4's own `PROGRESS.md` entries already flagged this gap). Resolved with a small
     hardcoded `STRATEGY_FILE_MAP: dict[str, Path]` (today: one entry, `"MA_VOL_V1" ->
     .../quant_strategy/ma_vol.py`) — the minimal addition, same precedent as WP1's
     `seed_default_instruments`/WP9's `create_ledger`. Keyed by `Strategy.id` (the same
     identifier already used as `TargetPosition.strategy_id` and the `strategies.id` primary
     key), not a filename-derived key, so one id names "this strategy" consistently
     everywhere it already appears.
  4. **Conservative `Risk` defaults**: small, soft-coded (ordinary overridable module
     constants / CLI-option defaults, never immutable) numbers — `DEFAULT_MAX_GROSS_
     EXPOSURE_GBP = Decimal("1000")`, `DEFAULT_MAX_DRAWDOWN_PCT = Decimal("0.05")` (5%) — the
     user's own explicitly confirmed choice. Both are ordinary constructor config to `Risk`
     already (per `engine.py`, not part of its frozen interface), overridable via
     `build_live_loop`'s keyword args or `quant-live run`'s `--max-gross-exposure-gbp`/
     `--max-drawdown-pct` flags/envvars.
- `live.py`: `approve_live(conn, strategy_id, *, git_is_clean=_git_is_clean, current_git_sha=
  _current_git_sha)` — refuses (`LiveApprovalError`) unless `strategy_id` resolves via
  `STRATEGY_FILE_MAP` and the git working tree is clean (plan.md line 51: real `git status
  --porcelain`/`git rev-parse HEAD` subprocess calls by default), otherwise hashes the mapped
  file (`sha256:<hex>`, matching `live_algos.env.example`'s documented format) and writes
  `approved_hash`/`git_sha` onto the strategy's row. `check_live_approval(conn, strategy_id,
  approved_ids, *, current_git_sha=...)` is the "mismatch = refuse to start" gate (plan.md
  line 52): raises unless `strategy_id` is in `approved_ids` (the CLI's
  `LIVE_APPROVED_STRATEGY_IDS` allow-list), the mapped file's current hash matches
  `approved_hash`, and the running code's current git sha matches the stored `git_sha`.
  Both `git_is_clean`/`current_git_sha` are injectable (same constructor-injection precedent
  `IBKRConfig.ib_factory` already established), so tests never touch this session's real git
  state. `build_live_loop(conn, strategy, *, ibkr_config, max_gross_exposure_gbp=...,
  max_drawdown_pct=..., approved_ids=None, current_git_sha=...)` calls `check_live_approval`
  first (when `approved_ids` is given) and raises **before constructing anything** — no
  `IBKRBroker`/broker connection attempt at all — on a failed gate; otherwise assembles
  `IBKRBroker(ibkr_config)` + `Portfolio(conn)` + `Risk(conn, max_gross_exposure_gbp,
  max_drawdown_pct)` + `OrderEngine(broker)` into a real `OrchestrationLoop`, default
  `portfolio_first` precedence per §3.3.
- CLI (`click.group`, same shape `quant_risk.control`'s already uses): `quant-live approve
  <strategy-id> --database-url` and `quant-live run <strategy-id> --database-url
  --ibkr-host --ibkr-port --ibkr-client-id --max-gross-exposure-gbp --max-drawdown-pct`.
  `run` reads `LIVE_APPROVED_STRATEGY_IDS` from the environment (comma-split, per
  `live_algos.env.example`), builds the one registered `Strategy` for `strategy-id` (today:
  `MAVolStrategy` — a small local `id -> Strategy` constructor map, same minimal-addition
  precedent as `STRATEGY_FILE_MAP`), calls `build_live_loop`, and reports that approval
  passed and the loop is assembled — it does not feed the loop a live tick stream, per
  design gap 1 above.
- `test_live.py`: against the real `pg_conn` transactional fixture (seeding real
  `strategies`/`instruments`/`broker_symbol_map` rows), same justification WP9/WP10/WP11/
  WP13/WP14 used. Covers: `approve_live` on a clean (stubbed) tree writes the real file's
  hash + the stubbed git sha; raises on a dirty (stubbed) tree with no row change; raises for
  an unmapped strategy_id. `check_live_approval` passes when hash/sha/allow-list all match;
  raises on each of the three independently (not in the allow-list; `approved_hash` seeded to
  a wrong value, simulating the file having changed since approval; a stubbed current git sha
  that doesn't match the stored one). `build_live_loop` raises before constructing the broker
  at all on an approval failure (asserted via a local `AutoFillFakeIB.placed == []` — no
  `IBKRBroker`/fake-client interaction happened); and, with approval passing, assembles a
  real `OrchestrationLoop` wired to a real `IBKRBroker` against a local `AutoFillFakeIB` (an
  `IBClient` double that fires a full synchronous fill on `placeOrder`, the same "fake
  transport" principle `execution/tests/brokers/test_ibkr.py` already established — no real
  Gateway connection), whose `.run([tick])` call is asserted to produce the expected filled
  `ExecutionResult` through the real `Portfolio`/`Risk` gates — proving the assembly by
  running it, not by inspection, the same bar WP11/WP15 already set. That one test
  deliberately passes a large `max_gross_exposure_gbp` (not the small conservative
  `DEFAULT_*`) so the exposure cap itself doesn't clamp the proof-of-wiring request — `Risk`'s
  own clamping behaviour is already covered by `quant_risk/tests/test_engine.py`, not
  re-tested here. A small dedicated test also pins the two `DEFAULT_*` constants' actual
  values, so a future accidental change to "conservative" is caught.
- **No manual "run it against a real broker" step** — explicitly out of scope per the design
  gap above, confirmed with the user before implementation. A manual sanity check against the
  real dev Postgres (seeding/cleaning up a `strategies` row to exercise the real
  `quant-live approve` console script, the same pattern WP12/WP16/WP17/WP18 used for their
  own first CLI/API) was attempted but the cleanup `DELETE` was blocked by this session's
  auto-mode safety classifier (a destructive action against a shared database) — not
  repeated, since the automated `pg_conn`-fixture suite above already exercises the exact
  same code paths end-to-end with guaranteed rollback, and the approved plan's own
  verification section didn't require a real-broker manual step.
- `uv sync --all-packages`: clean, 46 source files picked up by mypy afterward (via `py -3.13
  -m uv`, the established `uv`-not-on-`PATH` workaround every prior WP this session noted).
  `ruff check .`: one import-order finding in the new test file, fixed via `ruff check --fix`;
  clean after. `mypy quant` (strict): clean, 46 source files. `uv run pytest`: **221 passed,
  0 skipped** (the shared Postgres container from a concurrent/prior session —
  `quit-postgres-1` — was up and migrated) — 10 of the 221 are this WP's new tests (211
  baseline carried over from WP17's last recorded run, unchanged).
- `main` had not moved since the worktree was branched (`c89a84d`, verified via `git
  merge-base`), so no rebase was needed before merging; merged via fast-forward. Full
  verification (sync, ruff, mypy, pytest) re-run on `main` after the merge.
- **Unblocks**: **WP20** (scale-out) — its other dependency, WP17, was already `COMPLETE`,
  so it's now `READY`.

**WP20** (branch `wp20-scale-out`, merged to `main`) — `COMPLETE`, 2026-12-19:
- Added `quant/monitoring/src/quant_monitoring/alerting/{console,slack,discord}.py` and
  `quant/monitoring/tests/alerting/{test_alert_registry,test_console,test_slack,
  test_discord}.py` (new; `console.py`/`slack.py`/`discord.py` were already named, empty
  placeholders in `design.md` §1's tree). `quant/monitoring/pyproject.toml` gained `httpx>=0.27`
  as a direct dependency (and the resulting `uv.lock` update) — the cross-cutting file this
  WP's dependency change touches, per `CLAUDE.md` §1. `.env.example` gained
  `SLACK_WEBHOOK_URL`/`DISCORD_WEBHOOK_URL` placeholders, mirroring WP13's `IBKR_HOST` pattern.
  No other `quant_monitoring` file touched — `cli.py`, `live_eval.py`, `api/`, `web/` all
  untouched.
- **Finding before implementation, confirmed with the user**: `design.md` §5's WP20 row reads
  as if it's just adding one more file to an *existing* `alerting/` registry ("structurally
  just new files in the existing registries"), but that registry never existed —
  `quant_monitoring/src/quant_monitoring/alerting/__init__.py` was still empty; every prior
  Phase-4 WP (WP12/16/17/18/19) explicitly listed it as untouched. No other WP's `PROGRESS.md`
  row claims it. So this WP builds the foundation itself, straight from the frozen signature
  in `design.md` §3.5 — not a reinterpretation, since that signature was already fully spelled
  out and unbuilt, just the first WP to actually implement it.
- **Scope, confirmed with the user before implementation**: `design.md` §5's WP20 row also
  says "more brokers"/"more strategies," but neither `plan.md` nor `design.md` names a second
  broker or strategy anywhere, and `plan.md` line 232 says Phase 5 is "not broken into tasks
  yet — revisit once Phase 4 is live." The user chose not to invent a demo broker/strategy for
  this WP (`CLAUDE.md` §2's "no speculative abstraction" bar) — WP20's actual scope is the
  alerting sinks (`ConsoleSink`/`SlackSink`/`DiscordSink`, all named explicitly in `plan.md`
  lines 133/232/285) plus "more instruments" (also named explicitly).
- `alerting/__init__.py`: `AlertEvent` (frozen dataclass: `severity`, `source`, `message`,
  `occurred_at`) and `AlertSink(ABC)` (`send(event) -> None`) match `design.md` §3.5 verbatim;
  `ALERT_SINK_REGISTRY`/`get_alert_sink(name, config)` mirror
  `quant_execution.brokers`'s `BROKER_REGISTRY`/`get_broker` shape exactly, same registry
  pattern `design.md` §1 names for both packages. `AlertEvent`/`AlertSink` are defined before
  the `console.py`/`slack.py`/`discord.py` imports within the same file specifically so those
  submodules' own `from quant_monitoring.alerting import AlertEvent, AlertSink` resolve against
  the already-populated partial module — a standard, working Python pattern for a package
  `__init__.py` that both defines a base and registers its own submodules, verified by the
  full test suite actually passing (not just by inspection).
- `console.py`: `ConsoleSink` (Phase 4, visual-only per `plan.md` decision 9) — formats and
  prints one line per event; `stream: TextIO = sys.stdout` is injectable, the same "injectable,
  defaults to the real thing" shape `PaperBroker`'s `PriceModel`/`IBKRBroker`'s `ib_factory`
  already use, so tests assert against an `io.StringIO()` instead of real stdout.
- `slack.py`/`discord.py`: `SlackSink`/`DiscordSink` (Phase 5, webhook-based) — constructor
  takes `webhook_url: str` + an injectable `client: httpx.Client | None = None` (defaults to a
  real one); `send` POSTs `{"text": ...}` (Slack) / `{"content": ...}` (Discord) and calls
  `response.raise_for_status()`. Tests drive `send` against `httpx.MockTransport` — a fake
  transport, no real network call, same precedent as WP13/WP15's fake-`ib_async`-transport
  testing — asserting both the request payload shape and that a non-2xx response raises.
- **More instruments** (`quant/data/src/quant_data/registry.py`'s `DEFAULT_INSTRUMENTS`,
  the one file this WP touches outside `quant_monitoring/`): appended `GBP/USD` (FX) and
  `ETH/USDT` (crypto) as two more tuple entries — a data-only addition, no signature change,
  per `design.md` §1's "a new instrument is a new row in `instruments`... none of it requires
  touching Portfolio/Risk/the loop." One new test added to the existing
  `quant/data/tests/test_registry.py` asserting both round-trip through
  `seed_default_instruments`.
- `AlertEvent` is constructed directly in tests, not added to `common/testing.py` — it's not
  a `design.md` §2.1 type, same precedent WP6 (`Metrics`) and WP9 (`StrategyLedger`) already
  set for their own non-`common/` output types.
- **Pytest basename collision found and fixed**: the new alerting registry test was first
  named `test_registry.py`, which collided with the pre-existing
  `quant/data/tests/test_registry.py` under pytest's default (no-`__init__.py`) import mode —
  same category of collision WP5 already hit and fixed for `test_backtester.py`. Renamed to
  `test_alert_registry.py` before this WP's first clean `pytest` run; not a one-off, since any
  future `tests/<package>/test_registry.py` anywhere in the tree will hit the same thing.
- `docker compose up -d postgres` hit the same already-allocated-port situation prior WPs
  noted (`quit-postgres-1`, a long-running shared container, already up and migrated) —
  removed this worktree's own unstarted `postgres` service container and pointed
  `DATABASE_URL`/`TEST_DATABASE_URL` at that shared instance instead; `alembic upgrade head`
  against both was a no-op (already at head). `uv sync --all-packages`: clean, `httpx`
  resolved as a direct `quant-monitoring` dependency (via `py -3.13 -m uv`, the established
  `uv`-not-on-`PATH` workaround every prior WP this session noted). `ruff check .`: one
  import-order finding in the new `test_alert_registry.py`, fixed via `ruff check --fix`;
  clean after. `mypy quant` (strict): clean, 49 source files. `uv run pytest`: **231 passed,
  0 skipped** (the shared Postgres container was up and migrated) — 10 of the 231 are this
  WP's new tests (221 baseline carried over from WP19's last recorded run, unchanged).
- `main` had not moved since the worktree was branched (`3947959`, verified via `git
  merge-base`), so no rebase was needed before merging; merged via fast-forward. Full
  verification (sync, ruff, mypy, pytest) re-run on `main` after the merge.
- **Unblocks**: nothing — `design.md` §6's dependency graph has no WP depending on WP20; it's
  the final terminal node. **All 21 work packages are now `COMPLETE`.**

All other WPs not listed above: **NOT STARTED**.
