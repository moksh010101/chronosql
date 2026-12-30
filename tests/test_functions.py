import unittest
from chronosql.functions import call_scalar, compute_aggregate


class FunctionsTests(unittest.TestCase):
    def test_scalar_and_aggregates(self) -> None:
        self.assertEqual(call_scalar("UPPER", ["sql"]), "SQL")
        self.assertEqual(call_scalar("SUBSTR", ["chronosql", 1, 6]), "chrono")
        self.assertEqual(call_scalar("COALESCE", [None, None, "ok"]), "ok")
        self.assertEqual(call_scalar("ABS", [-7]), 7)
        self.assertEqual(compute_aggregate("COUNT", [1, None, 2, 2], distinct=True), 2)
        self.assertEqual(compute_aggregate("SUM", [10, 20, 30]), 60)
        self.assertEqual(compute_aggregate("AVG", [10, 20]), 15.0)
        self.assertEqual(compute_aggregate("GROUP_CONCAT", ["a", "b"]), "a,b")
