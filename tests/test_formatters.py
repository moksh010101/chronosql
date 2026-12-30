import json
import unittest
from chronosql.executor import QueryResult
from chronosql.formatters import format_result


class FormattersTests(unittest.TestCase):
    def test_all_output_modes(self) -> None:
        res = QueryResult(columns=["id", "name"], rows=[(1, "Alice"), (2, None)], rowcount=2)
        self.assertIn("| Alice", format_result(res, "table"))
        self.assertIn("| --- | --- |", format_result(res, "markdown"))
        self.assertIn("1,Alice", format_result(res, "csv"))
        self.assertEqual(json.loads(format_result(res, "json"))[0]["name"], "Alice")
        self.assertEqual(len(format_result(res, "jsonl").splitlines()), 2)
        self.assertIn("RECORD 1", format_result(res, "vertical"))
