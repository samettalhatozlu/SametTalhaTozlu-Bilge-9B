import unittest

from assistant.online import plain_spelling


class QuoteSpellingTest(unittest.TestCase):
    def test_no_circumflex_long_dash_or_arabic_letters(self):
        self.assertEqual(plain_spelling("Sinan (Osmanlıca: معمار; y. 1490 \u2013 1588) veya Sin\u00e2n Ağa (قوجه), Kanun\u00ee d\u00e2hil"), "Sinan (y. 1490 - 1588) veya Sinan Ağa, Kanuni dahil")

    def test_other_text_is_unchanged(self):
        self.assertEqual(plain_spelling("Ankara (başkent), 1923'te."), "Ankara (başkent), 1923'te.")


if __name__ == "__main__":
    unittest.main()
