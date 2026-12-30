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
