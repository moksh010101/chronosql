"""Table schemas, constraints, row storage, indexes, and atomic JSON snapshots."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import ConstraintError, SchemaError
from .indexes import SortedIndex
from .types import coerce_value, normalize_type


@dataclass
class ColumnSchema:
    """Definition and constraints for a single table column."""

    name: str
    data_type: str
    primary_key: bool = False
    unique: bool = False
    not_null: bool = False
    auto_increment: bool = False
    default: Any = None
    has_default: bool = False
    check_expr_sql: str | None = None
