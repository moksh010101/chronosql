import unittest
from chronosql.errors import SQLTypeError
from chronosql.types import coerce_value, normalize_type, sql_and, sql_like_match, sql_not, sql_or


class TypesTests(unittest.TestCase):
    def test_coercion_and_three_valued_logic(self) -> None:
        self.assertEqual(normalize_type("varchar(255)"), "TEXT")
        self.assertEqual(coerce_value("42", "INT"), 42)
        self.assertIs(coerce_value("yes", "BOOLEAN"), True)
        self.assertIs(sql_and(False, None), False)
        self.assertIs(sql_and(True, None), None)
        self.assertIs(sql_or(True, None), True)
        self.assertIsNone(sql_not(None))
        self.assertTrue(sql_like_match("ChronoSQL", "chrono%", case_insensitive=True))
        with self.assertRaises(SQLTypeError):
            coerce_value("abc", "INTEGER")
