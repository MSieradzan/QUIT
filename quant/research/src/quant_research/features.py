"""Feature library (design.md §1, plan.md task 2.4): rolling moving average
and rolling volatility, as pure functions over synthetic or real ticks
alike — no persistence, no class, no dependency on `quant_data`, so the
same code runs identically in backtest and live (plan.md's cross-cutting
"feature computation location" note).

`ticks` must be in chronological order (oldest first) — the same order
WP1's `Replay.get_ticks` returns and `Strategy.on_tick`'s `history`
argument will use. Each function windows relative to the *last* tick's
timestamp, i.e. "as of now."

Window length (the "5-minute" / "10-minute" figures from `plan.md`) is a
caller-supplied parameter, not hardcoded here — that choice belongs to
`strategy/ma_vol.py` (WP3).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal

from quant_common.types import Tick


def mid_price(tick: Tick) -> Decimal:
    """`(bid + ask) / 2` — the shared building block for both features
    below."""
    return (tick.bid + tick.ask) / 2


def _ticks_in_window(ticks: Sequence[Tick], window: timedelta) -> list[Tick]:
    if not ticks:
        return []
    cutoff = ticks[-1].timestamp - window
    return [t for t in ticks if t.timestamp >= cutoff]


def rolling_moving_average(ticks: Sequence[Tick], window: timedelta) -> Decimal | None:
    """Mean mid-price of every tick within `window` of the last tick's
    timestamp. `None` if `ticks` is empty, so a caller can distinguish
    "no data yet" from a real value."""
    windowed = _ticks_in_window(ticks, window)
    if not windowed:
        return None
    mids = [mid_price(t) for t in windowed]
    return sum(mids, start=Decimal(0)) / len(mids)


def rolling_volatility(ticks: Sequence[Tick], window: timedelta) -> Decimal | None:
    """Sample standard deviation (ddof=1) of tick-to-tick mid-price returns
    within `window` of the last tick's timestamp. `None` when fewer than
    two returns fall in the window — sample variance is undefined below
    that, same "not enough data" convention as `rolling_moving_average`."""
    windowed = _ticks_in_window(ticks, window)
    mids = [mid_price(t) for t in windowed]
    returns = [(mids[i] - mids[i - 1]) / mids[i - 1] for i in range(1, len(mids))]
    if len(returns) < 2:
        return None
    mean_return = sum(returns, start=Decimal(0)) / len(returns)
    variance = sum(((r - mean_return) ** 2 for r in returns), start=Decimal(0)) / (
        len(returns) - 1
    )
    return variance.sqrt()


__all__ = ["mid_price", "rolling_moving_average", "rolling_volatility"]
