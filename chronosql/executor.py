"""Query execution engine wiring parser, planner, storage, indexes, functions, and transactions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .ast_nodes import (
    AlterTableStmt,
    BetweenExpr,
    BinaryOp,
    CaseWhen,
    CastExpr,
    ColumnRef,
    CreateIndexStmt,
    CreateTableStmt,
    DeleteStmt,
    DropIndexStmt,
    DropTableStmt,
    ExistsExpr,
    ExplainStmt,
    Expr,
    FuncCall,
    InExpr,
    InsertStmt,
    IsNull,
    LikeExpr,
    Literal,
    Param,
    PragmaStmt,
    SelectItem,
    SelectStmt,
    SetOpStmt,
    Star,
    Statement,
    SubqueryExpr,
    TransactionStmt,
    UnaryOp,
    UpdateStmt,
)
from .errors import ExecutionError, SchemaError
from .functions import call_scalar, compute_aggregate, is_aggregate
from .planner import build_select_plan, format_plan, pick_index_hint
from .storage import ColumnSchema, Table, TableSchema
from .transactions import TransactionManager
from .types import coerce_value, compare_values, normalize_type, sort_key, sql_and, sql_like_match, sql_not, sql_or


@dataclass(slots=True)
class QueryResult:
    """Structured result returned by every SQL statement."""

    columns: list[str] = field(default_factory=list)
    rows: list[tuple[Any, ...]] = field(default_factory=list)
    rowcount: int = 0
    message: str = ""

    def as_dicts(self) -> list[dict[str, Any]]:
        return [dict(zip(self.columns, r)) for r in self.rows]


def _contains_aggregate(expr: Expr) -> bool:
    if isinstance(expr, FuncCall):
        return is_aggregate(expr.name) or any(_contains_aggregate(a) for a in expr.args)
    if isinstance(expr, BinaryOp):
        return _contains_aggregate(expr.left) or _contains_aggregate(expr.right)
    if isinstance(expr, UnaryOp):
        return _contains_aggregate(expr.operand)
    if isinstance(expr, CaseWhen):
        return any(_contains_aggregate(c) or _contains_aggregate(v) for c, v in expr.whens) or (
            expr.else_expr is not None and _contains_aggregate(expr.else_expr)
        )
    return False


def _expr_label(item: SelectItem, idx: int) -> str:
    if item.alias:
        return item.alias
    if isinstance(item.expr, ColumnRef):
        return item.expr.name
    if isinstance(item.expr, FuncCall):
        return f"{item.expr.name.lower()}_{idx}"
    return f"col_{idx}"


class Executor:
    """Executes parsed chronosql AST statements against in-memory tables."""

    def __init__(self, tables: dict[str, Table], txn: TransactionManager) -> None:
        self.tables = tables
        self.txn = txn
        self.params: dict[str | int, Any] = {}

    def _get_table(self, name: str) -> Table:
        for k, tbl in self.tables.items():
            if k.lower() == name.lower():
                return tbl
        raise SchemaError(f"Unknown table: {name}")

    def execute(self, stmt: Statement, params: dict[str | int, Any] | None = None) -> QueryResult:
        self.params = params or {}
        if isinstance(stmt, CreateTableStmt):
            return self._exec_create_table(stmt)
        if isinstance(stmt, DropTableStmt):
            return self._exec_drop_table(stmt)
        if isinstance(stmt, AlterTableStmt):
            return self._exec_alter_table(stmt)
        if isinstance(stmt, CreateIndexStmt):
            return self._exec_create_index(stmt)
        if isinstance(stmt, DropIndexStmt):
            return self._exec_drop_index(stmt)
        if isinstance(stmt, InsertStmt):
            return self._exec_insert(stmt)
        if isinstance(stmt, UpdateStmt):
            return self._exec_update(stmt)
        if isinstance(stmt, DeleteStmt):
            return self._exec_delete(stmt)
        if isinstance(stmt, SelectStmt):
            return self._exec_select(stmt)
        if isinstance(stmt, SetOpStmt):
            return self._exec_set_op(stmt)
        if isinstance(stmt, TransactionStmt):
            return self._exec_transaction(stmt)
        if isinstance(stmt, ExplainStmt):
            return self._exec_explain(stmt)
        if isinstance(stmt, PragmaStmt):
            return self._exec_pragma(stmt)
        raise ExecutionError(f"Unsupported statement: {type(stmt).__name__}")


    def _exec_create_table(self, stmt: CreateTableStmt) -> QueryResult:
        if any(k.lower() == stmt.name.lower() for k in self.tables):
            if stmt.if_not_exists:
                return QueryResult(message=f"Table {stmt.name} already exists")
            raise SchemaError(f"Table already exists: {stmt.name}")
        cols: list[ColumnSchema] = []
        for cd in stmt.columns:
            has_def = cd.default is not None
            def_val = self._eval(cd.default, {}) if has_def else None
            cols.append(ColumnSchema(
                name=cd.name,
                data_type=normalize_type(cd.data_type),
                primary_key=cd.primary_key,
                unique=cd.unique,
                not_null=cd.not_null,
                auto_increment=cd.auto_increment,
                default=def_val,
                has_default=has_def,
            ))
        self.tables[stmt.name] = Table(TableSchema(name=stmt.name, columns=cols))
        self.txn.mark_dirty()
        return QueryResult(message=f"Created table {stmt.name}")

    def _exec_drop_table(self, stmt: DropTableStmt) -> QueryResult:
        for k in list(self.tables):
            if k.lower() == stmt.name.lower():
                del self.tables[k]
                self.txn.mark_dirty()
                return QueryResult(message=f"Dropped table {k}")
        if stmt.if_exists:
            return QueryResult(message=f"Table {stmt.name} does not exist")
        raise SchemaError(f"Unknown table: {stmt.name}")

    def _exec_alter_table(self, stmt: AlterTableStmt) -> QueryResult:
        tbl = self._get_table(stmt.name)
        if stmt.action == "ADD_COLUMN" and stmt.column is not None:
            cd = stmt.column
            has_def = cd.default is not None
            def_val = self._eval(cd.default, {}) if has_def else None
            tbl.add_column(ColumnSchema(
                name=cd.name,
                data_type=normalize_type(cd.data_type),
                primary_key=cd.primary_key,
                unique=cd.unique,
                not_null=cd.not_null,
                auto_increment=cd.auto_increment,
                default=def_val,
                has_default=has_def,
            ))
            self.txn.mark_dirty()
            return QueryResult(message=f"Added column {cd.name}")
        if stmt.action == "RENAME_TABLE" and stmt.new_name:
            old_key = tbl.schema.name
            tbl.schema.name = stmt.new_name
            del self.tables[old_key]
            self.tables[stmt.new_name] = tbl
            self.txn.mark_dirty()
            return QueryResult(message=f"Renamed table {old_key} to {stmt.new_name}")
        raise ExecutionError(f"Unsupported ALTER TABLE action: {stmt.action}")

    def _exec_create_index(self, stmt: CreateIndexStmt) -> QueryResult:
        tbl = self._get_table(stmt.table)
        if stmt.name in tbl.indexes and stmt.if_not_exists:
            return QueryResult(message=f"Index {stmt.name} already exists")
        tbl.create_index(stmt.name, stmt.column, unique=stmt.unique)
        self.txn.mark_dirty()
        return QueryResult(message=f"Created index {stmt.name}")

    def _exec_drop_index(self, stmt: DropIndexStmt) -> QueryResult:
        for tbl in self.tables.values():
            if stmt.name in tbl.indexes:
                tbl.drop_index(stmt.name)
                self.txn.mark_dirty()
                return QueryResult(message=f"Dropped index {stmt.name}")
        if stmt.if_exists:
            return QueryResult(message=f"Index {stmt.name} does not exist")
        raise SchemaError(f"Unknown index: {stmt.name}")


    def _exec_insert(self, stmt: InsertStmt) -> QueryResult:
        tbl = self._get_table(stmt.table)
        col_names = list(stmt.columns) if stmt.columns else tbl.schema.column_names()
        returned_rows: list[dict[str, Any]] = []
        for expr_row in stmt.rows:
            if len(expr_row) != len(col_names):
                raise ExecutionError(f"Expected {len(col_names)} values, got {len(expr_row)}")
            values = {col: self._eval(expr, {}) for col, expr in zip(col_names, expr_row)}
            _, inserted = tbl.insert(values)
            returned_rows.append(inserted)
        self.txn.mark_dirty()
        if stmt.returning:
            return self._project_returning(stmt.returning, returned_rows, tbl.schema.column_names())
        return QueryResult(rowcount=len(returned_rows), message=f"Inserted {len(returned_rows)} row(s)")

    def _exec_update(self, stmt: UpdateStmt) -> QueryResult:
        tbl = self._get_table(stmt.table)
        matched_ids = [rid for rid, row in tbl.rows.items() if stmt.where is None or self._eval(stmt.where, self._row_env(tbl.schema.name, row)) is True]
        updated_rows: list[dict[str, Any]] = []
        for rid in matched_ids:
            env = self._row_env(tbl.schema.name, tbl.rows[rid])
            updates = {col: self._eval(expr, env) for col, expr in stmt.assignments}
            _, new_row = tbl.update(rid, updates)
            updated_rows.append(new_row)
        self.txn.mark_dirty()
        if stmt.returning:
            return self._project_returning(stmt.returning, updated_rows, tbl.schema.column_names())
        return QueryResult(rowcount=len(updated_rows), message=f"Updated {len(updated_rows)} row(s)")

    def _exec_delete(self, stmt: DeleteStmt) -> QueryResult:
        tbl = self._get_table(stmt.table)
        matched_ids = [rid for rid, row in tbl.rows.items() if stmt.where is None or self._eval(stmt.where, self._row_env(tbl.schema.name, row)) is True]
        deleted_rows: list[dict[str, Any]] = []
        for rid in matched_ids:
            deleted_rows.append(tbl.delete(rid))
        self.txn.mark_dirty()
        if stmt.returning:
            return self._project_returning(stmt.returning, deleted_rows, tbl.schema.column_names())
        return QueryResult(rowcount=len(deleted_rows), message=f"Deleted {len(deleted_rows)} row(s)")

    def _project_returning(self, items: tuple[SelectItem, ...], rows: list[dict[str, Any]], cols_all: list[str]) -> QueryResult:
        cols: list[str] = []
        if len(items) == 1 and isinstance(items[0].expr, Star):
            cols = cols_all
            out = [tuple(r.get(c) for c in cols) for r in rows]
        else:
            cols = [_expr_label(it, i) for i, it in enumerate(items)]
            out = [tuple(self._eval(it.expr, r) for it in items) for r in rows]
        return QueryResult(columns=cols, rows=out, rowcount=len(out))


    @staticmethod
    def _row_env(alias: str, row: dict[str, Any]) -> dict[str, Any]:
        env = dict(row)
        for k, v in row.items():
            env[f"{alias}.{k}"] = v
        return env

    def _scan_table_ref(self, ref_name: str, alias: str, where: Expr | None, subquery: SelectStmt | None) -> tuple[list[str], list[dict[str, Any]]]:
        if subquery is not None:
            res = self._exec_select(subquery)
            envs = [self._row_env(alias, dict(zip(res.columns, r))) for r in res.rows]
            return res.columns, envs
        tbl = self._get_table(ref_name)
        hint = pick_index_hint(tbl, where)
        if hint is not None:
            idx = tbl.indexes[hint.index_name]
            rids = idx.lookup_eq(hint.low) if hint.kind == "eq" else idx.lookup_range(
                low=hint.low,
                low_inclusive=hint.low_inclusive,
                high=hint.high,
                high_inclusive=hint.high_inclusive,
            )
            envs = [self._row_env(alias, tbl.rows[rid]) for rid in rids if rid in tbl.rows]
        else:
            envs = [self._row_env(alias, row) for row in tbl.rows.values()]
        return tbl.schema.column_names(), envs


    def _apply_join(self, left_cols: list[str], left_rows: list[dict[str, Any]], right_cols: list[str], right_rows: list[dict[str, Any]], join_type: str, on_expr: Expr | None) -> tuple[list[str], list[dict[str, Any]]]:
        out: list[dict[str, Any]] = []
        right_matched: set[int] = set()
        for lr in left_rows:
            matched_any = False
            for r_idx, rr in enumerate(right_rows):
                merged = dict(lr)
                merged.update(rr)
                cond = True if (join_type == "CROSS" or on_expr is None) else (self._eval(on_expr, merged) is True)
                if cond:
                    out.append(merged)
                    matched_any = True
                    right_matched.add(r_idx)
            if not matched_any and join_type in ("LEFT", "FULL"):
                merged = dict(lr)
                for rc in right_cols:
                    merged.setdefault(rc, None)
                out.append(merged)
        if join_type in ("RIGHT", "FULL"):
            for r_idx, rr in enumerate(right_rows):
                if r_idx not in right_matched:
                    merged = {lc: None for lc in left_cols}
                    merged.update(rr)
                    out.append(merged)
        combined = list(dict.fromkeys([*left_cols, *right_cols]))
        return combined, out


    def _exec_select(self, stmt: SelectStmt) -> QueryResult:
        if stmt.source is None:
            cols = [_expr_label(it, i) for i, it in enumerate(stmt.items)]
            row = tuple(self._eval(it.expr, {}) for it in stmt.items)
            return QueryResult(columns=cols, rows=[row], rowcount=1)
        src_alias = stmt.source.alias or stmt.source.name
        cols_all, rows = self._scan_table_ref(stmt.source.name, src_alias, stmt.where if not stmt.joins else None, stmt.source.subquery)
        for j in stmt.joins:
            j_alias = j.table.alias or j.table.name
            r_cols, r_rows = self._scan_table_ref(j.table.name, j_alias, None, j.table.subquery)
            cols_all, rows = self._apply_join(cols_all, rows, r_cols, r_rows, j.join_type, j.on)
        if stmt.where is not None:
            rows = [r for r in rows if self._eval(stmt.where, r) is True]
        has_agg = any(_contains_aggregate(it.expr) for it in stmt.items) or bool(stmt.group_by)
        if has_agg:
            cols, out_rows = self._exec_grouped(stmt, rows)
        else:
            cols, out_rows = self._exec_projected(stmt, rows, cols_all)
        if stmt.distinct:
            seen: set[tuple[Any, ...]] = set()
            deduped: list[tuple[Any, ...]] = []
            for r in out_rows:
                key = tuple(sort_key(v) for v in r)
                if key not in seen:
                    seen.add(key)
                    deduped.append(r)
            out_rows = deduped
        if stmt.order_by:
            for item in reversed(stmt.order_by):
                def _key(entry: tuple[tuple[Any, ...], dict[str, Any]], it=item) -> Any:
                    return sort_key(self._eval(it.expr, entry[1]))
                if has_agg:
                    col_map = {c.lower(): i for i, c in enumerate(cols)}
                    if isinstance(item.expr, ColumnRef) and item.expr.name.lower() in col_map:
                        ci = col_map[item.expr.name.lower()]
                        out_rows.sort(key=lambda r, idx=ci: sort_key(r[idx]), reverse=item.descending)
                else:
                    paired = list(zip(out_rows, rows))
                    paired.sort(key=_key, reverse=item.descending)
                    out_rows = [p[0] for p in paired]
                    rows = [p[1] for p in paired]
        if stmt.offset:
            out_rows = out_rows[stmt.offset :]
        if stmt.limit is not None:
            out_rows = out_rows[: stmt.limit]
        return QueryResult(columns=cols, rows=out_rows, rowcount=len(out_rows))

    def _exec_projected(self, stmt: SelectStmt, rows: list[dict[str, Any]], cols_all: list[str]) -> tuple[list[str], list[tuple[Any, ...]]]:
        expanded_cols: list[str] = []
        evaluators: list[tuple[str, Expr]] = []
        for i, item in enumerate(stmt.items):
            if isinstance(item.expr, Star):
                prefix = f"{item.expr.table}." if item.expr.table else None
                for c in cols_all:
                    expanded_cols.append(c)
                    evaluators.append((c, ColumnRef(c, table=item.expr.table if prefix else None)))
            else:
                lbl = _expr_label(item, i)
                expanded_cols.append(lbl)
                evaluators.append((lbl, item.expr))
        out = [tuple(self._eval(expr, r) for _, expr in evaluators) for r in rows]
        return expanded_cols, out

    def _exec_grouped(self, stmt: SelectStmt, rows: list[dict[str, Any]]) -> tuple[list[str], list[tuple[Any, ...]]]:
        groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
        if stmt.group_by:
            for r in rows:
                gkey = tuple(self._eval(e, r) for e in stmt.group_by)
                groups.setdefault(gkey, []).append(r)
        else:
            groups[()] = rows
        cols = [_expr_label(it, i) for i, it in enumerate(stmt.items)]
        out: list[tuple[Any, ...]] = []
        for g_rows in groups.values():
            if stmt.having is not None and self._eval_group(stmt.having, g_rows) is not True:
                continue
            out.append(tuple(self._eval_group(it.expr, g_rows) for it in stmt.items))
        return cols, out


    def _exec_set_op(self, stmt: SetOpStmt) -> QueryResult:
        left = self.execute(stmt.left, self.params)
        right = self.execute(stmt.right, self.params)
        l_rows = list(left.rows)
        r_rows = list(right.rows)
        if stmt.op == "UNION":
            combined = l_rows + r_rows
            if stmt.all_rows:
                return QueryResult(columns=left.columns, rows=combined, rowcount=len(combined))
            out = list(dict.fromkeys(combined))
            return QueryResult(columns=left.columns, rows=out, rowcount=len(out))
        r_set = set(r_rows)
        if stmt.op == "INTERSECT":
            out = [r for r in (l_rows if stmt.all_rows else dict.fromkeys(l_rows)) if r in r_set]
            return QueryResult(columns=left.columns, rows=out, rowcount=len(out))
        out = [r for r in (l_rows if stmt.all_rows else dict.fromkeys(l_rows)) if r not in r_set]
        return QueryResult(columns=left.columns, rows=out, rowcount=len(out))

    def _exec_transaction(self, stmt: TransactionStmt) -> QueryResult:
        if stmt.action == "BEGIN":
            self.txn.begin(self.tables)
            return QueryResult(message="Transaction started")
        if stmt.action == "COMMIT":
            self.txn.commit()
            return QueryResult(message="Transaction committed")
        if stmt.action == "ROLLBACK":
            self.txn.rollback(self.tables)
            return QueryResult(message="Transaction rolled back")
        if stmt.action == "ROLLBACK_TO":
            self.txn.rollback(self.tables, savepoint_name=stmt.name)
            return QueryResult(message=f"Rolled back to savepoint {stmt.name}")
        if stmt.action == "SAVEPOINT" and stmt.name:
            self.txn.savepoint(stmt.name, self.tables)
            return QueryResult(message=f"Created savepoint {stmt.name}")
        if stmt.action == "RELEASE" and stmt.name:
            self.txn.release(stmt.name)
            return QueryResult(message=f"Released savepoint {stmt.name}")
        raise ExecutionError(f"Unknown transaction action: {stmt.action}")

    def _exec_explain(self, stmt: ExplainStmt) -> QueryResult:
        if isinstance(stmt.statement, SelectStmt):
            lines = format_plan(build_select_plan(stmt.statement, self.tables))
            return QueryResult(columns=["plan"], rows=[(ln,) for ln in lines], rowcount=len(lines))
        return QueryResult(columns=["plan"], rows=[(f"EXECUTE {type(stmt.statement).__name__}",)], rowcount=1)

    def _exec_pragma(self, stmt: PragmaStmt) -> QueryResult:
        name = stmt.name.upper()
        if name == "TABLES":
            rows = [(n, len(t.rows)) for n, t in sorted(self.tables.items())]
            return QueryResult(columns=["table", "rows"], rows=rows, rowcount=len(rows))
        if name == "INDEXES":
            rows = [
                (idx.name, idx.table, idx.column, idx.unique, idx.stats().entries)
                for t in self.tables.values()
                for idx in t.indexes.values()
            ]
            return QueryResult(columns=["index", "table", "column", "unique", "entries"], rows=rows, rowcount=len(rows))
        if name == "TABLE_INFO" and isinstance(stmt.value, str):
            tbl = self._get_table(stmt.value)
            rows = [(c.name, c.data_type, c.primary_key, c.not_null, c.unique) for c in tbl.schema.columns]
            return QueryResult(columns=["name", "type", "pk", "not_null", "unique"], rows=rows, rowcount=len(rows))
        return QueryResult(columns=["pragma", "value"], rows=[(stmt.name, "ok")], rowcount=1)


    def _eval_group(self, expr: Expr, group_rows: list[dict[str, Any]]) -> Any:
        if isinstance(expr, FuncCall) and is_aggregate(expr.name):
            if len(expr.args) == 1 and isinstance(expr.args[0], Star):
                return compute_aggregate(expr.name, [1 for _ in group_rows], distinct=expr.distinct)
            vals = [self._eval(expr.args[0], r) for r in group_rows]
            return compute_aggregate(expr.name, vals, distinct=expr.distinct)
        if isinstance(expr, BinaryOp):
            return self._eval_binary(expr.op, self._eval_group(expr.left, group_rows), self._eval_group(expr.right, group_rows))
        if isinstance(expr, UnaryOp):
            v = self._eval_group(expr.operand, group_rows)
            return sql_not(v) if expr.op == "NOT" else (-v if v is not None else None)
        if isinstance(expr, FuncCall):
            return call_scalar(expr.name, [self._eval_group(a, group_rows) for a in expr.args])
        sample = group_rows[0] if group_rows else {}
        return self._eval(expr, sample)

    def _eval_binary(self, op: str, lv: Any, rv: Any) -> Any:
        if op == "AND":
            return sql_and(lv, rv)
        if op == "OR":
            return sql_or(lv, rv)
        if op == "||":
            return None if lv is None or rv is None else f"{lv}{rv}"
        if lv is None or rv is None:
            return None
        if op == "+":
            return lv + rv
        if op == "-":
            return lv - rv
        if op == "*":
            return lv * rv
        if op == "/":
            if rv == 0:
                raise ExecutionError("Division by zero")
            return lv / rv
        if op == "%":
            return lv % rv
        cmp_res = compare_values(lv, rv)
        if cmp_res is None:
            return None
        return {
            "=": cmp_res == 0,
            "!=": cmp_res != 0,
            "<": cmp_res < 0,
            "<=": cmp_res <= 0,
            ">": cmp_res > 0,
            ">=": cmp_res >= 0,
        }[op]

    def _eval(self, expr: Expr, env: dict[str, Any]) -> Any:
        if isinstance(expr, Literal):
            return expr.value
        if isinstance(expr, Param):
            if expr.key not in self.params:
                raise ExecutionError(f"Missing SQL parameter: {expr.key!r}")
            return self.params[expr.key]
        if isinstance(expr, ColumnRef):
            if expr.table:
                qkey = f"{expr.table}.{expr.name}"
                if qkey in env:
                    return env[qkey]
                lower = qkey.lower()
                for k, v in env.items():
                    if k.lower() == lower:
                        return v
            if expr.name in env:
                return env[expr.name]
            lower = expr.name.lower()
            for k, v in env.items():
                if k.lower() == lower:
                    return v
            raise ExecutionError(f"Unknown column: {expr.name}")
        if isinstance(expr, UnaryOp):
            v = self._eval(expr.operand, env)
            return sql_not(v) if expr.op == "NOT" else (None if v is None else -v)
        if isinstance(expr, BinaryOp):
            return self._eval_binary(expr.op, self._eval(expr.left, env), self._eval(expr.right, env))
        if isinstance(expr, IsNull):
            is_n = self._eval(expr.operand, env) is None
            return not is_n if expr.negated else is_n
        if isinstance(expr, InExpr):
            target = self._eval(expr.operand, env)
            if isinstance(expr.values, SelectStmt):
                sub_res = self._exec_select(expr.values)
                candidates = [r[0] for r in sub_res.rows]
            else:
                candidates = [self._eval(v, env) for v in expr.values]
            found = target is not None and target in candidates
            return not found if expr.negated else found
        if isinstance(expr, BetweenExpr):
            val = self._eval(expr.operand, env)
            lo = self._eval(expr.low, env)
            hi = self._eval(expr.high, env)
            if val is None or lo is None or hi is None:
                return None
            ok = compare_values(val, lo) >= 0 and compare_values(val, hi) <= 0
            return not ok if expr.negated else ok
        if isinstance(expr, LikeExpr):
            text = self._eval(expr.operand, env)
            pat = self._eval(expr.pattern, env)
            if text is None or pat is None:
                return None
            ok = sql_like_match(str(text), str(pat), case_insensitive=expr.case_insensitive)
            return not ok if expr.negated else ok
        if isinstance(expr, CaseWhen):
            for cond, res in expr.whens:
                if self._eval(cond, env) is True:
                    return self._eval(res, env)
            return self._eval(expr.else_expr, env) if expr.else_expr is not None else None
        if isinstance(expr, CastExpr):
            return coerce_value(self._eval(expr.operand, env), expr.target_type)
        if isinstance(expr, FuncCall):
            return call_scalar(expr.name, [self._eval(a, env) for a in expr.args])
        if isinstance(expr, SubqueryExpr):
            res = self._exec_select(expr.subquery)
            return res.rows[0][0] if res.rows else None
        if isinstance(expr, ExistsExpr):
            has = bool(self._exec_select(expr.subquery).rows)
            return not has if expr.negated else has
        raise ExecutionError(f"Unsupported expression: {type(expr).__name__}")
