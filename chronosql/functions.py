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


register_scalar("UPPER", lambda s: None if s is None else str(s).upper())
register_scalar("LOWER", lambda s: None if s is None else str(s).lower())
register_scalar("LENGTH", lambda s: None if s is None else len(str(s)))
register_scalar("TRIM", lambda s: None if s is None else str(s).strip())
register_scalar("LTRIM", lambda s: None if s is None else str(s).lstrip())
register_scalar("RTRIM", lambda s: None if s is None else str(s).rstrip())
register_scalar("REPLACE", lambda s, old, new: None if s is None else str(s).replace(str(old), str(new)))
register_scalar("REVERSE", lambda s: None if s is None else str(s)[::-1])
