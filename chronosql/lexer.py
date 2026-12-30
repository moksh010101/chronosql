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


    def _skip_ws_and_comments(self) -> None:
        while self.idx < self.n:
            ch = self._peek()
            if ch.isspace():
                self._advance()
            elif ch == "-" and self._peek(1) == "-":
                while self.idx < self.n and self._advance() != "\n":
                    pass
            elif ch == "/" and self._peek(1) == "*":
                start = self._pos()
                self._advance()
                self._advance()
                closed = False
                while self.idx < self.n:
                    if self._peek() == "*" and self._peek(1) == "/":
                        self._advance()
                        self._advance()
                        closed = True
                        break
                    self._advance()
                if not closed:
                    raise LexError("Unterminated block comment", pos=start, sql=self.sql)
            else:
                break
