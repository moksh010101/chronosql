"""Zero-dependency SQL lexer with line/column tracking."""

from __future__ import annotations

from .errors import LexError, SourcePos
from .tokens import KEYWORDS, Token, TokenType


class Lexer:
    """Scans a SQL string into a list of positioned Tokens."""

    def __init__(self, sql: str) -> None:
        self.sql = sql
        self.n = len(sql)
        self.idx = 0
        self.line = 1
        self.col = 1

    def _pos(self) -> SourcePos:
        return SourcePos(self.line, self.col)

    def _peek(self, offset: int = 0) -> str:
        pos = self.idx + offset
        return self.sql[pos] if pos < self.n else ""

    def _advance(self) -> str:
        ch = self.sql[self.idx]
        self.idx += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch
