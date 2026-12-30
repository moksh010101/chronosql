import unittest
from chronosql.errors import ConstraintError
from chronosql.indexes import SortedIndex


class IndexesTests(unittest.TestCase):
    def test_eq_range_prefix_and_unique(self) -> None:
        idx = SortedIndex("idx_name", "users", "name", unique=True)
        idx.insert("alice", 1)
        idx.insert("alina", 2)
        idx.insert("bob", 3)
        self.assertEqual(idx.lookup_eq("alice"), [1])
        self.assertEqual(idx.lookup_prefix("ali"), [1, 2])
        self.assertEqual(idx.lookup_range(low="alice", high="bob", high_inclusive=False), [1, 2])
        with self.assertRaises(ConstraintError):
            idx.insert("alice", 4)
        idx.remove("alice", 1)
        self.assertEqual(idx.lookup_eq("alice"), [])
        self.assertEqual(idx.stats().entries, 2)
