"""Table schemas, constraints, row storage, indexes, and atomic JSON snapshots."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import ConstraintError, SchemaError
from .indexes import SortedIndex
from .types import coerce_value, normalize_type


@dataclass
class ColumnSchema:
    """Definition and constraints for a single table column."""

    name: str
    data_type: str
    primary_key: bool = False
    unique: bool = False
    not_null: bool = False
    auto_increment: bool = False
    default: Any = None
    has_default: bool = False
    check_expr_sql: str | None = None


    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "data_type": self.data_type,
            "primary_key": self.primary_key,
            "unique": self.unique,
            "not_null": self.not_null,
            "auto_increment": self.auto_increment,
            "default": self.default,
            "has_default": self.has_default,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ColumnSchema:
        return cls(**data)


@dataclass
class TableSchema:
    """Schema metadata for a database table."""

    name: str
    columns: list[ColumnSchema] = field(default_factory=list)

    def column_names(self) -> list[str]:
        return [c.name for c in self.columns]

    def get_column(self, name: str) -> ColumnSchema:
        lower = name.lower()
        for col in self.columns:
            if col.name.lower() == lower:
                return col
        raise SchemaError(f"Unknown column {name!r} on table {self.name!r}")


    def primary_key_column(self) -> ColumnSchema | None:
        return next((c for c in self.columns if c.primary_key), None)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "columns": [c.to_dict() for c in self.columns]}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TableSchema:
        return cls(name=data["name"], columns=[ColumnSchema.from_dict(c) for c in data["columns"]])


class Table:
    """In-memory relational table with constraint enforcement and sorted indexes."""

    def __init__(self, schema: TableSchema) -> None:
        self.schema = schema
        self.rows: dict[int, dict[str, Any]] = {}
        self.next_row_id: int = 1
        self.next_auto_inc: dict[str, int] = {
            c.name: 1 for c in schema.columns if c.auto_increment
        }
        self.indexes: dict[str, SortedIndex] = {}
        for col in schema.columns:
            if col.primary_key or col.unique:
                idx_name = f"__auto_{schema.name}_{col.name}"
                self.indexes[idx_name] = SortedIndex(idx_name, schema.name, col.name, unique=True)


    def _validate_and_coerce(self, values: dict[str, Any], *, is_insert: bool = True) -> dict[str, Any]:
        row: dict[str, Any] = {}
        for col in self.schema.columns:
            if col.name in values:
                val = values[col.name]
            elif is_insert and col.auto_increment:
                val = self.next_auto_inc.get(col.name, 1)
                self.next_auto_inc[col.name] = val + 1
            elif is_insert and col.has_default:
                val = col.default
            else:
                val = None
            val = coerce_value(val, normalize_type(col.data_type))
            if is_insert and col.auto_increment and isinstance(val, int):
                self.next_auto_inc[col.name] = max(self.next_auto_inc.get(col.name, 1), val + 1)
            if (col.not_null or col.primary_key) and val is None:
                raise ConstraintError(f"NOT NULL constraint failed: {self.schema.name}.{col.name}")
            row[col.name] = val
        return row


    def insert(self, values: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        row = self._validate_and_coerce(values, is_insert=True)
        row_id = self.next_row_id
        added: list[tuple[SortedIndex, Any]] = []
        try:
            for idx in self.indexes.values():
                val = row.get(idx.column)
                idx.insert(val, row_id)
                added.append((idx, val))
        except ConstraintError:
            for idx, val in added:
                idx.remove(val, row_id)
            raise
        self.rows[row_id] = row
        self.next_row_id += 1
        return row_id, dict(row)


    def update(self, row_id: int, updates: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        old = self.rows[row_id]
        merged = dict(old)
        merged.update(updates)
        new_row = self._validate_and_coerce(merged, is_insert=False)
        for idx in self.indexes.values():
            if old.get(idx.column) != new_row.get(idx.column):
                idx.remove(old.get(idx.column), row_id)
        added: list[tuple[SortedIndex, Any]] = []
        try:
            for idx in self.indexes.values():
                if old.get(idx.column) != new_row.get(idx.column):
                    idx.insert(new_row.get(idx.column), row_id)
                    added.append((idx, new_row.get(idx.column)))
        except ConstraintError:
            for idx, val in added:
                idx.remove(val, row_id)
            for idx in self.indexes.values():
                if old.get(idx.column) != new_row.get(idx.column):
                    idx.insert(old.get(idx.column), row_id)
            raise
        self.rows[row_id] = new_row
        return dict(old), dict(new_row)


    def delete(self, row_id: int) -> dict[str, Any]:
        old = self.rows.pop(row_id)
        for idx in self.indexes.values():
            idx.remove(old.get(idx.column), row_id)
        return dict(old)

    def create_index(self, name: str, column: str, *, unique: bool = False) -> SortedIndex:
        col = self.schema.get_column(column)
        if name in self.indexes:
            raise SchemaError(f"Index already exists: {name}")
        idx = SortedIndex(name, self.schema.name, col.name, unique=unique)
        for rid, row in self.rows.items():
            idx.insert(row.get(col.name), rid)
        self.indexes[name] = idx
        return idx

    def drop_index(self, name: str) -> None:
        if name not in self.indexes:
            raise SchemaError(f"Index does not exist: {name}")
        del self.indexes[name]


    def find_index_for_column(self, column: str) -> SortedIndex | None:
        lower = column.lower()
        for idx in self.indexes.values():
            if idx.column.lower() == lower:
                return idx
        return None

    def add_column(self, col: ColumnSchema) -> None:
        for existing in self.schema.columns:
            if existing.name.lower() == col.name.lower():
                raise SchemaError(f"Column already exists: {col.name}")
        self.schema.columns.append(col)
        for row in self.rows.values():
            row[col.name] = col.default if col.has_default else None
        if col.primary_key or col.unique:
            self.create_index(f"__auto_{self.schema.name}_{col.name}", col.name, unique=True)


    def snapshot(self) -> dict[str, Any]:
        return {
            "schema": self.schema.to_dict(),
            "next_row_id": self.next_row_id,
            "next_auto_inc": dict(self.next_auto_inc),
            "rows": {str(k): dict(v) for k, v in self.rows.items()},
            "indexes": [
                {"name": idx.name, "column": idx.column, "unique": idx.unique}
                for idx in self.indexes.values()
                if not idx.name.startswith("__auto_")
            ],
        }

    @classmethod
    def from_snapshot(cls, data: dict[str, Any]) -> Table:
        table = cls(TableSchema.from_dict(data["schema"]))
        table.next_row_id = int(data["next_row_id"])
        table.next_auto_inc = dict(data.get("next_auto_inc", {}))
        for k, row in data["rows"].items():
            rid = int(k)
            table.rows[rid] = dict(row)
            for idx in table.indexes.values():
                idx.insert(row.get(idx.column), rid)
        for idata in data.get("indexes", []):
            table.create_index(idata["name"], idata["column"], unique=bool(idata["unique"]))
        return table


def save_database_snapshot(path: str | Path, tables: dict[str, Table]) -> None:
    """Persist all tables atomically via temp file + os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    payload = {"version": 1, "tables": {name: tbl.snapshot() for name, tbl in tables.items()}}
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp, target)


def load_database_snapshot(path: str | Path) -> dict[str, Table]:
    """Load tables from an atomic JSON snapshot file."""
    target = Path(path)
    data = json.loads(target.read_text(encoding="utf-8"))
    return {name: Table.from_snapshot(tdata) for name, tdata in data.get("tables", {}).items()}
