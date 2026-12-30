"""Token types, SQL keywords, and Token dataclass."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

from .errors import SourcePos


class TokenType(Enum):
    EOF = auto()
    IDENT = auto()
    KEYWORD = auto()
    INT = auto()
    FLOAT = auto()
    STRING = auto()
    BOOL = auto()
    NULL = auto()
    PARAM_Q = auto()
    PARAM_NAME = auto()

    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    PERCENT = auto()
    CONCAT = auto()
    EQ = auto()
    NEQ = auto()
    LT = auto()
    LTE = auto()
    GT = auto()
    GTE = auto()
    LPAREN = auto()
    RPAREN = auto()
    COMMA = auto()
    DOT = auto()
    SEMICOLON = auto()


@dataclass(frozen=True, slots=True)
class Token:
    """Immutable lexical token with exact source position."""

    kind: TokenType
    value: object
    raw: str
    pos: SourcePos

    def is_keyword(self, *names: str) -> bool:
        return self.kind is TokenType.KEYWORD and str(self.value).upper() in {n.upper() for n in names}
