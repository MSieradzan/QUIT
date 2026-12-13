"""Smoke tests for the factory helpers themselves — every factory must
produce a value its own dataclass accepts without overrides."""

from quant_common import testing


def test_every_factory_builds_without_overrides() -> None:
    assert testing.make_instrument() is not None
    assert testing.make_tick() is not None
    assert testing.make_target_position() is not None
    assert testing.make_order() is not None
    assert testing.make_fill() is not None
    assert testing.make_position() is not None
    assert testing.make_execution_result() is not None


def test_fill_order_id_matches_default_order_id() -> None:
    # The default fixtures are wired together (a fill against the default
    # order) so a test can combine them without immediately overriding ids.
    order = testing.make_order()
    fill = testing.make_fill()
    assert fill.order_id == order.order_id
