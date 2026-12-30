import unittest
from chronosql.database import Database
from chronosql.errors import SchemaError


class AlterAndErrorTests(unittest.TestCase):
    def test_alter_table_add_column_and_rename(self) -> None:
        db = Database()
        db.execute("CREATE TABLE t (id INT PRIMARY KEY)")
        db.execute("INSERT INTO t VALUES (1)")
        db.execute("ALTER TABLE t ADD COLUMN status TEXT DEFAULT 'open'")
        self.assertEqual(db.execute("SELECT status FROM t").rows, [("open",)])
        db.execute("ALTER TABLE t RENAME TO tickets")
        self.assertEqual(db.table_names(), ["tickets"])
        with self.assertRaises(SchemaError):
            db.execute("SELECT * FROM t")
