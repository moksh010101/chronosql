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
