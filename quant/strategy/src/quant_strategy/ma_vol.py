"""First concrete strategy (design.md §1, plan.md decisions 2/10 and the
decision-log example at plan.md lines 60-67): a 5-min/10-min moving-average
crossover, gated by a rolling-volatility threshold.

`on_tick` is a pure function of `(tick, history)` — no mutable instance
state feeds the signal. A crossover is detected by comparing the "previous"
moving averages (computed from `history` alone, i.e. every tick strictly
before the current one) against the "current" moving averages (computed
from `history` plus the current tick), rather than by remembering the prior
comparison on `self`. This is what keeps the strategy provable against the
no-lookahead hypothesis test (backtest/event/tests/test_no_lookahead.py,
WP4) regardless of call order.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal
from typing import ClassVar

from quant_common.types import TargetPosition, Tick
from quant_research.features import mid_price, rolling_moving_average, rolling_volatility

from quant_strategy.base import Strategy


class MAVolStrategy(Strategy):
    id: ClassVar[str] = "MA_VOL_V1"
    version: ClassVar[str] = "1.0.0"
    required_lookback: ClassVar[timedelta] = timedelta(minutes=10)

    FAST_WINDOW: ClassVar[timedelta] = timedelta(minutes=5)
    SLOW_WINDOW: ClassVar[timedelta] = timedelta(minutes=10)
    VOL_WINDOW: ClassVar[timedelta] = timedelta(minutes=10)

    def __init__(
        self,
        vol_threshold: Decimal = Decimal("0.0005"),
        trade_size: Decimal = Decimal("10000"),
    ) -> None:
        self.vol_threshold = vol_threshold
        self.trade_size = trade_size

    def on_tick(self, tick: Tick, history: Sequence[Tick]) -> TargetPosition | None:
        prev_fast = rolling_moving_average(history, self.FAST_WINDOW)
        prev_slow = rolling_moving_average(history, self.SLOW_WINDOW)

        window_ticks = [*history, tick]
        curr_fast = rolling_moving_average(window_ticks, self.FAST_WINDOW)
        curr_slow = rolling_moving_average(window_ticks, self.SLOW_WINDOW)
        curr_vol = rolling_volatility(window_ticks, self.VOL_WINDOW)

        target: TargetPosition | None
        if curr_fast is None or curr_slow is None:
            reason = "insufficient history for moving averages"
            target = None
        elif curr_vol is None:
            reason = "insufficient history for volatility"
            target = None
        elif prev_fast is None or prev_slow is None:
            reason = "first MA reading available; no prior state to detect a crossover against"
            target = None
        else:
            crossed_up = prev_fast <= prev_slow and curr_fast > curr_slow
            crossed_down = prev_fast >= prev_slow and curr_fast < curr_slow
            if not (crossed_up or crossed_down):
                reason = "no MA crossover"
                target = None
            elif curr_vol >= self.vol_threshold:
                direction = "upward" if crossed_up else "downward"
                reason = (
                    f"{direction} 5m/10m MA crossover but vol {curr_vol} "
                    f">= threshold {self.vol_threshold}"
                )
                target = None
            else:
                direction = "upward" if crossed_up else "downward"
                signed_size = self.trade_size if crossed_up else -self.trade_size
                # Market-data-only notional estimate: no FX->GBP conversion mechanism
                # exists yet (plan.md line 140), and a strategy has no account-equity
                # knowledge of its own (plan.md lines 78-79).
                equity_value_gbp = abs(signed_size) * mid_price(tick)
                target = TargetPosition(
                    strategy_id=self.id,
                    instrument_id=tick.instrument_id,
                    native_size=signed_size,
                    equity_value_gbp=equity_value_gbp,
                    timestamp=tick.timestamp,
                )
                reason = (
                    f"{direction} 5m/10m MA crossover, vol {curr_vol} "
                    f"below threshold {self.vol_threshold}"
                )

        self.log_decision(tick, target, reason)
        return target


__all__ = ["MAVolStrategy"]
