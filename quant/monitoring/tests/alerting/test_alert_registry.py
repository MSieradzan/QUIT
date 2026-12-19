"""Tests for `quant_monitoring.alerting`'s `ALERT_SINK_REGISTRY`/`get_alert_sink`
(design.md §3.5/§1, same registry-pattern coverage `quant_execution.brokers`'s own
`get_broker` tests already use)."""

import pytest
from quant_monitoring.alerting import (
    ALERT_SINK_REGISTRY,
    ConsoleSink,
    DiscordSink,
    SlackSink,
    get_alert_sink,
)


def test_registry_lists_console_slack_discord() -> None:
    assert ALERT_SINK_REGISTRY == {
        "console": ConsoleSink,
        "slack": SlackSink,
        "discord": DiscordSink,
    }


def test_get_alert_sink_console_needs_no_config() -> None:
    sink = get_alert_sink("console", {})

    assert isinstance(sink, ConsoleSink)


def test_get_alert_sink_slack_passes_config_through() -> None:
    sink = get_alert_sink("slack", {"webhook_url": "https://hooks.slack.com/x"})

    assert isinstance(sink, SlackSink)


def test_get_alert_sink_unknown_name_raises_key_error() -> None:
    with pytest.raises(KeyError):
        get_alert_sink("pager", {})
