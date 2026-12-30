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
