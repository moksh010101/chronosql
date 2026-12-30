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
