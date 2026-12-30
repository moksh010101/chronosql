"""Recursive-descent SQL parser covering DDL, DML, SELECT, JOINs, set ops, and transactions."""

from __future__ import annotations

from .ast_nodes import (
    AlterTableStmt,
    BetweenExpr,
    BinaryOp,
    CaseWhen,
    CastExpr,
    ColumnDef,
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
    JoinClause,
    LikeExpr,
    Literal,
    OrderItem,
    Param,
    PragmaStmt,
    SelectItem,
    SelectStmt,
    SetOpStmt,
    Star,
    Statement,
    SubqueryExpr,
    TableRef,
    TransactionStmt,
    UnaryOp,
    UpdateStmt,
)
from .errors import ParseError
from .lexer import tokenize
from .tokens import Token, TokenType


class Parser:
    """Recursive-descent SQL parser operating over positioned Tokens."""

    def __init__(self, tokens: list[Token], sql: str = "") -> None:
        self.tokens = tokens
        self.sql = sql
        self.pos = 0
        self.param_idx = 0
