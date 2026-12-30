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


def _substr(s: Any, start: int, length: int | None = None) -> str | None:
    if s is None:
        return None
    text = str(s)
    idx = max(0, int(start) - 1) if start >= 1 else max(0, len(text) + int(start))
    return text[idx:] if length is None else text[idx : idx + max(0, int(length))]


register_scalar("SUBSTR", _substr)
register_scalar("SUBSTRING", _substr)
register_scalar("CONCAT", lambda *args: "".join("" if a is None else str(a) for a in args))
register_scalar("INSTR", lambda s, sub: None if s is None or sub is None else str(s).find(str(sub)) + 1)


register_scalar("ABS", lambda x: None if x is None else abs(x))
register_scalar("ROUND", lambda x, n=0: None if x is None else round(float(x), int(n)))
register_scalar("CEIL", lambda x: None if x is None else math.ceil(float(x)))
register_scalar("FLOOR", lambda x: None if x is None else math.floor(float(x)))
register_scalar("SQRT", lambda x: None if x is None else math.sqrt(float(x)))
register_scalar("POWER", lambda x, y: None if x is None or y is None else float(x) ** float(y))
register_scalar("MOD", lambda x, y: None if x is None or y is None else x % y)


register_scalar("COALESCE", lambda *args: next((a for a in args if a is not None), None))
register_scalar("IFNULL", lambda a, b: b if a is None else a)
register_scalar("NULLIF", lambda a, b: None if a == b else a)
register_scalar("IIF", lambda cond, t, f: t if cond else f)


def _typeof(val: Any) -> str:
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "boolean"
    if isinstance(val, int):
        return "integer"
    if isinstance(val, float):
        return "real"
    return "text"


register_scalar("TYPEOF", _typeof)


from datetime import date as _date, datetime as _datetime

register_scalar("CURRENT_DATE", lambda: _date.today().isoformat())
register_scalar("CURRENT_TIMESTAMP", lambda: _datetime.now().isoformat(sep=" ", timespec="seconds"))
register_scalar("YEAR", lambda s: None if s is None else int(str(s)[:4]))
register_scalar("MONTH", lambda s: None if s is None else int(str(s)[5:7]))
register_scalar("DAY", lambda s: None if s is None else int(str(s)[8:10]))


def call_scalar(name: str, args: list[Any]) -> Any:
    """Invoke a registered scalar SQL function by name."""
    fn = SCALAR_FUNCTIONS.get(name.upper())
    if fn is None:
        raise ExecutionError(f"Unknown SQL function: {name}")
    try:
        return fn(*args)
    except TypeError as exc:
        raise ExecutionError(f"Invalid arguments for {name}: {exc}") from exc


def compute_aggregate(name: str, values: list[Any], *, distinct: bool = False) -> Any:
    """Evaluate a SQL aggregate over a list of extracted argument values."""
    upper = name.upper()
    non_null = [v for v in values if v is not None]
    if distinct:
        seen = []
        for item in non_null:
            if item not in seen:
                seen.append(item)
        non_null = seen
    if upper == "COUNT":
        return len(non_null)
    if not non_null:
        return None
    if upper == "SUM":
        return sum(non_null)
    if upper == "AVG":
        return sum(non_null) / len(non_null)
    if upper == "MIN":
        return min(non_null)
    if upper == "MAX":
        return max(non_null)
    if upper == "GROUP_CONCAT":
        return ",".join(str(v) for v in non_null)
    raise ExecutionError(f"Unknown aggregate function: {name}")


def is_aggregate(name: str) -> bool:
    """Return True if name is a built-in SQL aggregate function."""
    return name.upper() in AGGREGATE_FUNCTIONS
