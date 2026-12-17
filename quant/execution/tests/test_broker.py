from decimal import Decimal

import pytest
from quant_execution.broker import AccountState, Broker


def test_broker_is_abstract() -> None:
    with pytest.raises(TypeError):
        Broker()  # type: ignore[abstract]


def test_account_state_fields() -> None:
    state = AccountState(
        cash=Decimal("1000.00"),
        equity=Decimal("1050.00"),
        margin_used=Decimal("0"),
    )
    assert state.cash == Decimal("1000.00")
    assert state.equity == Decimal("1050.00")
    assert state.margin_used == Decimal("0")
