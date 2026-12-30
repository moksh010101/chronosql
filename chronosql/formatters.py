"""Output formatters for QueryResult (ASCII table, Markdown, CSV, JSON, JSONL, vertical)."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from .executor import QueryResult


def _cell(val: Any) -> str:
    return "NULL" if val is None else str(val)
