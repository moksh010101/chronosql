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


def pick_index_hint(table: Table, where: Expr | None) -> IndexHint | None:
    """Inspect conjunctive WHERE terms for a usable sorted index."""
    for pred in _flatten_and(where):
        if isinstance(pred, BinaryOp) and pred.op in ("=", "<", "<=", ">", ">="):
            if isinstance(pred.left, ColumnRef) and isinstance(pred.right, Literal):
                col = pred.left.name
                val = pred.right.value
                op = pred.op
            elif isinstance(pred.right, ColumnRef) and isinstance(pred.left, Literal):
                col = pred.right.name
                val = pred.left.value
                op = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "=": "="}[pred.op]
            else:
                continue
            idx = table.find_index_for_column(col)
            if idx is None or val is None:
                continue
            if op == "=":
                return IndexHint(index_name=idx.name, column=idx.column, kind="eq", low=val)
            if op in (">", ">="):
                return IndexHint(index_name=idx.name, column=idx.column, kind="range", low=val, low_inclusive=(op == ">="))
            return IndexHint(index_name=idx.name, column=idx.column, kind="range", high=val, high_inclusive=(op == "<="))
        if isinstance(pred, BetweenExpr) and not pred.negated:
            if isinstance(pred.operand, ColumnRef) and isinstance(pred.low, Literal) and isinstance(pred.high, Literal):
                idx = table.find_index_for_column(pred.operand.name)
                if idx is not None:
                    return IndexHint(index_name=idx.name, column=idx.column, kind="range", low=pred.low.value, high=pred.high.value)
    return None
