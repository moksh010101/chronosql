"""Exception hierarchy and source-location formatting for chronosql."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SourcePos:
    """1-indexed line and column location inside a SQL statement."""

    line: int
    col: int

    def __str__(self) -> str:
        return f"line {self.line}, col {self.col}"


class ChronoSQLError(Exception):
    """Base exception for all chronosql errors."""

    def __init__(self, message: str, *, pos: SourcePos | None = None, sql: str | None = None) -> None:
        self.message = message
        self.pos = pos
        self.sql = sql
        super().__init__(self.format_message())

    def format_message(self) -> str:
        if self.pos is None:
            return self.message
        return f"{self.message} ({self.pos})"


class LexError(ChronoSQLError):
    """Raised on invalid lexical tokens."""


class ParseError(ChronoSQLError):
    """Raised on SQL syntax errors."""


class SchemaError(ChronoSQLError):
    """Raised on invalid tables, columns, or schema definitions."""


class ConstraintError(ChronoSQLError):
    """Raised when PRIMARY KEY, UNIQUE, NOT NULL, or CHECK constraints fail."""


class ExecutionError(ChronoSQLError):
    """Raised during query execution failures."""


class TransactionError(ChronoSQLError):
    """Raised on invalid transaction or savepoint transitions."""


class SQLTypeError(ChronoSQLError):
    """Raised on incompatible SQL types or coercion failures."""


def format_error_with_caret(err: ChronoSQLError) -> str:
    """Render a SQL error with a caret pointer under the offending column."""
    if err.pos is None or not err.sql:
        return str(err)
    lines = err.sql.splitlines()
    if 1 <= err.pos.line <= len(lines):
        src_line = lines[err.pos.line - 1]
        caret = " " * max(0, err.pos.col - 1) + "^"
        return f"{err.format_message()}\n  {src_line}\n  {caret}"
    return err.format_message()
