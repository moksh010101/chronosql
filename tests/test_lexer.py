import unittest
from chronosql.errors import LexError
from chronosql.lexer import tokenize
from chronosql.tokens import TokenType


class LexerTests(unittest.TestCase):
    def test_literals_params_comments(self) -> None:
        toks = tokenize("/* c */ SELECT 42, 3.14e2, 0x10, 'it''s', :name, ? -- end")
        kinds = [t.kind for t in toks[:-1]]
        self.assertEqual(kinds, [
            TokenType.KEYWORD, TokenType.INT, TokenType.COMMA, TokenType.FLOAT,
            TokenType.COMMA, TokenType.INT, TokenType.COMMA, TokenType.STRING,
            TokenType.COMMA, TokenType.PARAM_NAME, TokenType.COMMA, TokenType.PARAM_Q,
        ])
        self.assertEqual(toks[5].value, 16)
        self.assertEqual(toks[7].value, "it's")

    def test_unterminated_string_raises(self) -> None:
        with self.assertRaises(LexError):
            tokenize("SELECT 'unterminated")
