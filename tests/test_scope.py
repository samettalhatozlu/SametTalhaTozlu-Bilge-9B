"""Deterministic limits of the agent: no invented live data, no loops, no unread files."""

import unittest

from assistant import scope


class ScopeTest(unittest.TestCase):
    def test_fixed_answers(self) -> None:
        for q in ("Şu an İstanbul'da hava kaç derece?", "yarın hava nasıl", "Dolar kuru kaç?", "euro ne kadar", "Bugünkü haberleri özetle"):
            self.assertIn("İnternet erişimim kapalı", scope.fixed_answer(q) or "", q)
        for q in ("samet.txt dosyasını sil", "raporlar klasörünü siler misin?"):
            self.assertEqual(scope.fixed_answer(q), scope.NO_DELETE, q)
        self.assertEqual(scope.fixed_answer("Merhaba, neler yapabilirsin?"), scope.CAPABILITIES)

    def test_ordinary_requests_reach_the_model(self) -> None:
        for q in (
            "1000 TL'nin %10'u kaç eder?", "100 dolar 35 liradan kaç lira eder?", "hava.txt dosyasını oku",
            "İçinde 'hava durumu' geçen dosyaları bul", "dolar kuru notunu göster", "not.md oluştur ve içine 'eski kayıtları sil' yaz",
            "Türkiye'nin başkenti neresi?", "son haberler klasörünü listele",
        ):
            self.assertIsNone(scope.fixed_answer(q), q)

    def test_safe_first_call_only_reads(self) -> None:
        self.assertEqual(scope.safe_first_call("toplanti.md dosyasını oku")["arguments"], {"path": "toplanti.md"})
        self.assertEqual(scope.safe_first_call("raporlar/ocak.txt içinde ne yazıyor?")["arguments"], {"path": "raporlar/ocak.txt"})
        self.assertEqual(scope.safe_first_call("Burada ne var?")["name"], "list_files")
        for q in ("toplanti.md dosyasının adını not.md yap", "fikir.txt oluştur", "Türkiye'nin başkenti neresi?"):
            self.assertIsNone(scope.safe_first_call(q), q)

    def test_read_answer_shows_the_content(self) -> None:
        trace = [{"tool": "read_text_file", "is_error": False, "output": '{"path": "a.md", "truncated": false, "content": "Bütçe 5 TL"}'}]
        self.assertIn("Bütçe 5 TL", scope.with_content("a.md dosyası okundu.", "a.md özetle", trace))
        self.assertIn("içeriği", scope.with_content("İlk satır bütçe.", "a.md'de ne yazıyor?", trace))
        self.assertEqual(scope.with_content("Bütçe 5 TL olarak belirlenmiş.", "a.md'de bütçe ne kadar?", trace), "Bütçe 5 TL olarak belirlenmiş.")

    def test_follow_up_after_no_internet(self) -> None:
        h = [{"role": "assistant", "content": f"{scope.NO_INTERNET} {scope.CAPABILITIES}"}]
        self.assertTrue(scope.after_limit("Konum paylaşır mısınız?", "evet", h))
        self.assertTrue(scope.after_limit("İstanbul'daki hava durumu için konum?", "istanbul", h))
        self.assertIsNone(scope.after_limit("Ankara'dır.", "Türkiye'nin başkenti neresi?", h))
        self.assertIsNone(scope.after_limit("Konum?", "evet", []))

    def test_unasked_writes_are_dropped(self) -> None:
        call = {"name": "write_note", "arguments": {"path": "a.md", "content": "x"}}
        for q in ("gunluk.md'de neler yazmışım?", "a.md'yi kısaca anlat", "a.md'nin ismini b.md olarak değiştir", "a.md ne yazıyor?",
                  "a.md'yi arsiv klasörüne taşı", "Ankara hakkında iki cümle yaz.", "Müdürüme e-posta yaz"):
            self.assertTrue(scope.unasked_write(q, call), q)
        for q in ("a.md oluştur ve içine 'x' yaz", "a.md dosyasına x ekle", "şunu a.md olarak kaydet: x", "x diye not al",
                  "a.md diye dosya aç, içinde x yazsın", "x yazan bir a.md hazırla"):
            self.assertFalse(scope.unasked_write(q, call), q)
        self.assertEqual(scope.safe_first_call("gunluk.md'de neler yazmışım?")["name"], "read_text_file")

    def test_weather_and_clock_in_one_question(self) -> None:
        for q in ("istanbul esenyurt'ta hava kaç derece şu an ve saat kaç?",
                  'internete bağlan "istanbul esenyurt\'ta hava kaç derece şu an ve saat kaç?"'):
            answer = scope.fixed_answer(q) or ""
            self.assertIn("İnternet erişimim kapalı", answer, q)
            self.assertIn("Saat", answer, q)
        self.assertIsNone(scope.fixed_answer("internete nasıl bağlanırım?"))

    def test_sending_and_date(self) -> None:
        for q in ("Ahmet'e e-posta gönder", "Ablama WhatsApp'tan mesaj at.", "müdürüme mail atar mısın?"):
            self.assertEqual(scope.fixed_answer(q), scope.NO_SENDING, q)
        for q in ("Müdürüme cuma günü için izin isteyen kısa bir e-posta yaz.", "e-posta nasıl yazılır?", "Anneme doğum günü mesajı hazırla"):
            self.assertIsNone(scope.fixed_answer(q), q)
        for q in ("Bugün günlerden ne?", "saat kaç?", "bugün ayın kaçı"):
            self.assertIn("Saat", scope.fixed_answer(q) or "", q)
        self.assertIsNone(scope.fixed_answer("Saat kaçta kalkmalıyım ki 8 saat uyuyayım?"))

    def test_excuses_and_history(self) -> None:
        self.assertTrue(scope.is_excuse("Maalesef bu isteği karşılayacak bir araç bulunmuyor.", "plan hazırla"))
        self.assertFalse(scope.is_excuse("Küçük bir kafe için 5 isim önerisi: ...", "Küçük bir kafe için 5 isim öner."))
        h = [{"role": "user", "content": "x" * 3000}, {"role": "assistant", "content": "y" * 3000}]
        self.assertEqual(scope.recent(h), h[1:])

    def test_unfinished_step(self) -> None:
        made = {"tool": "create_folder", "arguments": {"path": "samet151226"}, "is_error": False}
        q = "samet151226 diye bir klasör oluştur ve içine readme.md dosyası oluşturup ekle ve onun da içine merhaba yaz"
        self.assertIn("samet151226/readme.md", scope.unfinished_step(q, [made]) or "")
        wrote = {"tool": "write_note", "arguments": {"path": "samet151226/readme.md", "content": "merhaba"}, "is_error": False}
        self.assertIsNone(scope.unfinished_step(q, [made, wrote]))
        self.assertIsNone(scope.unfinished_step(q, [{**made, "approved": False}]))
        self.assertIn("taşı", scope.unfinished_step("'yedek' klasörü oluştur ve a.txt dosyasını oraya taşı", [made]) or "")
        for q in ("a.md dosyasını özetle", "'arsiv' klasörü oluştur", "Müdürüme e-posta yaz", "a.md'de ne yazıyor?"):
            self.assertIsNone(scope.unfinished_step(q, []), q)

    def test_stuck(self) -> None:
        h = [{"role": "user", "content": "x"}, {"role": "assistant", "content": "Konum nedir?"}]
        self.assertTrue(scope.is_stuck("konum nedir? ", "istanbul", h))
        self.assertTrue(scope.is_stuck("Dolar kuru kaç?", "dolar kuru kaç?", []))
        self.assertFalse(scope.is_stuck("Ankara", "Başkent?", h))


if __name__ == "__main__":
    unittest.main()
