"""Tests for the `Strategy` ABC (design.md §3.1)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest
from quant_common.testing import make_execution_result, make_target_position, make_tick
from quant_common.types import TargetPosition, Tick
from quant_strategy.base import Strategy


class _NoopStrategy(Strategy):
    id = "NOOP_TEST"
    version = "0.0.1"
    required_lookback = timedelta(minutes=1)

    def on_tick(self, tick: Tick, history: Sequence[Tick]) -> TargetPosition | None:
        return None


def test_strategy_cannot_be_instantiated_directly() -> None:
    with pytest.raises(TypeError):
        Strategy()  # type: ignore[abstract]


def test_on_execution_result_defaults_to_noop() -> None:
    strategy = _NoopStrategy()

    assert strategy.on_execution_result(make_execution_result()) is None


def test_log_decision_emits_json_line_with_order(capsys: pytest.CaptureFixture[str]) -> None:
    strategy = _NoopStrategy()
    tick = make_tick(timestamp=datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC))
    target = make_target_position(timestamp=tick.timestamp)

    strategy.log_decision(tick, target, "test reason")

    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["algo"] == "NOOP_TEST"
    assert payload["algo_version"] == "0.0.1"
    assert payload["reason"] == "test reason"
    assert payload["timestamp"] == tick.timestamp.isoformat()
    assert payload["order"] == "BUY 10000 EUR/USD"


def test_log_decision_emits_none_order_when_no_trade(
    capsys: pytest.CaptureFixture[str],
) -> None:
    strategy = _NoopStrategy()
    tick = make_tick()

    strategy.log_decision(tick, None, "no signal")

    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["reason"] == "no signal"
    assert payload["order"] is None
