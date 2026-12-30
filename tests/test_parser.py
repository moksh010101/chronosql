import unittest
from chronosql.ast_nodes import CreateTableStmt, ExplainStmt, SelectStmt, SetOpStmt
from chronosql.parser import parse_sql


class ParserTests(unittest.TestCase):
    def test_parses_ddl_select_setop_and_explain(self) -> None:
        stmts = parse_sql("""
            CREATE TABLE users (id INT PRIMARY KEY, name TEXT NOT NULL);
            SELECT DISTINCT name FROM users WHERE id BETWEEN 1 AND 10 ORDER BY name DESC LIMIT 5;
            SELECT name FROM users UNION ALL SELECT name FROM users;
            EXPLAIN SELECT * FROM users WHERE id = 1;
        """)
        self.assertIsInstance(stmts[0], CreateTableStmt)
        self.assertIsInstance(stmts[1], SelectStmt)
        self.assertIsInstance(stmts[2], SetOpStmt)
        self.assertIsInstance(stmts[3], ExplainStmt)
