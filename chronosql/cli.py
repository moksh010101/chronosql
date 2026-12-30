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


def handle_dot_command(line: str, db: Database, state: dict[str, object]) -> bool:
    """Execute a REPL dot-command. Returns False to exit REPL."""
    parts = line.strip().split()
    cmd = parts[0].lower()
    if cmd in (".quit", ".exit"):
        return False
    if cmd == ".tables":
        print("\n".join(db.table_names()) or "(no tables)")
    elif cmd == ".schema":
        for name in db.table_names():
            cols = ", ".join(f"{c.name} {c.data_type}" for c in db.tables[name].schema.columns)
            print(f"CREATE TABLE {name} ({cols});")
    elif cmd == ".indexes":
        print(format_result(db.execute("PRAGMA indexes;"), str(state["mode"])))
    elif cmd == ".mode" and len(parts) > 1:
        state["mode"] = parts[1].lower()
        print(f"mode = {state['mode']}")
    elif cmd == ".timer":
        state["timer"] = not bool(state["timer"])
        print(f"timer = {state['timer']}")
    elif cmd == ".help":
        print(".tables .schema .indexes .mode <fmt> .timer .help .quit")
    else:
        print(f"Unknown dot command: {cmd}")
    return True


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="chronosql", description="Zero-dependency embedded SQL engine")
    p.add_argument("--db", help="Snapshot database file path")
    p.add_argument("-c", "--command", help="Execute a SQL command string")
    p.add_argument("-f", "--file", help="Execute a SQL script file")
    p.add_argument("--format", default="table", choices=["table", "markdown", "csv", "json", "jsonl", "vertical"])
    p.add_argument("--timing", action="store_true")
    p.add_argument("--readonly", action="store_true")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    db = Database(args.db, readonly=args.readonly)
    state: dict[str, object] = {"mode": args.format, "timer": args.timing}
    try:
        if args.command:
            t0 = time.perf_counter()
            res = db.execute(args.command)
            dt = (time.perf_counter() - t0) * 1000
            print(format_result(res, str(state["mode"])))
            if state["timer"]:
                print(f"Time: {dt:.2f} ms")
            return 0
        if args.file:
            script = Path(args.file).read_text(encoding="utf-8")
            for res in db.executescript(script):
                if res.columns:
                    print(format_result(res, str(state["mode"])))
            return 0
        print("chronosql REPL (.help for commands, .quit to exit)")
        while True:
            try:
                line = input("chronosql> ")
            except EOFError:
                break
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("."):
                if not handle_dot_command(stripped, db, state):
                    break
                continue
            t0 = time.perf_counter()
            res = db.execute(stripped)
            dt = (time.perf_counter() - t0) * 1000
            print(format_result(res, str(state["mode"])))
            if state["timer"]:
                print(f"Time: {dt:.2f} ms")
        return 0
    except ChronoSQLError as exc:
        print(format_error_with_caret(exc), file=sys.stderr)
        return 1
    finally:
        db.close()
