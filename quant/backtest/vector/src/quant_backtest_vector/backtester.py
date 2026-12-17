"""Vector backtester (design.md §1/§5, plan.md decision 4 / task 2.8): a fast,
vectorized re-implementation of `MAVolStrategy`'s 5-min/10-min MA-crossover +
volatility-gate rule, for parameter screening only (plan.md's "vector
backtester scope — not universal" note). This is deliberately an
*approximate* second implementation of the same rule logic, not the trusted
path — the event backtester (`quant_backtest_event`, WP4) stays the only
backtester that runs the real `Strategy` class, and any promising screening
result here must still be confirmed there before being trusted.

Built on `vectorbt` (the tooling table's locked-in choice for this module)
for the position/order simulation itself; the equity curve is computed
directly from the same cash/position bookkeeping the event backtester uses
(`run_backtest` in `quant_backtest_event.backtester`), since vectorbt's own
`Portfolio.value()` assumes a finite starting cash pool and this layer
deliberately has none — Portfolio/Risk sizing/feasibility don't exist until
WP9/WP10, same assumption WP4 already makes.

Semantics are intentionally mirrored from `quant_strategy.ma_vol.MAVolStrategy`:
- `prev_fast`/`prev_slow` vs. `curr_fast`/`curr_slow` in `ma_vol.py` are just
  two consecutive points of the same time-windowed rolling-average series, so
  the crossover check here is a shift-by-one comparison of each rolling
  series against itself.
- Time windows use `closed="both"` to approximate `features.py`'s inclusive
  lower bound (`timestamp >= cutoff`) as closely as pandas' own time-rolling
  windowing allows — a screening approximation, not a byte-for-byte match at
  window-boundary ties, per plan.md's own "fast **approximate**
  re-implementation" framing.
- Fill model matches the event backtester exactly: a signal computed from
  ticks `[0..t]` fills at tick `t+1`'s ask (buy) or bid (sell); a signal on
  the final tick has no `t+1` and is dropped (never filled), via the same
  one-tick shift.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

import numpy as np
import pandas as pd
import vectorbt as vbt
from quant_common.types import Tick
from quant_data.replay import Replay
from quant_strategy.ma_vol import MAVolStrategy


@dataclass(frozen=True)
class VectorBacktestResult:
    equity_curve: list[Decimal]  # one mark-to-market entry per tick, starting at 0
    num_trades: int
    final_net_qty: Decimal


def run_vector_backtest(ticks: Sequence[Tick], strategy: MAVolStrategy) -> VectorBacktestResult:
    """Vectorized screener for `strategy`'s MA-crossover + vol-gate rule.
    `ticks` must be in chronological order — the same contract as
    `Replay.get_ticks` and `Strategy.on_tick`'s `history`."""
    if not ticks:
        return VectorBacktestResult(equity_curve=[], num_trades=0, final_net_qty=Decimal(0))

    index = pd.DatetimeIndex([t.timestamp for t in ticks])
    bid = pd.Series([float(t.bid) for t in ticks], index=index)
    ask = pd.Series([float(t.ask) for t in ticks], index=index)
    mid = (bid + ask) / 2

    fast = mid.rolling(strategy.FAST_WINDOW, closed="both").mean()
    slow = mid.rolling(strategy.SLOW_WINDOW, closed="both").mean()
    returns = mid.pct_change()
    vol = returns.rolling(strategy.VOL_WINDOW, closed="both").std(ddof=1)

    prev_fast = fast.shift(1)
    prev_slow = slow.shift(1)
    has_prior = prev_fast.notna() & prev_slow.notna() & fast.notna() & slow.notna() & vol.notna()

    crossed_up = has_prior & (prev_fast <= prev_slow) & (fast > slow)
    crossed_down = has_prior & (prev_fast >= prev_slow) & (fast < slow)
    vol_ok = vol < float(strategy.vol_threshold)

    trade_size = float(strategy.trade_size)
    signal = pd.Series(0.0, index=index)
    signal[crossed_up & vol_ok] = trade_size
    signal[crossed_down & vol_ok] = -trade_size

    # A signal from ticks [0..t] fills at tick t+1 — same fill-timing contract
    # as the event backtester (`run_backtest`); the final tick's signal has no
    # t+1 and is dropped by this shift.
    size_at_fill = signal.shift(1).fillna(0.0)
    size_arr = size_at_fill.to_numpy()
    fill_price = np.where(
        size_arr > 0, ask.to_numpy(), np.where(size_arr < 0, bid.to_numpy(), mid.to_numpy())
    )

    portfolio = vbt.Portfolio.from_orders(
        close=mid,
        size=size_at_fill,
        size_type="Amount",
        direction="Both",
        price=fill_price,
        fees=0.0,
        init_cash=float("inf"),  # unconstrained cash — Portfolio/Risk sizing is WP9/WP10's job
        freq=None,
    )
    num_trades = int(portfolio.orders.count())

    # Cash/equity bookkeeping done directly (not via `portfolio.value()`,
    # which assumes a finite starting cash pool) — the same unconstrained
    # running-cash model the event backtester uses.
    net_qty_series = size_at_fill.cumsum()
    cash_series = (-(size_at_fill * fill_price)).cumsum()
    equity_series = cash_series + net_qty_series * mid

    equity_curve = [Decimal(str(v)) for v in equity_series.to_numpy()]
    final_net_qty = Decimal(str(net_qty_series.iloc[-1]))

    return VectorBacktestResult(
        equity_curve=equity_curve, num_trades=num_trades, final_net_qty=final_net_qty
    )


def run_vector_backtest_from_replay(
    replay: Replay,
    strategy: MAVolStrategy,
    instrument_id: str,
    start: datetime,
    end: datetime,
) -> VectorBacktestResult:
    """Thin wrapper over WP1's frozen `Replay.get_ticks` interface, mirroring
    `quant_backtest_event.backtester.run_backtest_from_replay`'s shape."""
    ticks = replay.get_ticks(instrument_id, start, end)
    return run_vector_backtest(ticks, strategy)


__all__ = ["VectorBacktestResult", "run_vector_backtest", "run_vector_backtest_from_replay"]
