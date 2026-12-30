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


    def insert(self, value: Any, row_id: int) -> None:
        if value is None:
            return
        key = sort_key(value)
        idx = bisect.bisect_left(self._keys, key)
        if idx < len(self._keys) and self._keys[idx] == key:
            if self.unique and row_id not in self._rows[idx]:
                raise ConstraintError(f"UNIQUE constraint failed on {self.table}.{self.column}: {value!r}")
            self._rows[idx].add(row_id)
        else:
            self._keys.insert(idx, key)
            self._rows.insert(idx, {row_id})


    def remove(self, value: Any, row_id: int) -> None:
        if value is None:
            return
        key = sort_key(value)
        idx = bisect.bisect_left(self._keys, key)
        if idx < len(self._keys) and self._keys[idx] == key:
            self._rows[idx].discard(row_id)
            if not self._rows[idx]:
                del self._keys[idx]
                del self._rows[idx]


    def lookup_eq(self, value: Any) -> list[int]:
        self._lookups += 1
        if value is None:
            return []
        key = sort_key(value)
        idx = bisect.bisect_left(self._keys, key)
        if idx < len(self._keys) and self._keys[idx] == key:
            return sorted(self._rows[idx])
        return []


    def lookup_range(
        self,
        *,
        low: Any = None,
        low_inclusive: bool = True,
        high: Any = None,
        high_inclusive: bool = True,
    ) -> list[int]:
        self._range_scans += 1
        start = 0
        if low is not None:
            lk = sort_key(low)
            start = bisect.bisect_left(self._keys, lk) if low_inclusive else bisect.bisect_right(self._keys, lk)
        end = len(self._keys)
        if high is not None:
            hk = sort_key(high)
            end = bisect.bisect_right(self._keys, hk) if high_inclusive else bisect.bisect_left(self._keys, hk)
        out: list[int] = []
        for i in range(start, end):
            out.extend(self._rows[i])
        return sorted(out)


    def lookup_prefix(self, prefix: str) -> list[int]:
        self._range_scans += 1
        out: list[int] = []
        low = sort_key(prefix)
        idx = bisect.bisect_left(self._keys, low)
        while idx < len(self._keys):
            _, _, val = self._keys[idx]
            if not isinstance(val, str) or not val.startswith(prefix):
                break
            out.extend(self._rows[idx])
            idx += 1
        return sorted(out)


    def stats(self) -> IndexStats:
        return IndexStats(
            name=self.name,
            table=self.table,
            column=self.column,
            unique=self.unique,
            entries=sum(len(s) for s in self._rows),
            distinct_keys=len(self._keys),
            lookups=self._lookups,
            range_scans=self._range_scans,
        )

    def clear(self) -> None:
        self._keys.clear()
        self._rows.clear()
