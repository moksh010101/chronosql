"""Snapshot-based transaction manager with nested savepoints."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .errors import TransactionError
from .storage import Table


@dataclass
class Savepoint:
    name: str
    snapshot: dict[str, dict[str, Any]]
