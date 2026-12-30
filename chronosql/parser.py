"""Recursive-descent SQL parser covering DDL, DML, SELECT, JOINs, set ops, and transactions."""

from __future__ import annotations

from .ast_nodes import (
    AlterTableStmt,
    BetweenExpr,
    BinaryOp,
    CaseWhen,
    CastExpr,
    ColumnDef,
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
    JoinClause,
    LikeExpr,
    Literal,
    OrderItem,
    Param,
    PragmaStmt,
    SelectItem,
    SelectStmt,
    SetOpStmt,
    Star,
    Statement,
    SubqueryExpr,
    TableRef,
    TransactionStmt,
    UnaryOp,
    UpdateStmt,
)
from .errors import ParseError
from .lexer import tokenize
from .tokens import Token, TokenType


class Parser:
    """Recursive-descent SQL parser operating over positioned Tokens."""

    def __init__(self, tokens: list[Token], sql: str = "") -> None:
        self.tokens = tokens
        self.sql = sql
        self.pos = 0
        self.param_idx = 0


    def _cur(self, offset: int = 0) -> Token:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def _advance(self) -> Token:
        tok = self._cur()
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def _match_kw(self, *names: str) -> Token | None:
        if self._cur().is_keyword(*names):
            return self._advance()
        return None

    def _expect_kw(self, *names: str) -> Token:
        tok = self._cur()
        if tok.is_keyword(*names):
            return self._advance()
        raise ParseError(f"Expected {'/'.join(names)}, got {tok.raw!r}", pos=tok.pos, sql=self.sql)

    def _match_type(self, kind: TokenType) -> Token | None:
        if self._cur().kind is kind:
            return self._advance()
        return None

    def _expect_type(self, kind: TokenType, label: str = "") -> Token:
        tok = self._cur()
        if tok.kind is kind:
            return self._advance()
        raise ParseError(f"Expected {label or kind.name}, got {tok.raw!r}", pos=tok.pos, sql=self.sql)

    def _expect_ident(self) -> str:
        tok = self._cur()
        if tok.kind in (TokenType.IDENT, TokenType.KEYWORD):
            self._advance()
            return str(tok.value)
        raise ParseError(f"Expected identifier, got {tok.raw!r}", pos=tok.pos, sql=self.sql)


    def parse_statements(self) -> list[Statement]:
        stmts: list[Statement] = []
        while self._cur().kind is not TokenType.EOF:
            while self._match_type(TokenType.SEMICOLON):
                pass
            if self._cur().kind is TokenType.EOF:
                break
            stmts.append(self.parse_statement())
            self._match_type(TokenType.SEMICOLON)
        return stmts

    def parse_statement(self) -> Statement:
        tok = self._cur()
        if tok.is_keyword("SELECT"):
            return self._parse_set_op()
        if tok.is_keyword("INSERT"):
            return self._parse_insert()
        if tok.is_keyword("UPDATE"):
            return self._parse_update()
        if tok.is_keyword("DELETE"):
            return self._parse_delete()
        if tok.is_keyword("CREATE"):
            return self._parse_create()
        if tok.is_keyword("DROP"):
            return self._parse_drop()
        if tok.is_keyword("ALTER"):
            return self._parse_alter()
        if tok.is_keyword("BEGIN", "COMMIT", "ROLLBACK", "SAVEPOINT", "RELEASE"):
            return self._parse_transaction()
        if tok.is_keyword("EXPLAIN"):
            self._advance()
            return ExplainStmt(statement=self.parse_statement())
        if tok.is_keyword("PRAGMA"):
            return self._parse_pragma()
        raise ParseError(f"Unexpected statement token: {tok.raw!r}", pos=tok.pos, sql=self.sql)


    def _parse_set_op(self) -> Statement:
        left: Statement = self._parse_select()
        while self._cur().is_keyword("UNION", "INTERSECT", "EXCEPT"):
            op = str(self._advance().value).upper()
            all_rows = bool(self._match_kw("ALL"))
            right = self._parse_select()
            left = SetOpStmt(op=op, left=left, right=right, all_rows=all_rows)
        return left


    def _parse_select(self) -> SelectStmt:
        self._expect_kw("SELECT")
        distinct = bool(self._match_kw("DISTINCT"))
        items = self._parse_select_items()
        source = None
        joins: list[JoinClause] = []
        if self._match_kw("FROM"):
            source = self._parse_table_ref()
            while self._cur().is_keyword("JOIN", "INNER", "LEFT", "RIGHT", "FULL", "CROSS"):
                joins.append(self._parse_join())
        where = self.parse_expr() if self._match_kw("WHERE") else None
        group_by: tuple[Expr, ...] = ()
        if self._match_kw("GROUP"):
            self._expect_kw("BY")
            gexprs = [self.parse_expr()]
            while self._match_type(TokenType.COMMA):
                gexprs.append(self.parse_expr())
            group_by = tuple(gexprs)
        having = self.parse_expr() if self._match_kw("HAVING") else None
        order_by = self._parse_order_by() if self._match_kw("ORDER") else ()
        limit = None
        offset = 0
        if self._match_kw("LIMIT"):
            limit = int(self._expect_type(TokenType.INT, "integer").value)
        if self._match_kw("OFFSET"):
            offset = int(self._expect_type(TokenType.INT, "integer").value)
        return SelectStmt(
            items=items,
            distinct=distinct,
            source=source,
            joins=tuple(joins),
            where=where,
            group_by=group_by,
            having=having,
            order_by=order_by,
            limit=limit,
            offset=offset,
        )


    def _parse_select_items(self) -> tuple[SelectItem, ...]:
        items: list[SelectItem] = []
        while True:
            if self._cur().kind is TokenType.STAR:
                self._advance()
                items.append(SelectItem(expr=Star()))
            else:
                expr = self.parse_expr()
                alias = None
                if self._match_kw("AS"):
                    alias = self._expect_ident()
                elif self._cur().kind is TokenType.IDENT:
                    alias = str(self._advance().value)
                items.append(SelectItem(expr=expr, alias=alias))
            if not self._match_type(TokenType.COMMA):
                break
        return tuple(items)


    def _parse_table_ref(self) -> TableRef:
        if self._match_type(TokenType.LPAREN):
            sub = self._parse_select()
            self._expect_type(TokenType.RPAREN, ")")
            alias = None
            if self._match_kw("AS"):
                alias = self._expect_ident()
            elif self._cur().kind is TokenType.IDENT:
                alias = str(self._advance().value)
            return TableRef(name=alias or "_sub", alias=alias, subquery=sub)
        name = self._expect_ident()
        alias = None
        if self._match_kw("AS"):
            alias = self._expect_ident()
        elif self._cur().kind is TokenType.IDENT:
            alias = str(self._advance().value)
        return TableRef(name=name, alias=alias)

    def _parse_join(self) -> JoinClause:
        jtype = "INNER"
        if self._match_kw("INNER"):
            jtype = "INNER"
        elif self._match_kw("LEFT"):
            self._match_kw("OUTER")
            jtype = "LEFT"
        elif self._match_kw("RIGHT"):
            self._match_kw("OUTER")
            jtype = "RIGHT"
        elif self._match_kw("FULL"):
            self._match_kw("OUTER")
            jtype = "FULL"
        elif self._match_kw("CROSS"):
            jtype = "CROSS"
        self._expect_kw("JOIN")
        tbl = self._parse_table_ref()
        on_expr = None
        if jtype != "CROSS" and self._match_kw("ON"):
            on_expr = self.parse_expr()
        return JoinClause(join_type=jtype, table=tbl, on=on_expr)

    def _parse_order_by(self) -> tuple[OrderItem, ...]:
        self._expect_kw("BY")
        items: list[OrderItem] = []
        while True:
            expr = self.parse_expr()
            desc = False
            if self._match_kw("DESC"):
                desc = True
            else:
                self._match_kw("ASC")
            items.append(OrderItem(expr=expr, descending=desc))
            if not self._match_type(TokenType.COMMA):
                break
        return tuple(items)


    def _parse_create(self) -> Statement:
        self._expect_kw("CREATE")
        if self._match_kw("TABLE"):
            if_not_exists = False
            if self._match_kw("IF"):
                self._expect_kw("NOT")
                self._expect_kw("EXISTS")
                if_not_exists = True
            name = self._expect_ident()
            self._expect_type(TokenType.LPAREN, "(")
            cols = [self._parse_column_def()]
            while self._match_type(TokenType.COMMA):
                if self._cur().kind is TokenType.RPAREN:
                    break
                cols.append(self._parse_column_def())
            self._expect_type(TokenType.RPAREN, ")")
            return CreateTableStmt(name=name, columns=tuple(cols), if_not_exists=if_not_exists)
        unique = bool(self._match_kw("UNIQUE"))
        self._expect_kw("INDEX")
        if_not_exists = False
        if self._match_kw("IF"):
            self._expect_kw("NOT")
            self._expect_kw("EXISTS")
            if_not_exists = True
        idx_name = self._expect_ident()
        self._expect_kw("ON")
        tbl_name = self._expect_ident()
        self._expect_type(TokenType.LPAREN, "(")
        col_name = self._expect_ident()
        self._expect_type(TokenType.RPAREN, ")")
        return CreateIndexStmt(name=idx_name, table=tbl_name, column=col_name, unique=unique, if_not_exists=if_not_exists)


    def _parse_column_def(self) -> ColumnDef:
        name = self._expect_ident()
        dtype = str(self._advance().value).upper()
        if self._match_type(TokenType.LPAREN):
            while self._cur().kind not in (TokenType.RPAREN, TokenType.EOF):
                self._advance()
            self._expect_type(TokenType.RPAREN, ")")
        pk = unique = not_null = auto_inc = False
        default = check = None
        while True:
            if self._match_kw("PRIMARY"):
                self._expect_kw("KEY")
                pk = True
            elif self._match_kw("UNIQUE"):
                unique = True
            elif self._match_kw("NOT"):
                if not self._match_type(TokenType.NULL):
                    self._expect_kw("NULL")
                not_null = True
            elif self._match_type(TokenType.NULL) or self._match_kw("NULL"):
                not_null = False
            elif self._match_kw("AUTO_INCREMENT", "AUTOINCREMENT"):
                auto_inc = True
            elif self._match_kw("DEFAULT"):
                default = self._parse_primary()
            elif self._match_kw("CHECK"):
                self._expect_type(TokenType.LPAREN, "(")
                check = self.parse_expr()
                self._expect_type(TokenType.RPAREN, ")")
            else:
                break
        return ColumnDef(
            name=name,
            data_type=dtype,
            primary_key=pk,
            unique=unique,
            not_null=not_null,
            auto_increment=auto_inc,
            default=default,
            check=check,
        )


    def _parse_drop(self) -> Statement:
        self._expect_kw("DROP")
        if self._match_kw("TABLE"):
            if_exists = False
            if self._match_kw("IF"):
                self._expect_kw("EXISTS")
                if_exists = True
            return DropTableStmt(name=self._expect_ident(), if_exists=if_exists)
        self._expect_kw("INDEX")
        if_exists = False
        if self._match_kw("IF"):
            self._expect_kw("EXISTS")
            if_exists = True
        return DropIndexStmt(name=self._expect_ident(), if_exists=if_exists)

    def _parse_alter(self) -> AlterTableStmt:
        self._expect_kw("ALTER")
        self._expect_kw("TABLE")
        name = self._expect_ident()
        if self._match_kw("ADD"):
            self._match_kw("COLUMN")
            return AlterTableStmt(name=name, action="ADD_COLUMN", column=self._parse_column_def())
        if self._match_kw("RENAME"):
            self._expect_kw("TO")
            return AlterTableStmt(name=name, action="RENAME_TABLE", new_name=self._expect_ident())
        raise ParseError("Unsupported ALTER TABLE action", pos=self._cur().pos, sql=self.sql)


    def _parse_returning(self) -> tuple[SelectItem, ...]:
        if self._match_kw("RETURNING"):
            return self._parse_select_items()
        return ()

    def _parse_insert(self) -> InsertStmt:
        self._expect_kw("INSERT")
        self._expect_kw("INTO")
        table = self._expect_ident()
        columns: tuple[str, ...] | None = None
        if self._match_type(TokenType.LPAREN):
            cols = [self._expect_ident()]
            while self._match_type(TokenType.COMMA):
                cols.append(self._expect_ident())
            self._expect_type(TokenType.RPAREN, ")")
            columns = tuple(cols)
        self._expect_kw("VALUES")
        rows: list[tuple[Expr, ...]] = []
        while True:
            self._expect_type(TokenType.LPAREN, "(")
            vals = [self.parse_expr()]
            while self._match_type(TokenType.COMMA):
                vals.append(self.parse_expr())
            self._expect_type(TokenType.RPAREN, ")")
            rows.append(tuple(vals))
            if not self._match_type(TokenType.COMMA):
                break
        return InsertStmt(table=table, columns=columns, rows=tuple(rows), returning=self._parse_returning())


    def _parse_update(self) -> UpdateStmt:
        self._expect_kw("UPDATE")
        table = self._expect_ident()
        self._expect_kw("SET")
        assigns: list[tuple[str, Expr]] = []
        while True:
            col = self._expect_ident()
            self._expect_type(TokenType.EQ, "=")
            val = self.parse_expr()
            assigns.append((col, val))
            if not self._match_type(TokenType.COMMA):
                break
        where = self.parse_expr() if self._match_kw("WHERE") else None
        return UpdateStmt(table=table, assignments=tuple(assigns), where=where, returning=self._parse_returning())

    def _parse_delete(self) -> DeleteStmt:
        self._expect_kw("DELETE")
        self._expect_kw("FROM")
        table = self._expect_ident()
        where = self.parse_expr() if self._match_kw("WHERE") else None
        return DeleteStmt(table=table, where=where, returning=self._parse_returning())


    def _parse_transaction(self) -> TransactionStmt:
        action = str(self._advance().value).upper()
        if action in ("BEGIN", "COMMIT"):
            self._match_kw("TRANSACTION")
            return TransactionStmt(action=action)
        if action == "ROLLBACK":
            self._match_kw("TRANSACTION")
            if self._match_kw("TO"):
                self._match_kw("SAVEPOINT")
                return TransactionStmt(action="ROLLBACK_TO", name=self._expect_ident())
            return TransactionStmt(action="ROLLBACK")
        if action == "SAVEPOINT":
            return TransactionStmt(action="SAVEPOINT", name=self._expect_ident())
        self._match_kw("SAVEPOINT")
        return TransactionStmt(action="RELEASE", name=self._expect_ident())

    def _parse_pragma(self) -> PragmaStmt:
        self._expect_kw("PRAGMA")
        name = self._expect_ident()
        val = None
        if self._match_type(TokenType.EQ):
            val = self._advance().value
        return PragmaStmt(name=name, value=val)


    def parse_expr(self) -> Expr:
        return self._parse_or()

    def _parse_or(self) -> Expr:
        left = self._parse_and()
        while self._match_kw("OR"):
            left = BinaryOp("OR", left, self._parse_and())
        return left

    def _parse_and(self) -> Expr:
        left = self._parse_not()
        while self._match_kw("AND"):
            left = BinaryOp("AND", left, self._parse_not())
        return left

    def _parse_not(self) -> Expr:
        if self._match_kw("NOT"):
            return UnaryOp("NOT", self._parse_not())
        return self._parse_comparison()


    def _parse_comparison(self) -> Expr:
        left = self._parse_add()
        if self._match_kw("IS"):
            neg = bool(self._match_kw("NOT"))
            if not self._match_type(TokenType.NULL):
                self._expect_kw("NULL")
            return IsNull(operand=left, negated=neg)
        negated = bool(self._match_kw("NOT"))
        if self._match_kw("IN"):
            self._expect_type(TokenType.LPAREN, "(")
            if self._cur().is_keyword("SELECT"):
                sub = self._parse_select()
                self._expect_type(TokenType.RPAREN, ")")
                return InExpr(operand=left, values=sub, negated=negated)
            vals = [self.parse_expr()]
            while self._match_type(TokenType.COMMA):
                vals.append(self.parse_expr())
            self._expect_type(TokenType.RPAREN, ")")
            return InExpr(operand=left, values=tuple(vals), negated=negated)
        if self._match_kw("BETWEEN"):
            low = self._parse_add()
            self._expect_kw("AND")
            high = self._parse_add()
            return BetweenExpr(operand=left, low=low, high=high, negated=negated)
        if self._cur().is_keyword("LIKE", "ILIKE"):
            kw = str(self._advance().value).upper()
            pat = self._parse_add()
            return LikeExpr(operand=left, pattern=pat, case_insensitive=(kw == "ILIKE"), negated=negated)
        if negated:
            raise ParseError("Expected IN, BETWEEN, or LIKE after NOT", pos=self._cur().pos, sql=self.sql)
        if self._cur().kind in (TokenType.EQ, TokenType.NEQ, TokenType.LT, TokenType.LTE, TokenType.GT, TokenType.GTE):
            op = str(self._advance().value)
            if op == "<>":
                op = "!="
            return BinaryOp(op, left, self._parse_add())
        return left


    def _parse_add(self) -> Expr:
        left = self._parse_mul()
        while self._cur().kind in (TokenType.PLUS, TokenType.MINUS, TokenType.CONCAT):
            op = str(self._advance().value)
            left = BinaryOp(op, left, self._parse_mul())
        return left

    def _parse_mul(self) -> Expr:
        left = self._parse_unary()
        while self._cur().kind in (TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            op = str(self._advance().value)
            left = BinaryOp(op, left, self._parse_unary())
        return left

    def _parse_unary(self) -> Expr:
        if self._match_type(TokenType.MINUS):
            return UnaryOp("-", self._parse_unary())
        if self._match_type(TokenType.PLUS):
            return self._parse_unary()
        return self._parse_primary()


    def _parse_primary(self) -> Expr:
        tok = self._cur()
        if tok.kind in (TokenType.INT, TokenType.FLOAT, TokenType.STRING, TokenType.BOOL, TokenType.NULL):
            self._advance()
            return Literal(tok.value)
        if tok.kind is TokenType.PARAM_Q:
            self._advance()
            key = self.param_idx
            self.param_idx += 1
            return Param(key)
        if tok.kind is TokenType.PARAM_NAME:
            self._advance()
            return Param(str(tok.value))
        if tok.is_keyword("CASE"):
            return self._parse_case()
        if tok.is_keyword("CAST"):
            return self._parse_cast()
        if tok.is_keyword("EXISTS"):
            self._advance()
            self._expect_type(TokenType.LPAREN, "(")
            sub = self._parse_select()
            self._expect_type(TokenType.RPAREN, ")")
            return ExistsExpr(subquery=sub)
        if tok.kind is TokenType.LPAREN:
            self._advance()
            if self._cur().is_keyword("SELECT"):
                sub = self._parse_select()
                self._expect_type(TokenType.RPAREN, ")")
                return SubqueryExpr(subquery=sub)
            expr = self.parse_expr()
            self._expect_type(TokenType.RPAREN, ")")
            return expr
        if tok.kind in (TokenType.IDENT, TokenType.KEYWORD):
            name = str(self._advance().value)
            if self._match_type(TokenType.LPAREN):
                distinct = bool(self._match_kw("DISTINCT"))
                args: list[Expr] = []
                if self._cur().kind is not TokenType.RPAREN:
                    if self._cur().kind is TokenType.STAR:
                        self._advance()
                        args.append(Star())
                    else:
                        args.append(self.parse_expr())
                        while self._match_type(TokenType.COMMA):
                            args.append(self.parse_expr())
                self._expect_type(TokenType.RPAREN, ")")
                return FuncCall(name=name.upper(), args=tuple(args), distinct=distinct)
            if self._match_type(TokenType.DOT):
                if self._match_type(TokenType.STAR):
                    return Star(table=name)
                col = self._expect_ident()
                return ColumnRef(name=col, table=name)
            return ColumnRef(name=name)
        raise ParseError(f"Unexpected expression token: {tok.raw!r}", pos=tok.pos, sql=self.sql)


    def _parse_case(self) -> CaseWhen:
        self._expect_kw("CASE")
        whens: list[tuple[Expr, Expr]] = []
        while self._match_kw("WHEN"):
            cond = self.parse_expr()
            self._expect_kw("THEN")
            res = self.parse_expr()
            whens.append((cond, res))
        else_expr = self.parse_expr() if self._match_kw("ELSE") else None
        self._expect_kw("END")
        return CaseWhen(whens=tuple(whens), else_expr=else_expr)

    def _parse_cast(self) -> CastExpr:
        self._expect_kw("CAST")
        self._expect_type(TokenType.LPAREN, "(")
        expr = self.parse_expr()
        self._expect_kw("AS")
        target = str(self._advance().value).upper()
        self._expect_type(TokenType.RPAREN, ")")
        return CastExpr(operand=expr, target_type=target)


def parse_sql(sql: str) -> list[Statement]:
    """Parse one or more semicolon-separated SQL statements."""
    tokens = tokenize(sql)
    return Parser(tokens, sql=sql).parse_statements()
