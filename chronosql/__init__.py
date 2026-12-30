"""chronosql — zero-dependency embedded Python SQL engine."""

from .database import Database
from .errors import (
    ChronoSQLError,
    ConstraintError,
    ExecutionError,
    LexError,
    ParseError,
    SchemaError,
    SQLTypeError,
    TransactionError,
)
from .executor import QueryResult
from .formatters import format_result
from .lexer import tokenize
from .parser import parse_sql

__version__ = "1.0.0"

__all__ = [
    "ChronoSQLError",
    "ConstraintError",
    "Database",
    "ExecutionError",
    "LexError",
    "ParseError",
    "QueryResult",
    "SQLTypeError",
    "SchemaError",
    "TransactionError",
    "format_result",
    "parse_sql",
    "tokenize",
]
