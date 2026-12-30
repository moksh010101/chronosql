import unittest
from chronosql.database import Database
from chronosql.parser import parse_sql
from chronosql.planner import build_select_plan, format_plan


class PlannerTests(unittest.TestCase):
    def test_uses_index_scan_for_indexed_predicate(self) -> None:
        db = Database()
        db.execute("CREATE TABLE users (id INT PRIMARY KEY, email TEXT UNIQUE, age INT)")
        stmt = parse_sql("SELECT * FROM users WHERE email = 'a@b.com'")[0]
        plan = build_select_plan(stmt, db.tables)
        self.assertIn("INDEX SCAN", plan.scan_type)
        text = "\n".join(format_plan(plan))
        self.assertIn("INDEX SCAN", text)
        stmt2 = parse_sql("SELECT * FROM users WHERE age > 20")[0]
        self.assertEqual(build_select_plan(stmt2, db.tables).scan_type, "SEQ SCAN")
