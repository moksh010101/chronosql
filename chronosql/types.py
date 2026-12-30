"""SQL type system, coercion, NULL 3-valued logic, and comparisons."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from .errors import SQLTypeError

TYPE_ALIASES: dict[str, str] = {
    "INT": "INTEGER",
    "INTEGER": "INTEGER",
    "BIGINT": "INTEGER",
    "SMALLINT": "INTEGER",
    "FLOAT": "REAL",
    "DOUBLE": "REAL",
    "REAL": "REAL",
    "NUMERIC": "REAL",
    "DECIMAL": "REAL",
    "TEXT": "TEXT",
    "VARCHAR": "TEXT",
    "CHAR": "TEXT",
    "STRING": "TEXT",
    "BOOL": "BOOLEAN",
    "BOOLEAN": "BOOLEAN",
    "DATE": "DATE",
    "DATETIME": "DATETIME",
    "TIMESTAMP": "DATETIME",
    "BLOB": "BLOB",
}


def normalize_type(raw: str) -> str:
    """Normalize a declared SQL type name (stripping optional precision)."""
    base = raw.strip().upper().split("(", 1)[0].strip()
    if base not in TYPE_ALIASES:
        raise SQLTypeError(f"Unsupported SQL type: {raw!r}")
    return TYPE_ALIASES[base]


def parse_date_str(value: str) -> str:
    """Validate and normalize an ISO date string (YYYY-MM-DD)."""
    try:
        return date.fromisoformat(value.strip()[:10]).isoformat()
    except ValueError as exc:
        raise SQLTypeError(f"Invalid DATE literal: {value!r}") from exc


def parse_datetime_str(value: str) -> str:
    """Validate and normalize an ISO datetime string."""
    cleaned = value.strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(cleaned).isoformat(sep=" ")
    except ValueError as exc:
        raise SQLTypeError(f"Invalid DATETIME literal: {value!r}") from exc


def coerce_value(value: Any, target_type: str) -> Any:
    """Coerce a Python value into the canonical representation for target_type."""
    if value is None:
        return None
    norm = normalize_type(target_type)
    if norm == "INTEGER":
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, (int, float)):
            return int(value)
        try:
            return int(str(value).strip())
        except ValueError as exc:
            raise SQLTypeError(f"Cannot cast {value!r} to INTEGER") from exc
    if norm == "REAL":
        if isinstance(value, bool):
            return float(int(value))
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise SQLTypeError(f"Cannot cast {value!r} to REAL") from exc
    if norm == "TEXT":
        return str(value)
    if norm == "BOOLEAN":
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return value != 0
        s = str(value).strip().lower()
        if s in ("true", "1", "yes", "t"):
            return True
        if s in ("false", "0", "no", "f"):
            return False
        raise SQLTypeError(f"Cannot cast {value!r} to BOOLEAN")
    if norm == "DATE":
        return parse_date_str(str(value))
    if norm == "DATETIME":
        return parse_datetime_str(str(value))
    return value


def sql_and(left: Any, right: Any) -> bool | None:
    """Three-valued SQL AND."""
    if left is False or right is False:
        return False
    if left is None or right is None:
        return None
    return bool(left) and bool(right)


def sql_or(left: Any, right: Any) -> bool | None:
    """Three-valued SQL OR."""
    if left is True or right is True:
        return True
    if left is None or right is None:
        return None
    return bool(left) or bool(right)


def sql_not(val: Any) -> bool | None:
    """Three-valued SQL NOT."""
    return None if val is None else not bool(val)


def compare_values(left: Any, right: Any) -> int | None:
    """Compare two non-NULL SQL values returning -1, 0, 1, or None if either is NULL."""
    if left is None or right is None:
        return None
    if isinstance(left, (int, float)) and isinstance(right, (int, float)) and not isinstance(left, bool) and not isinstance(right, bool):
        return (left > right) - (left < right)
    if isinstance(left, bool) and isinstance(right, bool):
        return (int(left) > int(right)) - (int(left) < int(right))
    ls, rs = str(left), str(right)
    return (ls > rs) - (ls < rs)


def sort_key(val: Any) -> tuple[int, int, Any]:
    """Deterministic ORDER BY key placing NULLs first consistently."""
    if val is None:
        return (0, 0, "")
    if isinstance(val, bool):
        return (1, 0, int(val))
    if isinstance(val, (int, float)):
        return (2, 0, float(val))
    return (3, 0, str(val))


def sql_like_match(text: str, pattern: str, *, case_insensitive: bool = False) -> bool:
    """Match SQL LIKE pattern (% and _ wildcards) against text."""
    import re
    out = ["^"]
    for ch in pattern:
        if ch == "%":
            out.append(".*")
        elif ch == "_":
            out.append(".")
        else:
            out.append(re.escape(ch))
    out.append("$")
    flags = re.DOTALL | (re.IGNORECASE if case_insensitive else 0)
    return re.match("".join(out), text, flags) is not None
