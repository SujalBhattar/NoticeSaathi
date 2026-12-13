import unittest

from utils.safety import escape_html_text


class PresentationSafetyTests(unittest.TestCase):
    def test_escapes_markup_and_quotes(self):
        self.assertEqual(
            escape_html_text('<img src=x onerror="alert(1)">'),
            '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;',
        )

    def test_converts_non_string_values(self):
        self.assertEqual(escape_html_text(2027), "2027")


if __name__ == "__main__":
    unittest.main()
