"""High-level Database API with parameter binding, persistence, and context manager."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from .executor import Executor, QueryResult
from .parser import parse_sql
from .storage import Table, load_database_snapshot, save_database_snapshot
from .transactions import TransactionManager
