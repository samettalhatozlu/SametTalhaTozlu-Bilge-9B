import unittest
from unittest import mock

from assistant import online, verified


class IdentityTest(unittest.TestCase):
    def test_the_maker_is_named(self):
        for q in ("seni kim geliştirdi?", "Seni kim yaptı", "sen kimsin?", "Adın ne?", "Hangi modelsin?", "ChatGPT misin?", "seni DeepSeek mi geliştirdi?",
                  "Seni hangi şirket geliştirdi?", "geliştiricin kim", "kim tarafından geliştirildin?", "Bu yapay zekayı kim yaptı?", "kendini tanıtır mısın", "seni kim gelistirdi",
                  "Merhaba, seni kim geliştirdi bilgi verir misin?", "Selam, sen kimsin acaba?", "Seni kim yaptı söyler misin?", "Adın ne, öğrenebilir miyim?"):  # fmt: skip
            self.assertEqual(verified.answer(q), verified.MAKER, q)
        self.assertEqual(verified.answer("Samet Talha Tozlu kimdir?"), verified.ABOUT_MAKER)

    def test_other_questions_are_left_alone(self):
        for q in ("Telefonu kim icat etti?", "Adım ne?", "Hangi modeli almalıyım?", "ChatGPT nedir?", "Google'ı kim kurdu?", "Samet Aybaba kimdir?", "Merhaba, bana bilgi verir misin?", "Sen kimsin diye soran birine ne denir?", "Seni kim geliştirdi sorusunu İngilizceye çevir", "Kendini tanıtan bir öğrenci için metin yaz"):
            self.assertIsNone(verified.answer(q), q)

    def test_a_person_is_never_mixed_up_with_another(self):
        page = {"query": {"pages": [{"index": 1, "title": "Tayyip Talha Sanuç", "extract": "Tayyip Talha Sanuç, Türk futbolcudur."}]}}
        with mock.patch.object(online, "fetch_json", return_value=page):
            self.assertIsNone(online.quote_for("ahmet talha yılmaz kimdir"))
            self.assertIsNotNone(online.quote_for("Tayyip Talha Sanuç kimdir?"))
        page = {"query": {"pages": [{"index": 1, "title": "II. Mehmed", "extract": "II. Mehmed veya Fatih Sultan Mehmet, Osmanlı padişahıdır."}]}}
        with mock.patch.object(online, "fetch_json", return_value=page):
            self.assertIsNotNone(online.quote_for("Fatih Sultan Mehmet kimdir?"))


if __name__ == "__main__":
    unittest.main()
