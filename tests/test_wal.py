import tempfile
import unittest
from pathlib import Path
from chronosql.wal import WriteAheadLog


class WalTests(unittest.TestCase):
    def test_append_replay_and_truncate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "db.wal"
            wal = WriteAheadLog(p)
            e1 = wal.append("INSERT INTO t VALUES (1)")
            e2 = wal.append("UPDATE t SET x = ?", [2])
            self.assertEqual((e1.lsn, e2.lsn), (1, 2))
            reopened = WriteAheadLog(p)
            self.assertEqual(reopened.lsn, 2)
            self.assertEqual(len(reopened.read_all()), 2)
            reopened.truncate()
            self.assertEqual(reopened.read_all(), [])
