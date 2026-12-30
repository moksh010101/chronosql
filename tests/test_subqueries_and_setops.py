import unittest
from chronosql.database import Database


class SubquerySetOpTests(unittest.TestCase):
    def test_in_subquery_case_cast_and_setops(self) -> None:
        db = Database()
        db.executescript("""
            CREATE TABLE a (n INT);
            CREATE TABLE b (n INT);
            INSERT INTO a VALUES (1), (2), (3);
            INSERT INTO b VALUES (2), (3), (4);
        """)
        in_rows = db.execute("SELECT n FROM a WHERE n IN (SELECT n FROM b) ORDER BY n").rows
        self.assertEqual(in_rows, [(2,), (3,)])
        inter = db.execute("SELECT n FROM a INTERSECT SELECT n FROM b").rows
        self.assertEqual(sorted(inter), [(2,), (3,)])
        exc = db.execute("SELECT n FROM a EXCEPT SELECT n FROM b").rows
        self.assertEqual(exc, [(1,)])
        cased = db.execute("SELECT CASE WHEN CAST('10' AS INT) > 5 THEN 'big' ELSE 'small' END").rows
        self.assertEqual(cased, [("big",)])
