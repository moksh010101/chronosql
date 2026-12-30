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


class TransactionManager:
    """Coordinates BEGIN, COMMIT, ROLLBACK, SAVEPOINT, and RELEASE."""

    def __init__(self) -> None:
        self.active: bool = False
        self.base_snapshot: dict[str, dict[str, Any]] | None = None
        self.savepoints: list[Savepoint] = []
        self.dirty: bool = False
