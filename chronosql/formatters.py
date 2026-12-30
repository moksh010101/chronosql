"""Output formatters for QueryResult (ASCII table, Markdown, CSV, JSON, JSONL, vertical)."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from .executor import QueryResult


def _cell(val: Any) -> str:
    return "NULL" if val is None else str(val)


def format_table(result: QueryResult) -> str:
    if not result.columns:
        return result.message or "(ok)"
    widths = [len(c) for c in result.columns]
    str_rows = [[_cell(v) for v in r] for r in result.rows]
    for r in str_rows:
        for i, cell in enumerate(r):
            widths[i] = max(widths[i], len(cell))
    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    hdr = "| " + " | ".join(c.ljust(widths[i]) for i, c in enumerate(result.columns)) + " |"
    body = ["| " + " | ".join(r[i].ljust(widths[i]) for i in range(len(widths))) + " |" for r in str_rows]
    return "\n".join([sep, hdr, sep, *body, sep])


def format_markdown(result: QueryResult) -> str:
    if not result.columns:
        return result.message or ""
    hdr = "| " + " | ".join(result.columns) + " |"
    sep = "| " + " | ".join("---" for _ in result.columns) + " |"
    body = ["| " + " | ".join(_cell(v) for v in r) + " |" for r in result.rows]
    return "\n".join([hdr, sep, *body])


def format_csv(result: QueryResult) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    if result.columns:
        writer.writerow(result.columns)
    for r in result.rows:
        writer.writerow(["" if v is None else v for v in r])
    return buf.getvalue().rstrip("\r\n")


def format_json(result: QueryResult) -> str:
    return json.dumps(result.as_dicts(), indent=2)


def format_jsonl(result: QueryResult) -> str:
    return "\n".join(json.dumps(d) for d in result.as_dicts())


def format_vertical(result: QueryResult) -> str:
    blocks: list[str] = []
    for idx, row in enumerate(result.rows, start=1):
        lines = [f"-[ RECORD {idx} ]-"]
        for c, v in zip(result.columns, row):
            lines.append(f"{c}: {_cell(v)}")
        blocks.append("\n".join(lines))
    return "\n".join(blocks)


def format_result(result: QueryResult, mode: str = "table") -> str:
    fmt = mode.lower()
    if fmt == "table":
        return format_table(result)
    if fmt == "markdown":
        return format_markdown(result)
    if fmt == "csv":
        return format_csv(result)
    if fmt == "json":
        return format_json(result)
    if fmt == "jsonl":
        return format_jsonl(result)
    if fmt == "vertical":
        return format_vertical(result)
    raise ValueError(f"Unknown output format: {mode}")
