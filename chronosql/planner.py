"""Logical query planner with index selection and EXPLAIN formatter."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .ast_nodes import BetweenExpr, BinaryOp, ColumnRef, Expr, Literal, SelectStmt
from .storage import Table


@dataclass(slots=True)
class IndexHint:
    """Recommended index access path for a WHERE predicate."""

    index_name: str
    column: str
    kind: str  # "eq" | "range"
    low: Any = None
    low_inclusive: bool = True
    high: Any = None
    high_inclusive: bool = True


@dataclass(slots=True)
class QueryPlan:
    table: str
    scan_type: str
    estimated_rows: int
    index_hint: IndexHint | None = None
    filters: list[str] = field(default_factory=list)
    joins: list[str] = field(default_factory=list)
    pipeline: list[str] = field(default_factory=list)


def _flatten_and(expr: Expr | None) -> list[Expr]:
    if expr is None:
        return []
    if isinstance(expr, BinaryOp) and expr.op == "AND":
        return [*_flatten_and(expr.left), *_flatten_and(expr.right)]
    return [expr]
