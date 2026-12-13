# QUIT — Project Instructions for Claude Code Agents

This file is permanent project instruction for any Claude Code session working in this
repository, including concurrent agents each working in their own git worktree. Read it
before touching any code.

## 0. Source of truth

- `plan.md` is the locked-in design decision log (phases, tooling, numbered tasks).
- `design.md` is the concretized spec: actual file tree, actual dataclass fields, actual
  table columns, actual method signatures, work packages (WP0-WP21), and the WP dependency
  graph. **`design.md` is authoritative for anything it specifies.** If code and `design.md`
  disagree, the code is wrong, not the doc.
- `PROGRESS.md` is the live execution tracker: status, branch, acceptance criteria per WP.
  Every agent updates it as part of its work — not just at the end.
- Do not redesign, "improve," or re-architect anything `design.md` already decided. If you
  believe a decision in `design.md` or `plan.md` is actually wrong, stop and raise it instead
  of silently diverging — do not implement a different shape and explain it in a comment.
- Treat an **Assumption** flagged in `design.md` as current working design unless the user
  has explicitly overridden it in conversation. Don't re-litigate it inside a WP.

## 1. Scope discipline — the rule that makes parallel agents safe

**An agent implements exactly its assigned work package (WP\<n\>) and nothing outside it.**

This is not a style preference — it is what makes it safe to run up to three agents
concurrently in separate worktrees without them clobbering each other:

- Touch only the files `design.md` §1 places under your WP's module(s), plus the specific
  cross-cutting files `PROGRESS.md` names for your WP (e.g. a migration file, an entry in a
  registry `__init__.py`).
- If your WP needs an interface another WP owns and that WP isn't `COMPLETE` yet, **build
  against the frozen interface in `design.md` §3, with a local fake/stub** — do not go
  implement the other package to unblock yourself, and do not change its interface to suit
  you. If the frozen interface is genuinely insufficient, stop and raise it; don't quietly
  patch around it.
- Never edit another WP's files to "fix something you noticed while you were in there."
  File it (as a note in your PR description or a `PROGRESS.md` blocker entry) instead.
- Registries (`execution/.../brokers/__init__.py`, `monitoring/.../alerting/__init__.py`)
  are append-only from an agent's point of view: add your file, add your one line to the
  registry dict. Don't restructure the registry itself.
- `common/` types (§2.1) are frozen once WP0 ships. Any WP that thinks it needs a field
  added to a shared dataclass stops and raises it — it is never done unilaterally inside
  another WP's branch, since every other package codes against those exact fields.

## 2. Engineering standards

- Python 3.12+, `uv` workspace (`quant/*`), one `pyproject.toml` per module — see `design.md`
  §1 for the exact tree. New files go exactly where §1 puts them.
- SQLAlchemy **Core**, not the ORM. Alembic for all schema changes — never hand-edit a table
  outside a migration.
- `Decimal` for every money/quantity field. Never `float` in `common/`, `portfolio/`,
  `risk/`, `execution/`, or the Postgres schema. A `float` cast, if ever needed, happens only
  at a numeric-library boundary (e.g. handing data to `vectorbt`), never inside `common/`.
- All timestamps UTC, timezone-aware `datetime`.
- One `Strategy` ABC (§3.1), one `Broker` ABC (§3.2), used unmodified across backtest, paper
  trading, and live. A concrete implementation never grows public surface beyond what the
  ABC defines — IBKR-specific quirks stay internal to `brokers/ibkr.py` (§3.9).
- `ruff check` and `mypy` clean before any PR is opened. `common/` is checked under strict
  mypy from the start (per `design.md` §4); don't loosen it to make a WP pass faster.
- No speculative abstraction, no feature flags, no "just in case" parameters. Build exactly
  the interface `design.md` §3 specifies — not a more general version of it.
- Default to no comments. Only write one where `design.md` itself does (a non-obvious why),
  and keep docstrings to what `design.md`'s signatures already show.

## 3. Testing and verification requirements

Per `design.md` §4:

- Every module's `tests/` mirrors its `src/` layout.
- Use `common/src/quant_common/testing.py` factory helpers in tests instead of constructing
  dataclasses by hand — add to that file (via WP0, or a clearly-flagged small addition) rather
  than duplicating a local factory.
- `backtest/event/tests/test_no_lookahead.py`'s hypothesis property test must pass against
  every concrete `Strategy` subclass — a new strategy is not done until it passes this test.
- DB tests use the `pg_conn` transactional fixture against `quant_test`, never the dev DB.
- MLflow tests point at a `tmp_path` file:// tracking URI, never the real local server.
- Before marking a WP `IN_REVIEW` in `PROGRESS.md`:
  1. `uv sync --all-packages`
  2. `ruff check .`
  3. `mypy` (workspace root config)
  4. `uv run pytest` (full suite, or at minimum your module's `tests/` plus anything that
     imports from it)
  5. All four must pass locally before you open a PR — CI re-runs the same four and is not
     a substitute for running them yourself first.
- A WP is not `COMPLETE` until its `design.md`-derived acceptance criteria in `PROGRESS.md`
  are checked off and its tests pass in CI on the integration branch, not just on your
  worktree branch.

## 4. Git worktree and integration rules

Concurrent agents work in separate worktrees off the same repo so they never share a working
directory, but they do share one history.

- One worktree, one branch, one WP: branch name `wp<n>-<short-slug>` (e.g. `wp6-evaluation-metrics`),
  created off the latest `main`. `PROGRESS.md` records the branch per WP.
- Create a worktree with `git worktree add ../quit-wp<n> -b wp<n>-<short-slug> main` (sibling
  directory, not nested inside another worktree).
- Before starting, `git pull` on `main` in the primary checkout so new worktrees branch from
  the current integration state.
- Rebase onto `main` (don't merge `main` into your branch) before opening a PR, so history
  stays linear and conflicts surface early against the real latest state.
- Never force-push a shared branch. Never rewrite history on `main`.
- A PR merges only after: tests pass in CI, scope is confined to the assigned WP (reviewer
  checks the diff touches only the expected files), and `PROGRESS.md` is updated in the same
  PR (status → `COMPLETE`, acceptance criteria checked).
- Merge order follows the dependency graph in `design.md` §6 / `PROGRESS.md` — don't merge a
  downstream WP's branch while an upstream dependency it actually needs (not just interface,
  but behavior it calls in tests) is still mid-flight on `main`.
- When your WP is done, remove your worktree (`git worktree remove`) rather than leaving it
  stale; don't delete another agent's worktree.
- If two WPs' branches conflict only in a registry `__init__.py` (expected — see §1), resolve
  by keeping both added lines; that file conflicting is normal, the rest of the diff
  conflicting is a sign scope leaked.

## 5. Before you start a WP

1. Read the WP's row in `design.md` §5 and every `design.md` section it cites (§1-§4 as
   relevant).
2. Read `PROGRESS.md` for your WP's current status, branch name, and listed blockers.
3. Confirm every WP listed as a dependency is at least interface-frozen (check
   `PROGRESS.md` — `READY` or later, not `BLOCKED`). If not, stop and say so rather than
   guessing at the interface.
4. Create your worktree/branch, do the work, update `PROGRESS.md` as you go (not only at
   the end), run the full verification sequence in §3, then open a PR.
