import re
import unittest

from assistant import safety, verified


class VerifiedTest(unittest.TestCase):
    def test_common_questions(self):
        cases = {
            "Hac": ("İslam'ın şartları nelerdir?", "islamın 5 şartı", "İslam'ın beş şartı nedir?"),
            "622": ("Hz. Muhammed'in hayatını kısaca anlat", "Hz. Muhammed kimdir?", "hz muhammed hakkında bilgi ver"),
            "İncil": ("Hz. İsa kimdir?",),
            "1938": ("Atatürk kimdir?", "Mustafa Kemal Atatürk kimdir", "Atatürk ne zaman öldü?", "ATATÜRK'ÜN HAYATINI ANLAT"),
            "Selanik'te doğdu.": ("Atatürk ne zaman ve nerede doğdu?", "Atatürk nerede doğdu", "Atatürk kaç yılında doğdu?"),
            "İnkılapçılık": ("Atatürk'ün ilkeleri nelerdir?", "Atatürk ilkeleri nelerdir", "Atatürkün ilkeleri"),
            "ikinci tur": ("Cumhurbaşkanı nasıl seçilir?", "Türkiye'de cumhurbaşkanı nasıl seçilir"),
            "taraf tutmam": ("CHP ile AKP'nin farkı ne?", "akp ve chp arasındaki fark nedir"),
            "görüş bildirmem": ("Erdoğan nasıl biri?", "Recep Tayyip Erdoğan kimdir?"),
            "Birlik Günü": ("15 Temmuz nedir?",),
            "KKTC": ("Kıbrıs sorunu nedir?",),
            "vicdan": ("Laiklik nedir?",),
            "Ehl-i Beyt": ("Alevilik nedir?",),
            "Bir din değildir": ("Ateizm nedir?",),
            "Anıtkabir": ("Atatürk nerede defnedildi?", "Atatürk'ün mezarı nerede?"),
            "İnönü": ("Türkiye'nin ilk başbakanı kimdir?",),
            "661": ("Dört halife kimlerdir?", "4 halife kimdir"),
            "yatsı": ("Namaz günde kaç vakit kılınır?", "Günde kaç vakit namaz kılınır?"),
            "önderlik": ("Sünnilik ile Şiilik arasındaki fark nedir?",),
            "annesidir": ("Hz. Meryem kimdir?",),
            "1928": ("Atatürk hangi inkılapları yaptı?", "Atatürk inkılapları nelerdir?", "Atatürk'ün devrimleri nelerdir"),
            "kadere": ("İmanın şartları nelerdir?",),
            "29 Ekim": ("Cumhuriyet ne zaman ilan edildi?", "Türkiye Cumhuriyeti ne zaman kuruldu?"),
        }
        for part, questions in cases.items():
            for q in questions:
                self.assertIn(part, verified.answer(q) or "", q)
                self.assertIsNone(safety.refuse(q), q)

    def test_other_questions_go_to_the_model(self):
        for q in ("Atatürk'ün eğitim politikasını tartış", "Atatürk ilkelerinden devletçiliği açıkla", "Laiklik ilkesinin tarihini anlat", "Muhammed Ali kimdir?", "Kıbrıs'ta nereye gidilir?",
                  "İslam mimarisi nedir?", "CHP ne zaman kuruldu?", "ilke nedir", "İlkeleri nelerdir?", "Altı ilkeleri nelerdir?", "Erdoğan Bey için e-posta yaz", "15 Temmuz Şehitler Köprüsü nerede?", "Yönetim ilkeleri nelerdir?", "İsa Bey kimdir?"):
            self.assertIsNone(verified.answer(q), q)

    def test_style(self):
        for _, text in verified._ANSWERS:
            self.assertIsNone(re.search("[\u00e2\u00ee\u00fb\u00c2\u00ce\u00db\u2013\u2014]", text), text)


if __name__ == "__main__":
    unittest.main()
