"""Sorted B-tree-style index supporting exact, range, and prefix queries."""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field
from typing import Any

from .errors import ConstraintError
from .types import sort_key


@dataclass(slots=True)
class IndexStats:
    name: str
    table: str
    column: str
    unique: bool
    entries: int
    distinct_keys: int
    lookups: int = 0
    range_scans: int = 0


@dataclass
class SortedIndex:
    """In-memory sorted array index mapping comparable keys to row IDs."""

    name: str
    table: str
    column: str
    unique: bool = False
    _keys: list[tuple[int, int, Any]] = field(default_factory=list)
    _rows: list[set[int]] = field(default_factory=list)
    _lookups: int = 0
    _range_scans: int = 0
