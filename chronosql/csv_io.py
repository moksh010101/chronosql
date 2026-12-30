"""CSV import and export helpers for chronosql tables."""

from __future__ import annotations

import csv
from pathlib import Path

from .database import Database


def import_csv(db: Database, table: str, csv_path: str | Path, *, create_if_missing: bool = False) -> int:
    """Import rows from a CSV file with headers into table."""
    path = Path(csv_path)
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        cols = reader.fieldnames or []
        if not cols:
            return 0
        if create_if_missing and table not in db.tables:
            col_defs = ", ".join(f'"{c}" TEXT' for c in cols)
            db.execute(f'CREATE TABLE "{table}" ({col_defs})')
        placeholders = ", ".join("?" for _ in cols)
        col_list = ", ".join(f'"{c}"' for c in cols)
        rows = [[row[c] for c in cols] for row in reader]
        if not rows:
            return 0
        return db.executemany(f'INSERT INTO "{table}" ({col_list}) VALUES ({placeholders})', rows)


def export_csv(db: Database, sql: str, csv_path: str | Path) -> int:
    """Execute a SELECT query and write the results to a CSV file."""
    res = db.execute(sql)
    path = Path(csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        if res.columns:
            writer.writerow(res.columns)
        for row in res.rows:
            writer.writerow(["" if v is None else v for v in row])
    return len(res.rows)
