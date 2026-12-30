"""Scalar and aggregate SQL built-in functions."""

from __future__ import annotations

import math
from typing import Any, Callable

from .errors import ExecutionError

ScalarFn = Callable[..., Any]
SCALAR_FUNCTIONS: dict[str, ScalarFn] = {}
AGGREGATE_FUNCTIONS = frozenset({"COUNT", "SUM", "AVG", "MIN", "MAX", "GROUP_CONCAT"})


def register_scalar(name: str, fn: ScalarFn) -> None:
    SCALAR_FUNCTIONS[name.upper()] = fn
