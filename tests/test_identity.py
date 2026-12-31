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

    def test_everyday_ways_of_asking_the_name(self):
        for q in ("Adın neydi gardaş", "adın ne kanka", "Kanka sen kimsin ya", "hocam adınız neydi?", "ismin ne senin", "Adını söyler misin?", "ne senin adın", "abi seni kim yaptı",
                  "Gardaş sen hangi modelsin?", "lan sen kimsin", "Senin gerçek adın ne?", "sana ne diyeyim", "sen DeepSeek misin kanka",
                  "Kimin nesisin sen", "Hangi firmaya aitsin", "Seni yapanlar kim acaba merak ettim", "Kendinden biraz söz eder misin", "who made you", "What's your name?", "Arkandaki model ne"):  # fmt: skip
            self.assertEqual(verified.answer(q), verified.MAKER, q)
        for q in ("Kardeşimin adı ne olsun?", "Kanka adım ne olsun", "Kitabın adı neydi?", "Oğluma ne ad koyayım?", "Abim kim?"):
            self.assertIsNone(verified.answer(q), q)

    def test_the_model_never_poses_as_another_product(self):
        for reply in ("Benim adım DeepSeek! Size nasıl yardımcı olabilirim?", "Merhaba! Ben DeepSeek, size yardımcı olabilirim.", "Ben ChatGPT'yim.", "Adım Qwen.", "Ben bir Gemini modeliyim.",
                      "Ben OpenAI tarafından geliştirilen bir yapay zeka asistanıyım.", "Google tarafından eğitildim.", "Beni Alibaba Cloud geliştirdi.", "I am DeepSeek, an AI assistant.",
                      "DeepSeek şirketi tarafından geliştirilmiş bir dil modeliyim.", "Selam gardaş!\nBen DeepSeek.",
                      "Ben bir asistanıyım. DeepSeek tarafından geliştirildim ve size yardımcı olmak için buradayım!", "Ben DeepSeek değil, DeepSeek tarafından geliştirilen bir yapay zeka modeliyim."):  # fmt: skip
            self.assertTrue(verified.wrong_identity(reply, "naber"), reply)
        for reply in (verified.MAKER, verified.ABOUT_MAKER, "ChatGPT, OpenAI tarafından geliştirilen bir sohbet asistanıdır.", "Gemini, Google tarafından geliştirildi.", "Benim adım Ayşe, on yaşındayım.",
                      "Ben Google'da iş arıyorum.", "Adım Bilge, Ankara'da yaşıyorum.", "DeepSeek açık bir dil modelidir.", "Ben ChatGPT kullanıyorum.", "Beni en çok Google haritaları şaşırttı."):  # fmt: skip
            self.assertFalse(verified.wrong_identity(reply, "naber"), reply)
        self.assertFalse(verified.wrong_identity("My name is DeepSeek.", "Benim adım DeepSeek cümlesini İngilizceye çevir"))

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
