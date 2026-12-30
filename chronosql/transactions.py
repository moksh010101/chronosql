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


    @staticmethod
    def _capture(tables: dict[str, Table]) -> dict[str, dict[str, Any]]:
        return {name: tbl.snapshot() for name, tbl in tables.items()}

    @staticmethod
    def _restore(tables: dict[str, Table], snap: dict[str, dict[str, Any]]) -> None:
        tables.clear()
        for name, tdata in snap.items():
            tables[name] = Table.from_snapshot(tdata)


    def begin(self, tables: dict[str, Table]) -> None:
        if self.active:
            raise TransactionError("Transaction already active")
        self.base_snapshot = self._capture(tables)
        self.savepoints.clear()
        self.active = True
        self.dirty = False


    def commit(self) -> None:
        if not self.active:
            raise TransactionError("No active transaction to commit")
        self.active = False
        self.base_snapshot = None
        self.savepoints.clear()
        self.dirty = False


    def rollback(self, tables: dict[str, Table], savepoint_name: str | None = None) -> None:
        if not self.active or self.base_snapshot is None:
            raise TransactionError("No active transaction to roll back")
        if savepoint_name is None:
            self._restore(tables, self.base_snapshot)
            self.active = False
            self.base_snapshot = None
            self.savepoints.clear()
            self.dirty = False
            return
        for i in range(len(self.savepoints) - 1, -1, -1):
            if self.savepoints[i].name.lower() == savepoint_name.lower():
                self._restore(tables, self.savepoints[i].snapshot)
                self.savepoints = self.savepoints[: i + 1]
                return
        raise TransactionError(f"Unknown savepoint: {savepoint_name}")


    def savepoint(self, name: str, tables: dict[str, Table]) -> None:
        if not self.active:
            raise TransactionError("Cannot create savepoint outside a transaction")
        self.savepoints.append(Savepoint(name=name, snapshot=self._capture(tables)))

    def release(self, name: str) -> None:
        if not self.active:
            raise TransactionError("No active transaction")
        for i in range(len(self.savepoints) - 1, -1, -1):
            if self.savepoints[i].name.lower() == name.lower():
                self.savepoints = self.savepoints[:i]
                return
        raise TransactionError(f"Unknown savepoint: {name}")

    def mark_dirty(self) -> None:
        if self.active:
            self.dirty = True
