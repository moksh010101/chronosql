import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from chronosql.cli import main
from chronosql.database import Database


class CliAndDatabaseTests(unittest.TestCase):
    def test_params_returning_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test.snap"
            with Database(db_path) as db:
                db.execute("CREATE TABLE users (id INT PRIMARY KEY AUTO_INCREMENT, name TEXT)")
                ret = db.execute("INSERT INTO users (name) VALUES (:n) RETURNING id, name", {"n": "Ada"})
                self.assertEqual(ret.rows, [(1, "Ada")])
                db.executemany("INSERT INTO users (name) VALUES (?)", [("Bob",), ("Cara",)])
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main(["--db", str(db_path), "-c", "SELECT COUNT(*) AS c FROM users", "--format", "json"])
            self.assertEqual(code, 0)
            self.assertIn('"c": 3', buf.getvalue())
