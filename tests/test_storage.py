import tempfile
import unittest
from pathlib import Path
from chronosql.errors import ConstraintError
from chronosql.storage import ColumnSchema, Table, TableSchema, load_database_snapshot, save_database_snapshot


class StorageTests(unittest.TestCase):
    def test_constraints_and_snapshot_roundtrip(self) -> None:
        schema = TableSchema("items", [
            ColumnSchema("id", "INTEGER", primary_key=True, auto_increment=True),
            ColumnSchema("code", "TEXT", unique=True, not_null=True),
            ColumnSchema("qty", "INTEGER", default=1, has_default=True),
        ])
        tbl = Table(schema)
        _, r1 = tbl.insert({"code": "A1"})
        self.assertEqual((r1["id"], r1["qty"]), (1, 1))
        with self.assertRaises(ConstraintError):
            tbl.insert({"code": "A1"})
        with self.assertRaises(ConstraintError):
            tbl.insert({"code": None})
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "snap.json"
            save_database_snapshot(p, {"items": tbl})
            restored = load_database_snapshot(p)
            self.assertEqual(len(restored["items"].rows), 1)
            self.assertEqual(restored["items"].find_index_for_column("code").lookup_eq("A1"), [1])
