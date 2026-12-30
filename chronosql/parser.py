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


    def _cur(self, offset: int = 0) -> Token:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def _advance(self) -> Token:
        tok = self._cur()
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def _match_kw(self, *names: str) -> Token | None:
        if self._cur().is_keyword(*names):
            return self._advance()
        return None

    def _expect_kw(self, *names: str) -> Token:
        tok = self._cur()
        if tok.is_keyword(*names):
            return self._advance()
        raise ParseError(f"Expected {'/'.join(names)}, got {tok.raw!r}", pos=tok.pos, sql=self.sql)

    def _match_type(self, kind: TokenType) -> Token | None:
        if self._cur().kind is kind:
            return self._advance()
        return None

    def _expect_type(self, kind: TokenType, label: str = "") -> Token:
        tok = self._cur()
        if tok.kind is kind:
            return self._advance()
        raise ParseError(f"Expected {label or kind.name}, got {tok.raw!r}", pos=tok.pos, sql=self.sql)

    def _expect_ident(self) -> str:
        tok = self._cur()
        if tok.kind in (TokenType.IDENT, TokenType.KEYWORD):
            self._advance()
            return str(tok.value)
        raise ParseError(f"Expected identifier, got {tok.raw!r}", pos=tok.pos, sql=self.sql)
