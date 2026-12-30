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


def build_select_plan(stmt: SelectStmt, tables: dict[str, Table]) -> QueryPlan:
    if stmt.source is None or stmt.source.subquery is not None:
        return QueryPlan(table="<derived>", scan_type="SUBQUERY", estimated_rows=0, pipeline=["PROJECT"])
    tbl = tables.get(stmt.source.name)
    row_count = len(tbl.rows) if tbl is not None else 0
    hint = pick_index_hint(tbl, stmt.where) if tbl is not None else None
    scan = f"INDEX SCAN ({hint.index_name}: {hint.kind})" if hint else "SEQ SCAN"
    est = 1 if (hint and hint.kind == "eq") else (max(1, row_count // 4) if hint else row_count)
    pipeline = [scan]
    for j in stmt.joins:
        pipeline.append(f"{j.join_type} JOIN {j.table.name}")
    if stmt.where is not None:
        pipeline.append("FILTER")
    if stmt.group_by:
        pipeline.append("GROUP BY")
    if stmt.having is not None:
        pipeline.append("HAVING")
    if stmt.distinct:
        pipeline.append("DISTINCT")
    if stmt.order_by:
        pipeline.append("SORT")
    if stmt.limit is not None or stmt.offset:
        pipeline.append(f"LIMIT {stmt.limit} OFFSET {stmt.offset}")
    return QueryPlan(table=stmt.source.name, scan_type=scan, estimated_rows=est, index_hint=hint, pipeline=pipeline)


def format_plan(plan: QueryPlan) -> list[str]:
    """Format a QueryPlan into human-readable EXPLAIN output lines."""
    lines = [
        f"Table: {plan.table}",
        f"Access: {plan.scan_type} (est. rows: {plan.estimated_rows})",
    ]
    for step_idx, node in enumerate(plan.pipeline, start=1):
        lines.append(f"  {step_idx}. {node}")
    return lines
