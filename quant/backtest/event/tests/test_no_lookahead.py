"""Hypothesis no-lookahead property test (design.md §4): for every concrete
`Strategy` subclass, the decision at tick T must be a pure function of
ticks[0..T] — mutating any tick strictly after T must never change it.
Run against every registered concrete `Strategy` subclass, not just
`MAVolStrategy`, so it stays a general safety net as strategies are added
(`STRATEGIES_UNDER_TEST` below is where a new one gets listed).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from quant_common.types import TargetPosition, Tick
from quant_strategy.base import Strategy
from quant_strategy.ma_vol import MAVolStrategy

STRATEGIES_UNDER_TEST: list[type[Strategy]] = [MAVolStrategy]

_SPREAD = Decimal("0.00020")
_BASE_TIME = datetime(2026, 1, 1, tzinfo=UTC)


@st.composite
def _tick_sequences(draw: st.DrawFn) -> list[Tick]:
    n = draw(st.integers(min_value=3, max_value=30))
    mids = draw(
        st.lists(
            st.decimals(
                min_value=Decimal("0.5"), max_value=Decimal("2.0"), places=5, allow_nan=False
            ),
            min_size=n,
            max_size=n,
        )
    )
    return [
        Tick(
            instrument_id="EUR/USD",
            timestamp=_BASE_TIME + timedelta(minutes=i),
            bid=mid - _SPREAD / 2,
            ask=mid + _SPREAD / 2,
        )
        for i, mid in enumerate(mids)
    ]


def _replay_decisions(strategy: Strategy, ticks: Sequence[Tick]) -> list[TargetPosition | None]:
    """Mirrors `run_backtest`'s own history-building contract exactly:
    `history` is every tick strictly before the current one."""
    history: list[Tick] = []
    decisions: list[TargetPosition | None] = []
    for tick in ticks:
        decisions.append(strategy.on_tick(tick, history))
        history.append(tick)
    return decisions


@pytest.mark.parametrize("strategy_cls", STRATEGIES_UNDER_TEST)
@settings(deadline=None)
@given(ticks=_tick_sequences(), data=st.data())
def test_decision_at_t_unaffected_by_ticks_after_t(
    strategy_cls: type[Strategy], ticks: list[Tick], data: st.DataObject
) -> None:
    cutoff = data.draw(st.integers(min_value=1, max_value=len(ticks) - 2))
    tail_len = len(ticks) - cutoff - 1
    offsets = data.draw(
        st.lists(
            st.decimals(
                min_value=Decimal("-0.3"), max_value=Decimal("0.3"), places=5, allow_nan=False
            ),
            min_size=tail_len,
            max_size=tail_len,
        )
    )

    mutated = list(ticks)
    for i, offset in zip(range(cutoff + 1, len(ticks)), offsets, strict=True):
        original = ticks[i]
        mutated[i] = replace(original, bid=original.bid + offset, ask=original.ask + offset)

    decisions_original = _replay_decisions(strategy_cls(), ticks)
    decisions_mutated = _replay_decisions(strategy_cls(), mutated)

    assert decisions_original[cutoff] == decisions_mutated[cutoff]
