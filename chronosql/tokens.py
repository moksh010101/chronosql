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
