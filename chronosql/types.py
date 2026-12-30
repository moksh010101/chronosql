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
