from __future__ import annotations

import json
import unittest

from assistant.agent import truthful_answer
from assistant.corrections import CannotPropose, TooLongToEdit, correct
from assistant.grounded import answer
from assistant.scope import with_content

FILES = {"toplanti.md": "Teslim 25 Ocak", "harcamalar.csv": "ekim,820"}


def read(path: str) -> dict | None:
    return {"content": FILES[path], "truncated": False} if path in FILES else None


def note(path: str, content: str) -> dict:
    return {"name": "write_note", "arguments": {"path": path, "content": content}}


class CorrectionsTest(unittest.TestCase):
    def test_adding_keeps_the_old_text(self) -> None:
        call = correct("toplanti.md'nin sonuna 'Ali arandı' ekle", [note("toplanti.md", "Ali arandı")], [], read)[0]
        self.assertEqual(call["arguments"]["content"], "Teslim 25 Ocak\nAli arandı\n")
        long = lambda _p: {"content": "x", "truncated": True}
        with self.assertRaises(TooLongToEdit):
            correct("toplanti.md'ye 'a' ekle", [note("toplanti.md", "a")], [], long)

    def test_replacing_is_still_possible(self) -> None:
        call = note("toplanti.md", "Yeni")
        self.assertEqual(correct("toplanti.md içeriğini 'Yeni' olarak değiştir", [call], [], read), [call])

    def test_source_file_is_read_before_writing_about_it(self) -> None:
        q = "rapor.md oluştur, içine harcamalar.csv dosyasındaki toplamı yaz"
        call = note("rapor.md", "1500 TL")
        self.assertEqual(correct(q, [call], [], read)[0]["name"], "read_text_file")
        seen = [{"tool": "read_text_file", "arguments": {"path": "harcamalar.csv"}}]
        self.assertEqual(correct(q, [call], seen, read), [call])

    def test_a_file_is_not_made_as_a_folder(self) -> None:
        folder = lambda p: {"name": "create_folder", "arguments": {"path": p}}
        self.assertEqual(correct("wifi.txt dosyasına parola yok yaz", [folder("wifi.txt")], [], read), [])
        self.assertEqual(correct("Şunu fikir.md olarak kaydet: balkon", [folder("balkon")], [], read), [])
        self.assertEqual(correct("notlar klasörü aç, içine a.txt koy", [folder("notlar")], [], read), [folder("notlar")])
        got = correct("belgeler klasörünün içine 2027 klasörü aç", [folder("2027")], [], read)
        self.assertEqual(got[0]["arguments"]["path"], "belgeler/2027")

    def test_names_as_typed_and_no_move_for_an_addition(self) -> None:
        listing = {"name": "list_files", "arguments": {"path": "toplanti.md"}}
        self.assertEqual(correct("toplanti.md'de ne var?", [listing], [], read)[0]["name"], "read_text_file")
        self.assertEqual(correct("'x' notunu fatura.md'ye kaydet", [note("Fatura.md", "x")], [], read)[0]["arguments"]["path"], "fatura.md")
        move = {"name": "move_file", "arguments": {"source": "toplanti.md", "destination": "toplanti.md"}}
        self.assertEqual(correct("toplanti.md'nin sonuna peynir ekle", [move], [], read), [])

    def test_several_files_are_shown_as_they_are(self) -> None:
        t = lambda p, c: {"tool": "read_text_file", "arguments": {"path": p}, "output": json.dumps({"path": p, "content": c})}
        trace = [t("a.txt", "süt\nekmek"), t("b.txt", "elma")]
        got = with_content("sütmek " * 20, "a.txt ve b.txt dosyalarını oku", trace)
        self.assertIn("süt\nekmek", got)
        self.assertIn("elma", got)
        self.assertNotIn("sütmek", got)

    def test_a_move_is_not_undone(self) -> None:
        done = [{"tool": "move_file", "arguments": {"source": "a.txt", "destination": "arsiv/a.txt"}}]
        back = {"name": "move_file", "arguments": {"source": "arsiv/a.txt", "destination": "a.txt"}}
        self.assertEqual(correct("a.txt dosyasını 'arsiv' klasörüne taşı", [back], done, read), [])

    def test_part_of_a_file_is_replaced(self) -> None:
        move = {"name": "move_file", "arguments": {"source": "toplanti.md", "destination": "28 Ocak"}}
        before = ["toplanti.md dosyasında teslim tarihi ne zaman?"]
        wanted = [note("toplanti.md", "Teslim 28 Ocak")]
        self.assertEqual(correct("Peki o tarihi 28 Ocak olarak değiştir", [move], [], read, before), wanted)
        for q in ("toplanti.md dosyasında 25 Ocak yerine 28 Ocak yaz", "toplanti.md'deki 25 Ocak'ı 28 Ocak yap"):
            self.assertEqual(correct(q, [note("toplanti.md", "28 Ocak")], [], read), wanted)
        with self.assertRaises(CannotPropose):
            correct("onu güzel bir şey olarak değiştir", [move], [], read, before)

    def test_a_misspelt_name_is_the_typed_one(self) -> None:
        q = "ödevler.txt adında bir dosya oluştur, içine matematik yaz"
        self.assertEqual(correct(q, [note("ödevlar.txt", "matematik")], [], read), [note("ödevler.txt", "matematik")])
        self.assertEqual(correct(q, [note("plan.txt", "matematik")], [], read), [note("plan.txt", "matematik")])

    def test_answers_come_from_the_files(self) -> None:
        table = {"path": "h.csv", "content": "ay,tutar\nekim,820\nkasim,1140\n", "truncated": False}
        trace = [{"tool": "read_text_file", "arguments": {"path": "h.csv"}, "output": json.dumps(table)}]
        self.assertIn("kasim (1140)", answer("h.csv dosyasında en çok hangi ay harcamışım?", trace))
        self.assertIn("ekim (820)", answer("En az harcama hangi ayda?", trace))
        self.assertIsNone(answer("h.csv dosyasındaki toplam nedir?", trace))
        call = correct("Hangi dosyada pirinç yazıyor?", [], [], read)
        self.assertEqual(call, [{"name": "search_files", "arguments": {"query": "pirinç"}}])
        failed = [{"tool": "read_text_file", "arguments": {"path": "../x.txt"}, "is_error": True}]
        self.assertIn("klasörünün dışında", answer("../x.txt dosyasını oku", failed))

    def test_empty_file(self) -> None:
        call = correct("notlar.txt diye bir dosya oluştur", [note("notlar.txt", "oluşturuldu")], [], read)[0]
        self.assertEqual(call["arguments"]["content"], "")
        keep = note("a.txt", "merhaba")
        self.assertEqual(correct("a.txt oluştur ve içine merhaba yaz", [keep], [], read), [keep])

    def test_failed_change_is_not_reported_as_done(self) -> None:
        trace = [{"tool": "move_file", "arguments": {"source": "a.txt", "destination": "b.txt"}, "is_error": True}]
        answer = truthful_answer("a.txt dosyasının adı b.txt olarak değiştirildi.", trace)
        self.assertTrue(answer.startswith("İşlem yapılamadı"))
        self.assertNotIn("değiştirildi.", answer)

    def test_moving_into_a_new_folder(self) -> None:
        call = {"name": "move_file", "arguments": {"source": "a.txt", "destination": "arsiv"}}
        self.assertEqual(correct("a.txt dosyasını 'arsiv' klasörüne taşı", [call], [], read)[0]["arguments"]["destination"], "arsiv/a.txt")

    def test_rename(self) -> None:
        wrong = {"name": "create_folder", "arguments": {"path": "a.txt"}}
        got = correct("belgeler/a.txt dosyasının adını b.txt yap", [wrong], [], read)
        self.assertEqual(got, correct("belgeler/a.txt dosyasının adını b.txt yap", [], [], read))
        self.assertEqual(got, [{"name": "move_file", "arguments": {"source": "belgeler/a.txt", "destination": "belgeler/b.txt"}}])


if __name__ == "__main__":
    unittest.main()
