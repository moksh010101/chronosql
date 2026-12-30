"""High-level Database API with parameter binding, persistence, and context manager."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from .executor import Executor, QueryResult
from .parser import parse_sql
from .storage import Table, load_database_snapshot, save_database_snapshot
from .transactions import TransactionManager


def _normalize_params(params: dict[str, Any] | list[Any] | tuple[Any, ...] | None) -> dict[str | int, Any]:
    if params is None:
        return {}
    if isinstance(params, dict):
        return {k.lstrip(":"): v for k, v in params.items()}
    return {i: v for i, v in enumerate(params)}


class Database:
    """Embedded zero-dependency SQL database."""

    def __init__(self, path: str | Path | None = None, *, readonly: bool = False) -> None:
        self.path = Path(path) if path is not None else None
        self.readonly = readonly
        self.tables: dict[str, Table] = {}
        self.txn = TransactionManager()
        self.executor = Executor(self.tables, self.txn)
        if self.path is not None and self.path.exists():
            self.load(self.path)


    def execute(self, sql: str, params: dict[str, Any] | list[Any] | tuple[Any, ...] | None = None) -> QueryResult:
        """Parse and execute a single SQL statement."""
        stmts = parse_sql(sql)
        if not stmts:
            return QueryResult()
        bound = _normalize_params(params)
        last = QueryResult()
        for stmt in stmts:
            last = self.executor.execute(stmt, params=bound)
        return last

    def executemany(self, sql: str, seq_of_params: Iterable[dict[str, Any] | list[Any] | tuple[Any, ...]]) -> int:
        """Execute one statement repeatedly across parameter rows."""
        total = 0
        for p in seq_of_params:
            total += self.execute(sql, p).rowcount
        return total

    def executescript(self, sql: str) -> list[QueryResult]:
        """Parse and execute a multi-statement SQL script."""
        return [self.executor.execute(s) for s in parse_sql(sql)]


    def save(self, path: str | Path | None = None) -> None:
        target = Path(path) if path is not None else self.path
        if target is None:
            raise ValueError("No file path configured for save()")
        if self.readonly:
            raise PermissionError("Cannot save a read-only database")
        save_database_snapshot(target, self.tables)

    def load(self, path: str | Path | None = None) -> None:
        target = Path(path) if path is not None else self.path
        if target is None:
            raise ValueError("No file path configured for load()")
        loaded = load_database_snapshot(target)
        self.tables.clear()
        self.tables.update(loaded)

    def table_names(self) -> list[str]:
        return sorted(self.tables)

    def close(self) -> None:
        if self.path is not None and not self.readonly:
            self.save(self.path)

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
