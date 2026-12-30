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


    def _read_string(self, quote: str) -> Token:
        start = self._pos()
        self._advance()
        buf: list[str] = []
        raw_parts = [quote]
        while self.idx < self.n:
            ch = self._advance()
            raw_parts.append(ch)
            if ch == quote:
                if self._peek() == quote:
                    buf.append(quote)
                    raw_parts.append(self._advance())
                    continue
                return Token(TokenType.STRING, "".join(buf), "".join(raw_parts), start)
            if ch == "\\" and self.idx < self.n:
                esc = self._advance()
                raw_parts.append(esc)
                mapping = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "'": "'", '"': '"'}
                buf.append(mapping.get(esc, esc))
            else:
                buf.append(ch)
        raise LexError("Unterminated string literal", pos=start, sql=self.sql)


    def _read_quoted_ident(self, quote: str) -> Token:
        start = self._pos()
        self._advance()
        buf: list[str] = []
        while self.idx < self.n:
            ch = self._advance()
            if ch == quote:
                if self._peek() == quote:
                    buf.append(quote)
                    self._advance()
                    continue
                text = "".join(buf)
                return Token(TokenType.IDENT, text, f"{quote}{text}{quote}", start)
            buf.append(ch)
        raise LexError("Unterminated quoted identifier", pos=start, sql=self.sql)


    def _read_hex_number(self, start: SourcePos) -> Token:
        self._advance()  # 0
        self._advance()  # x/X
        digits: list[str] = []
        while self.idx < self.n and self._peek() in "0123456789abcdefABCDEF":
            digits.append(self._advance())
        if not digits:
            raise LexError("Invalid hexadecimal literal", pos=start, sql=self.sql)
        raw = "0x" + "".join(digits)
        return Token(TokenType.INT, int(raw, 16), raw, start)


    def _read_number(self) -> Token:
        start = self._pos()
        if self._peek() == "0" and self._peek(1) in ("x", "X"):
            return self._read_hex_number(start)
        parts: list[str] = []
        is_float = False
        while self.idx < self.n and self._peek().isdigit():
            parts.append(self._advance())
        if self._peek() == "." and self._peek(1).isdigit():
            is_float = True
            parts.append(self._advance())
            while self.idx < self.n and self._peek().isdigit():
                parts.append(self._advance())
        if self._peek() in ("e", "E"):
            is_float = True
            parts.append(self._advance())
            if self._peek() in ("+", "-"):
                parts.append(self._advance())
            exp_digits = []
            while self.idx < self.n and self._peek().isdigit():
                exp_digits.append(self._advance())
            if not exp_digits:
                raise LexError("Invalid scientific notation exponent", pos=start, sql=self.sql)
            parts.extend(exp_digits)
        raw = "".join(parts)
        return Token(TokenType.FLOAT if is_float else TokenType.INT, float(raw) if is_float else int(raw), raw, start)


    def _read_word(self) -> Token:
        start = self._pos()
        parts: list[str] = []
        while self.idx < self.n and (self._peek().isalnum() or self._peek() == "_"):
            parts.append(self._advance())
        raw = "".join(parts)
        upper = raw.upper()
        if upper == "TRUE":
            return Token(TokenType.BOOL, True, raw, start)
        if upper == "FALSE":
            return Token(TokenType.BOOL, False, raw, start)
        if upper == "NULL":
            return Token(TokenType.NULL, None, raw, start)
        if upper in KEYWORDS:
            return Token(TokenType.KEYWORD, upper, raw, start)
        return Token(TokenType.IDENT, raw, raw, start)


    def _read_param(self) -> Token:
        start = self._pos()
        ch = self._advance()
        if ch == "?":
            return Token(TokenType.PARAM_Q, "?", "?", start)
        parts: list[str] = []
        while self.idx < self.n and (self._peek().isalnum() or self._peek() == "_"):
            parts.append(self._advance())
        if not parts:
            raise LexError("Expected parameter name after ':'", pos=start, sql=self.sql)
        name = "".join(parts)
        return Token(TokenType.PARAM_NAME, name, ":" + name, start)


    def _read_symbol(self) -> Token:
        start = self._pos()
        two = self._peek() + self._peek(1)
        two_map = {
            "<=": TokenType.LTE,
            ">=": TokenType.GTE,
            "<>": TokenType.NEQ,
            "!=": TokenType.NEQ,
            "||": TokenType.CONCAT,
        }
        if two in two_map:
            self._advance()
            self._advance()
            return Token(two_map[two], two, two, start)
        ch = self._advance()
        one_map = {
            "+": TokenType.PLUS,
            "-": TokenType.MINUS,
            "*": TokenType.STAR,
            "/": TokenType.SLASH,
            "%": TokenType.PERCENT,
            "=": TokenType.EQ,
            "<": TokenType.LT,
            ">": TokenType.GT,
            "(": TokenType.LPAREN,
            ")": TokenType.RPAREN,
            ",": TokenType.COMMA,
            ".": TokenType.DOT,
            ";": TokenType.SEMICOLON,
        }
        kind = one_map.get(ch)
        if kind is None:
            raise LexError(f"Unexpected character: {ch!r}", pos=start, sql=self.sql)
        return Token(kind, ch, ch, start)


    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        while True:
            self._skip_ws_and_comments()
            if self.idx >= self.n:
                tokens.append(Token(TokenType.EOF, None, "", self._pos()))
                return tokens
            ch = self._peek()
            if ch == "'":
                tokens.append(self._read_string(ch))
            elif ch in ('"', "`"):
                tokens.append(self._read_quoted_ident(ch))
            elif ch.isdigit():
                tokens.append(self._read_number())
            elif ch.isalpha() or ch == "_":
                tokens.append(self._read_word())
            elif ch in ("?", ":"):
                tokens.append(self._read_param())
            else:
                tokens.append(self._read_symbol())


def tokenize(sql: str) -> list[Token]:
    """Convenience helper converting SQL text into positioned Tokens."""
    return Lexer(sql).tokenize()
