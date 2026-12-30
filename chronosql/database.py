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
