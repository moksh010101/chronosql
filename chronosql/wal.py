"""Append-only JSON Lines write-ahead log (WAL) for SQL mutations."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class WalEntry:
    lsn: int
    timestamp: float
    sql: str
    params: dict[str, Any] | list[Any] | None = None


class WriteAheadLog:
    """Simple durable append-only mutation log."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.lsn = 0
        if self.path.exists():
            entries = self.read_all()
            if entries:
                self.lsn = entries[-1].lsn

    def append(self, sql: str, params: dict[str, Any] | list[Any] | None = None) -> WalEntry:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lsn += 1
        entry = WalEntry(lsn=self.lsn, timestamp=time.time(), sql=sql, params=params)
        record = {"lsn": entry.lsn, "ts": entry.timestamp, "sql": entry.sql, "params": entry.params}
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
        return entry

    def read_all(self) -> list[WalEntry]:
        if not self.path.exists():
            return []
        entries: list[WalEntry] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            data = json.loads(line)
            entries.append(WalEntry(lsn=int(data["lsn"]), timestamp=float(data["ts"]), sql=str(data["sql"]), params=data.get("params")))
        return entries

    def truncate(self) -> None:
        if self.path.exists():
            self.path.unlink()
        self.lsn = 0
