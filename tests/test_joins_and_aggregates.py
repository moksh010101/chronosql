import unittest
from chronosql.database import Database


class JoinsAndAggregatesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.db = Database()
        self.db.executescript("""
            CREATE TABLE customers (id INT PRIMARY KEY, name TEXT);
            CREATE TABLE orders (id INT PRIMARY KEY, cid INT, total REAL);
            INSERT INTO customers VALUES (1, 'Alice'), (2, 'Bob'), (3, 'Cara');
            INSERT INTO orders VALUES (10, 1, 25.0), (11, 1, 75.0), (12, 2, 40.0);
        """)

    def test_inner_and_left_join(self) -> None:
        inner = self.db.execute("SELECT c.name, o.total FROM customers c INNER JOIN orders o ON c.id = o.cid").rows
        self.assertEqual(len(inner), 3)
        left = self.db.execute("SELECT c.name, o.total FROM customers c LEFT JOIN orders o ON c.id = o.cid ORDER BY c.name").rows
        self.assertEqual(len(left), 4)
        self.assertIsNone(left[-1][1])

    def test_group_by_having(self) -> None:
        res = self.db.execute("SELECT cid, SUM(total) AS spend FROM orders GROUP BY cid HAVING SUM(total) >= 50").rows
        self.assertEqual(res, [(1, 100.0)])
