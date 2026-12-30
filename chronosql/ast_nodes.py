"""Typed AST node dataclasses for SQL expressions and statements."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Expr:
    pass


@dataclass(frozen=True, slots=True)
class Literal(Expr):
    value: Any


@dataclass(frozen=True, slots=True)
class ColumnRef(Expr):
    name: str
    table: str | None = None


@dataclass(frozen=True, slots=True)
class Param(Expr):
    key: str | int


@dataclass(frozen=True, slots=True)
class Star(Expr):
    table: str | None = None


@dataclass(frozen=True, slots=True)
class UnaryOp(Expr):
    op: str
    operand: Expr


@dataclass(frozen=True, slots=True)
class BinaryOp(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass(frozen=True, slots=True)
class FuncCall(Expr):
    name: str
    args: tuple[Expr, ...]
    distinct: bool = False


@dataclass(frozen=True, slots=True)
class IsNull(Expr):
    operand: Expr
    negated: bool = False


@dataclass(frozen=True, slots=True)
class InExpr(Expr):
    operand: Expr
    values: tuple[Expr, ...] | SelectStmt
    negated: bool = False


@dataclass(frozen=True, slots=True)
class BetweenExpr(Expr):
    operand: Expr
    low: Expr
    high: Expr
    negated: bool = False


@dataclass(frozen=True, slots=True)
class LikeExpr(Expr):
    operand: Expr
    pattern: Expr
    case_insensitive: bool = False
    negated: bool = False


@dataclass(frozen=True, slots=True)
class CaseWhen(Expr):
    whens: tuple[tuple[Expr, Expr], ...]
    else_expr: Expr | None = None


@dataclass(frozen=True, slots=True)
class CastExpr(Expr):
    operand: Expr
    target_type: str


@dataclass(frozen=True, slots=True)
class ExistsExpr(Expr):
    subquery: SelectStmt
    negated: bool = False


@dataclass(frozen=True, slots=True)
class SubqueryExpr(Expr):
    subquery: SelectStmt


@dataclass(frozen=True, slots=True)
class Statement:
    pass


@dataclass(frozen=True, slots=True)
class SelectItem:
    expr: Expr
    alias: str | None = None


@dataclass(frozen=True, slots=True)
class TableRef:
    name: str
    alias: str | None = None
    subquery: SelectStmt | None = None


@dataclass(frozen=True, slots=True)
class JoinClause:
    join_type: str
    table: TableRef
    on: Expr | None = None


@dataclass(frozen=True, slots=True)
class OrderItem:
    expr: Expr
    descending: bool = False


@dataclass(frozen=True, slots=True)
class SelectStmt(Statement):
    items: tuple[SelectItem, ...]
    distinct: bool = False
    source: TableRef | None = None
    joins: tuple[JoinClause, ...] = ()
    where: Expr | None = None
    group_by: tuple[Expr, ...] = ()
    having: Expr | None = None
    order_by: tuple[OrderItem, ...] = ()
    limit: int | None = None
    offset: int = 0


@dataclass(frozen=True, slots=True)
class SetOpStmt(Statement):
    op: str
    left: Statement
    right: Statement
    all_rows: bool = False


@dataclass(frozen=True, slots=True)
class ColumnDef:
    name: str
    data_type: str
    primary_key: bool = False
    unique: bool = False
    not_null: bool = False
    auto_increment: bool = False
    default: Expr | None = None
    check: Expr | None = None


@dataclass(frozen=True, slots=True)
class CreateTableStmt(Statement):
    name: str
    columns: tuple[ColumnDef, ...]
    if_not_exists: bool = False


@dataclass(frozen=True, slots=True)
class DropTableStmt(Statement):
    name: str
    if_exists: bool = False


@dataclass(frozen=True, slots=True)
class AlterTableStmt(Statement):
    name: str
    action: str
    column: ColumnDef | None = None
    new_name: str | None = None
    old_name: str | None = None


@dataclass(frozen=True, slots=True)
class CreateIndexStmt(Statement):
    name: str
    table: str
    column: str
    unique: bool = False
    if_not_exists: bool = False


@dataclass(frozen=True, slots=True)
class DropIndexStmt(Statement):
    name: str
    if_exists: bool = False


@dataclass(frozen=True, slots=True)
class InsertStmt(Statement):
    table: str
    columns: tuple[str, ...] | None
    rows: tuple[tuple[Expr, ...], ...]
    returning: tuple[SelectItem, ...] = ()


@dataclass(frozen=True, slots=True)
class UpdateStmt(Statement):
    table: str
    assignments: tuple[tuple[str, Expr], ...]
    where: Expr | None = None
    returning: tuple[SelectItem, ...] = ()


@dataclass(frozen=True, slots=True)
class DeleteStmt(Statement):
    table: str
    where: Expr | None = None
    returning: tuple[SelectItem, ...] = ()


@dataclass(frozen=True, slots=True)
class TransactionStmt(Statement):
    action: str
    name: str | None = None


@dataclass(frozen=True, slots=True)
class ExplainStmt(Statement):
    statement: Statement


@dataclass(frozen=True, slots=True)
class PragmaStmt(Statement):
    name: str
    value: Any = None
