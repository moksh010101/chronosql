import unittest
from chronosql.database import Database


class PredicatesAndJoinsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.db = Database()
        self.db.executescript("""
            CREATE TABLE users (id INT PRIMARY KEY, name TEXT, role TEXT);
            CREATE TABLE badges (id INT PRIMARY KEY, uid INT, label TEXT);
            INSERT INTO users VALUES (1, 'Alice', 'admin'), (2, 'Bob', 'user'), (3, 'Cara', NULL);
            INSERT INTO badges VALUES (10, 1, 'star'), (11, 99, 'orphan');
        """)

    def test_is_null_like_ilike_and_between(self) -> None:
        nulls = self.db.execute("SELECT name FROM users WHERE role IS NULL").rows
        self.assertEqual(nulls, [("Cara",)])
        not_null = self.db.execute("SELECT name FROM users WHERE role IS NOT NULL ORDER BY name").rows
        self.assertEqual(not_null, [("Alice",), ("Bob",)])
        ilike = self.db.execute("SELECT name FROM users WHERE name ILIKE 'ali%'").rows
        self.assertEqual(ilike, [("Alice",)])
        btw = self.db.execute("SELECT id FROM users WHERE id BETWEEN 1 AND 2 ORDER BY id").rows
        self.assertEqual(btw, [(1,), (2,)])

    def test_right_full_and_cross_joins(self) -> None:
        rj = self.db.execute("SELECT u.name, b.label FROM users u RIGHT JOIN badges b ON u.id = b.uid").rows
        self.assertEqual(len(rj), 2)
        fj = self.db.execute("SELECT u.name, b.label FROM users u FULL JOIN badges b ON u.id = b.uid").rows
        self.assertEqual(len(fj), 4)
        cj = self.db.execute("SELECT u.name, b.label FROM users u CROSS JOIN badges b").rows
        self.assertEqual(len(cj), 6)
