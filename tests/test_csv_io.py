import tempfile
import unittest
from pathlib import Path
from chronosql.csv_io import export_csv, import_csv
from chronosql.database import Database


class CsvIoTests(unittest.TestCase):
    def test_import_and_export_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.csv"
            dst = Path(tmp) / "out.csv"
            src.write_text("name,city\nAda,London\nGrace,NYC\n", encoding="utf-8")
            db = Database()
            inserted = import_csv(db, "people", src, create_if_missing=True)
            self.assertEqual(inserted, 2)
            exported = export_csv(db, "SELECT name, city FROM people ORDER BY name", dst)
            self.assertEqual(exported, 2)
            self.assertIn("Ada,London", dst.read_text(encoding="utf-8"))
