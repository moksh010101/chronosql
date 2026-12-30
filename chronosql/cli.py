"""Command-line interface and interactive dot-command REPL for chronosql."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Sequence

from .database import Database
from .errors import ChronoSQLError, format_error_with_caret
from .formatters import format_result
