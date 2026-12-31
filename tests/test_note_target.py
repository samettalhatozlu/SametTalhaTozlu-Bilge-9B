import unittest

from assistant.corrections import correct

ASK = "satis.csv dosyasını oku ve toplam tutarı ozet.md dosyasına yaz"
TRACE = [{"tool": "read_text_file", "arguments": {"path": "satis.csv"}, "output": "{}"}, {"tool": "calculate", "arguments": {"expression": "1+2"}, "output": '{"result": 2880}'}]


def note(path, content="gun,adet,tutar"):
    return {"name": "write_note", "arguments": {"path": path, "content": content}}


class NoteTargetTest(unittest.TestCase):
    def run_it(self, call, ask=ASK):
        return correct(ask, [call], TRACE, lambda _p: None)

    def test_the_file_that_is_only_read_is_never_written(self):
        self.assertEqual(self.run_it(note("satis.csv")), [note("ozet.md", "Toplam: 2880\n")])

    def test_the_calculated_total_is_written(self):
        self.assertEqual(self.run_it(note("ozet.md")), [note("ozet.md", "Toplam: 2880\n")])
        self.assertEqual(self.run_it(note("ozet.md", "Toplam tutar 2.880 TL")), [note("ozet.md", "Toplam tutar 2.880 TL")])

    def test_two_targets_are_both_allowed(self):
        self.assertEqual(len(self.run_it(note("a.txt", "Toplam 2880"), "Toplamı a.txt ve b.txt dosyalarına yaz")), 1)


if __name__ == "__main__":
    unittest.main()
