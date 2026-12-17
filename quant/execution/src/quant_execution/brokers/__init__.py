"""Broker registry (design.md §1): one file per concrete `Broker`, appended
here as each is added.
"""

from collections.abc import Mapping
from typing import Any

from quant_execution.broker import Broker
from quant_execution.brokers.ibkr import IBKRBroker
from quant_execution.brokers.paper import PaperBroker

BROKER_REGISTRY: dict[str, type[Broker]] = {
    "paper": PaperBroker,
    "ibkr": IBKRBroker,
}


def get_broker(name: str, config: Mapping[str, Any]) -> Broker:
    return BROKER_REGISTRY[name](**config)


__all__ = ["BROKER_REGISTRY", "get_broker"]
