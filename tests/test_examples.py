import unittest
from pathlib import Path
from chronosql.database import Database

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


class ExamplesTests(unittest.TestCase):
    def test_all_example_sql_scripts_run(self) -> None:
        for sql_file in sorted(EXAMPLES_DIR.glob("*.sql")):
            db = Database()
            results = db.executescript(sql_file.read_text(encoding="utf-8"))
            self.assertGreater(len(results), 0, sql_file.name)
            self.assertGreater(len(results[-1].rows), 0, sql_file.name)
