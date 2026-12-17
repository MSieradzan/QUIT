"""Evaluation metrics (design.md §3.4, plan.md decision 5): pure functions over a
trade/return history, no shared state, no class — importable by both the backtest
pipeline (results -> MLflow) and the live pipeline (results -> `live_evaluation_metrics`).

`Metrics`/`MonteCarloResult` are the two output dataclasses design.md §3.4 names as
return types without giving fields for — nailed down here (see PROGRESS.md's WP6 note)
so WP21 can build against a frozen shape:

- `Metrics` mirrors design.md §2.2's `live_evaluation_metrics` columns (`pnl`, `sharpe`,
  `sortino`, `max_drawdown`, `win_rate`) plus `markouts` for that table's open-ended
  `metrics` jsonb catch-all, so one `Metrics` instance maps 1:1 onto a row.
- `MonteCarloResult` is a distribution summary (mean/median/5th-95th percentile) plus the
  raw per-run outcomes, shared by both `monte_carlo_bootstrap` and `monte_carlo_block` so
  "agreement across both" (plan.md decision 5) is a comparison of two instances.

**Flagged assumption — `win_rate`/`markouts`/`cost_stress` and `Sequence[Fill]`:** `Fill`
(design.md §2.1) carries no `Side` and no post-trade market price, so a single `Fill`
can't say whether it was a "win" or what the market did afterward. Resolved (user-
confirmed) by pairing fills into round-trips: sort `trades` by `fill_time`, pair
`(trades[0], trades[1]), (trades[2], trades[3]), ...` as (entry, exit); a trailing
unpaired fill is dropped. `win_rate` and `cost_stress` use this pairing; `markouts` stays
per-fill, using later fills in the same sorted sequence as the only available proxy for
"the market price some horizon later" (no replay/tick data is passed into this module).
`cost_stress` additionally assumes a flat per-round-trip transaction cost rate
(`_ASSUMED_COST_RATE`, 1bp of notional) to stress, since neither `Fill` nor `Order` carries
an actual cost figure.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

import numpy as np
from quant_common.types import Fill

_ASSUMED_COST_RATE = Decimal("0.0001")  # 1bp of notional per round-trip (flagged assumption)


@dataclass(frozen=True)
class Metrics:
    pnl: Decimal
    sharpe: float
    sortino: float
    max_drawdown: Decimal
    win_rate: float
    markouts: dict[timedelta, Decimal] | None = None


@dataclass(frozen=True)
class MonteCarloResult:
    mean: Decimal
    median: Decimal
    percentile_5: Decimal
    percentile_95: Decimal
    runs: list[Decimal]


def _to_float_array(values: Sequence[Decimal]) -> np.ndarray:
    return np.array([float(v) for v in values], dtype=np.float64)


def sharpe(returns: Sequence[Decimal]) -> float:
    if len(returns) < 2:
        return 0.0
    arr = _to_float_array(returns)
    std = float(np.std(arr, ddof=1))
    if std == 0.0:
        return 0.0
    return float(np.mean(arr)) / std


def sortino(returns: Sequence[Decimal]) -> float:
    if len(returns) < 2:
        return 0.0
    arr = _to_float_array(returns)
    downside = arr[arr < 0]
    if len(downside) < 2:
        return 0.0
    downside_dev = float(np.std(downside, ddof=1))
    if downside_dev == 0.0:
        return 0.0
    return float(np.mean(arr)) / downside_dev


def max_drawdown(equity_curve: Sequence[Decimal]) -> Decimal:
    if not equity_curve:
        return Decimal(0)
    peak = equity_curve[0]
    worst = Decimal(0)
    for value in equity_curve:
        if value > peak:
            peak = value
        drawdown = peak - value
        if drawdown > worst:
            worst = drawdown
    return worst


def _round_trips(trades: Sequence[Fill]) -> list[tuple[Fill, Fill]]:
    ordered = sorted(trades, key=lambda f: f.fill_time)
    pairs: list[tuple[Fill, Fill]] = []
    for i in range(0, len(ordered) - 1, 2):
        pairs.append((ordered[i], ordered[i + 1]))
    return pairs


def win_rate(trades: Sequence[Fill]) -> float:
    pairs = _round_trips(trades)
    if not pairs:
        return 0.0
    wins = sum(1 for entry, exit_ in pairs if exit_.price > entry.price)
    return wins / len(pairs)


def markouts(trades: Sequence[Fill], horizons: Sequence[timedelta]) -> dict[timedelta, Decimal]:
    ordered = sorted(trades, key=lambda f: f.fill_time)
    result: dict[timedelta, Decimal] = {}
    for horizon in horizons:
        contributions: list[Decimal] = []
        for i, f in enumerate(ordered):
            target_time = f.fill_time + horizon
            for g in ordered[i + 1 :]:
                if g.fill_time >= target_time:
                    contributions.append(g.price - f.price)
                    break
        if contributions:
            result[horizon] = sum(contributions, Decimal(0)) / len(contributions)
        else:
            result[horizon] = Decimal(0)
    return result


def cost_stress(trades: Sequence[Fill], multipliers: Sequence[float]) -> dict[float, Metrics]:
    pairs = _round_trips(trades)
    result: dict[float, Metrics] = {}
    for multiplier in multipliers:
        net_pnls: list[Decimal] = []
        fractional_returns: list[Decimal] = []
        for entry, exit_ in pairs:
            notional = entry.qty * entry.price
            gross_pnl = (exit_.price - entry.price) * entry.qty
            cost = _ASSUMED_COST_RATE * Decimal(str(multiplier)) * notional
            net_pnl = gross_pnl - cost
            net_pnls.append(net_pnl)
            fractional_returns.append(net_pnl / notional if notional != 0 else Decimal(0))

        if net_pnls:
            total_pnl = sum(net_pnls, Decimal(0))
            equity_curve: list[Decimal] = []
            running = Decimal(0)
            for pnl in net_pnls:
                running += pnl
                equity_curve.append(running)
            stressed_win_rate = sum(1 for pnl in net_pnls if pnl > 0) / len(net_pnls)
        else:
            total_pnl = Decimal(0)
            equity_curve = []
            stressed_win_rate = 0.0

        result[multiplier] = Metrics(
            pnl=total_pnl,
            sharpe=sharpe(fractional_returns),
            sortino=sortino(fractional_returns),
            max_drawdown=max_drawdown(equity_curve),
            win_rate=stressed_win_rate,
            markouts=None,
        )
    return result


def _summarize_runs(runs: list[Decimal]) -> MonteCarloResult:
    arr = _to_float_array(runs)
    return MonteCarloResult(
        mean=Decimal(str(float(np.mean(arr)))),
        median=Decimal(str(float(np.median(arr)))),
        percentile_5=Decimal(str(float(np.percentile(arr, 5)))),
        percentile_95=Decimal(str(float(np.percentile(arr, 95)))),
        runs=runs,
    )


def monte_carlo_bootstrap(returns: Sequence[Decimal], n_runs: int) -> MonteCarloResult:
    if not returns or n_runs <= 0:
        return MonteCarloResult(
            mean=Decimal(0),
            median=Decimal(0),
            percentile_5=Decimal(0),
            percentile_95=Decimal(0),
            runs=[],
        )
    rng = np.random.default_rng()
    arr = _to_float_array(returns)
    n = len(arr)
    runs: list[Decimal] = []
    for _ in range(n_runs):
        sample = rng.choice(arr, size=n, replace=True)
        runs.append(Decimal(str(float(np.sum(sample)))))
    return _summarize_runs(runs)


def monte_carlo_block(returns: Sequence[Decimal], block_size: int, n_runs: int) -> MonteCarloResult:
    if not returns or n_runs <= 0 or block_size <= 0:
        return MonteCarloResult(
            mean=Decimal(0),
            median=Decimal(0),
            percentile_5=Decimal(0),
            percentile_95=Decimal(0),
            runs=[],
        )
    rng = np.random.default_rng()
    arr = _to_float_array(returns)
    n = len(arr)
    block_size = min(block_size, n)
    n_blocks = -(-n // block_size)  # ceil division
    max_start = n - block_size
    runs = []
    for _ in range(n_runs):
        chunks = []
        for _ in range(n_blocks):
            start = int(rng.integers(0, max_start + 1)) if max_start > 0 else 0
            chunks.append(arr[start : start + block_size])
        sample = np.concatenate(chunks)[:n]
        runs.append(Decimal(str(float(np.sum(sample)))))
    return _summarize_runs(runs)


__all__ = [
    "Metrics",
    "MonteCarloResult",
    "sharpe",
    "sortino",
    "max_drawdown",
    "win_rate",
    "markouts",
    "cost_stress",
    "monte_carlo_bootstrap",
    "monte_carlo_block",
]
