import unittest
from chronosql.errors import ChronoSQLError, ParseError, SourcePos, format_error_with_caret


class ErrorTests(unittest.TestCase):
    def test_source_pos_and_caret(self) -> None:
        err = ParseError("bad token", pos=SourcePos(1, 8), sql="SELECT @ FROM t")
        rendered = format_error_with_caret(err)
        self.assertIn("line 1, col 8", rendered)
        self.assertIn("^", rendered)
        self.assertIsInstance(err, ChronoSQLError)
