"""Feature tests upstream compares through shared metrics. This kit shares none, so no machine is in one."""
from __future__ import annotations

from typing import Literal


def experiment_group(name: str) -> Literal["on", "off"] | None:
    """This machine's half of a feature test: always None, "not in the test"."""
    return None
