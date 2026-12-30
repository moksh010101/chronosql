"""Lightweight SQL execution profiler capturing latency and row counts."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from .database import Database
from .executor import QueryResult


@dataclass(frozen=True, slots=True)
class ProfileEntry:
    sql: str
    duration_ms: float
    rowcount: int


@dataclass
class QueryProfiler:
    """Wraps Database.execute to collect timing statistics."""

    db: Database
    entries: list[ProfileEntry] = field(default_factory=list)

    def execute(self, sql: str, params: dict[str, Any] | list[Any] | tuple[Any, ...] | None = None) -> QueryResult:
        t0 = time.perf_counter()
        res = self.db.execute(sql, params)
        dt = (time.perf_counter() - t0) * 1000.0
        self.entries.append(ProfileEntry(sql=sql, duration_ms=dt, rowcount=res.rowcount))
        return res

    def summary(self) -> dict[str, Any]:
        if not self.entries:
            return {"queries": 0, "total_ms": 0.0, "avg_ms": 0.0, "slowest_ms": 0.0}
        times = [e.duration_ms for e in self.entries]
        return {
            "queries": len(times),
            "total_ms": round(sum(times), 3),
            "avg_ms": round(sum(times) / len(times), 3),
            "slowest_ms": round(max(times), 3),
        }
