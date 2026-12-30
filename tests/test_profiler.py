import unittest
from chronosql.database import Database
from chronosql.profiler import QueryProfiler


class ProfilerTests(unittest.TestCase):
    def test_records_query_timings(self) -> None:
        prof = QueryProfiler(Database())
        prof.execute("CREATE TABLE t (id INT PRIMARY KEY)")
        prof.execute("INSERT INTO t VALUES (1), (2)")
        res = prof.execute("SELECT * FROM t")
        self.assertEqual(res.rowcount, 2)
        st = prof.summary()
        self.assertEqual(st["queries"], 3)
        self.assertGreaterEqual(st["slowest_ms"], st["avg_ms"])
