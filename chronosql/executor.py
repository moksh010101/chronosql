"""Query execution engine wiring parser, planner, storage, indexes, functions, and transactions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .ast_nodes import (
    AlterTableStmt,
    BetweenExpr,
    BinaryOp,
    CaseWhen,
    CastExpr,
    ColumnRef,
    CreateIndexStmt,
    CreateTableStmt,
    DeleteStmt,
    DropIndexStmt,
    DropTableStmt,
    ExistsExpr,
    ExplainStmt,
    Expr,
    FuncCall,
    InExpr,
    InsertStmt,
    IsNull,
    LikeExpr,
    Literal,
    Param,
    PragmaStmt,
    SelectItem,
    SelectStmt,
    SetOpStmt,
    Star,
    Statement,
    SubqueryExpr,
    TransactionStmt,
    UnaryOp,
    UpdateStmt,
)
from .errors import ExecutionError, SchemaError
from .functions import call_scalar, compute_aggregate, is_aggregate
from .planner import build_select_plan, format_plan, pick_index_hint
from .storage import ColumnSchema, Table, TableSchema
from .transactions import TransactionManager
from .types import coerce_value, compare_values, normalize_type, sort_key, sql_and, sql_like_match, sql_not, sql_or


@dataclass(slots=True)
class QueryResult:
    """Structured result returned by every SQL statement."""

    columns: list[str] = field(default_factory=list)
    rows: list[tuple[Any, ...]] = field(default_factory=list)
    rowcount: int = 0
    message: str = ""

    def as_dicts(self) -> list[dict[str, Any]]:
        return [dict(zip(self.columns, r)) for r in self.rows]


def _contains_aggregate(expr: Expr) -> bool:
    if isinstance(expr, FuncCall):
        return is_aggregate(expr.name) or any(_contains_aggregate(a) for a in expr.args)
    if isinstance(expr, BinaryOp):
        return _contains_aggregate(expr.left) or _contains_aggregate(expr.right)
    if isinstance(expr, UnaryOp):
        return _contains_aggregate(expr.operand)
    if isinstance(expr, CaseWhen):
        return any(_contains_aggregate(c) or _contains_aggregate(v) for c, v in expr.whens) or (
            expr.else_expr is not None and _contains_aggregate(expr.else_expr)
        )
    return False


def _expr_label(item: SelectItem, idx: int) -> str:
    if item.alias:
        return item.alias
    if isinstance(item.expr, ColumnRef):
        return item.expr.name
    if isinstance(item.expr, FuncCall):
        return f"{item.expr.name.lower()}_{idx}"
    return f"col_{idx}"


class Executor:
    """Executes parsed chronosql AST statements against in-memory tables."""

    def __init__(self, tables: dict[str, Table], txn: TransactionManager) -> None:
        self.tables = tables
        self.txn = txn
        self.params: dict[str | int, Any] = {}

    def _get_table(self, name: str) -> Table:
        for k, tbl in self.tables.items():
            if k.lower() == name.lower():
                return tbl
        raise SchemaError(f"Unknown table: {name}")

    def execute(self, stmt: Statement, params: dict[str | int, Any] | None = None) -> QueryResult:
        self.params = params or {}
        if isinstance(stmt, CreateTableStmt):
            return self._exec_create_table(stmt)
        if isinstance(stmt, DropTableStmt):
            return self._exec_drop_table(stmt)
        if isinstance(stmt, AlterTableStmt):
            return self._exec_alter_table(stmt)
        if isinstance(stmt, CreateIndexStmt):
            return self._exec_create_index(stmt)
        if isinstance(stmt, DropIndexStmt):
            return self._exec_drop_index(stmt)
        if isinstance(stmt, InsertStmt):
            return self._exec_insert(stmt)
        if isinstance(stmt, UpdateStmt):
            return self._exec_update(stmt)
        if isinstance(stmt, DeleteStmt):
            return self._exec_delete(stmt)
        if isinstance(stmt, SelectStmt):
            return self._exec_select(stmt)
        if isinstance(stmt, SetOpStmt):
            return self._exec_set_op(stmt)
        if isinstance(stmt, TransactionStmt):
            return self._exec_transaction(stmt)
        if isinstance(stmt, ExplainStmt):
            return self._exec_explain(stmt)
        if isinstance(stmt, PragmaStmt):
            return self._exec_pragma(stmt)
        raise ExecutionError(f"Unsupported statement: {type(stmt).__name__}")


    def _exec_create_table(self, stmt: CreateTableStmt) -> QueryResult:
        if any(k.lower() == stmt.name.lower() for k in self.tables):
            if stmt.if_not_exists:
                return QueryResult(message=f"Table {stmt.name} already exists")
            raise SchemaError(f"Table already exists: {stmt.name}")
        cols: list[ColumnSchema] = []
        for cd in stmt.columns:
            has_def = cd.default is not None
            def_val = self._eval(cd.default, {}) if has_def else None
            cols.append(ColumnSchema(
                name=cd.name,
                data_type=normalize_type(cd.data_type),
                primary_key=cd.primary_key,
                unique=cd.unique,
                not_null=cd.not_null,
                auto_increment=cd.auto_increment,
                default=def_val,
                has_default=has_def,
            ))
        self.tables[stmt.name] = Table(TableSchema(name=stmt.name, columns=cols))
        self.txn.mark_dirty()
        return QueryResult(message=f"Created table {stmt.name}")

    def _exec_drop_table(self, stmt: DropTableStmt) -> QueryResult:
        for k in list(self.tables):
            if k.lower() == stmt.name.lower():
                del self.tables[k]
                self.txn.mark_dirty()
                return QueryResult(message=f"Dropped table {k}")
        if stmt.if_exists:
            return QueryResult(message=f"Table {stmt.name} does not exist")
        raise SchemaError(f"Unknown table: {stmt.name}")

    def _exec_alter_table(self, stmt: AlterTableStmt) -> QueryResult:
        tbl = self._get_table(stmt.name)
        if stmt.action == "ADD_COLUMN" and stmt.column is not None:
            cd = stmt.column
            has_def = cd.default is not None
            def_val = self._eval(cd.default, {}) if has_def else None
            tbl.add_column(ColumnSchema(
                name=cd.name,
                data_type=normalize_type(cd.data_type),
                primary_key=cd.primary_key,
                unique=cd.unique,
                not_null=cd.not_null,
                auto_increment=cd.auto_increment,
                default=def_val,
                has_default=has_def,
            ))
            self.txn.mark_dirty()
            return QueryResult(message=f"Added column {cd.name}")
        if stmt.action == "RENAME_TABLE" and stmt.new_name:
            old_key = tbl.schema.name
            tbl.schema.name = stmt.new_name
            del self.tables[old_key]
            self.tables[stmt.new_name] = tbl
            self.txn.mark_dirty()
            return QueryResult(message=f"Renamed table {old_key} to {stmt.new_name}")
        raise ExecutionError(f"Unsupported ALTER TABLE action: {stmt.action}")

    def _exec_create_index(self, stmt: CreateIndexStmt) -> QueryResult:
        tbl = self._get_table(stmt.table)
        if stmt.name in tbl.indexes and stmt.if_not_exists:
            return QueryResult(message=f"Index {stmt.name} already exists")
        tbl.create_index(stmt.name, stmt.column, unique=stmt.unique)
        self.txn.mark_dirty()
        return QueryResult(message=f"Created index {stmt.name}")

    def _exec_drop_index(self, stmt: DropIndexStmt) -> QueryResult:
        for tbl in self.tables.values():
            if stmt.name in tbl.indexes:
                tbl.drop_index(stmt.name)
                self.txn.mark_dirty()
                return QueryResult(message=f"Dropped index {stmt.name}")
        if stmt.if_exists:
            return QueryResult(message=f"Index {stmt.name} does not exist")
        raise SchemaError(f"Unknown index: {stmt.name}")
