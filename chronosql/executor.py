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
