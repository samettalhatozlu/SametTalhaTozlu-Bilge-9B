import json
import unittest

from assistant import grounded


def ask(query, content, path="satis.csv"):
    return grounded.answer(query, [{"tool": "read_text_file", "arguments": {"path": path}, "output": json.dumps({"path": path, "content": content})}])


class TableTest(unittest.TestCase):
    SALES = "gun,adet,tutar\nPazartesi,12,960\nSalı,9,1720\nÇarşamba,15,1200\n"

    def test_every_number_column_or_the_named_one(self):
        self.assertEqual(ask("En çok hangi gün satılmış?", self.SALES), "satis.csv dosyasına göre en yüksek adet: Çarşamba (15); en yüksek tutar: Salı (1720).")
        self.assertEqual(ask("Tutarı en düşük gün hangisi?", self.SALES), "satis.csv dosyasına göre en düşük tutar: Pazartesi (960).")

    def test_rows_that_share_a_label(self):
        sales = "ay,kategori,adet,tutar\nŞubat,Kahve,465,37200\nŞubat,Tatlı,410,41000\nMart,Kahve,510,40800\nMart,Tatlı,240,24000\n"
        self.assertEqual(ask("En yüksek tutar hangi ayda?", sales), "satis.csv dosyasına göre:\n\n- Tek satırda en yüksek tutar: Şubat, Tatlı (41000)\n- ay toplamına göre en yüksek tutar: Şubat (78200)")
        self.assertIn("kategori toplamına göre en düşük adet: Tatlı (650)", ask("Adedi en düşük kategori hangisi, adet olarak?", sales))
        step = [{"tool": "read_text_file", "arguments": {}, "output": json.dumps({"path": "a.csv", "content": sales})}]
        self.assertNotIn("Dosyada yazan", grounded.cited("Tutar hangi ayda arttı?", "Mart.", step))

    def test_count_and_sort(self):
        goods = "urun,fiyat,stok\nDefter,45,120\nKalem,15,300\nSilgi,8,75\n"
        self.assertEqual(ask("satis.csv dosyasında kaç ürün var?", goods), "satis.csv dosyasında 3 ürün var.")
        self.assertIn("en düşük stok: Silgi (75)", ask("Stoğu en az olan hangisi?", goods))
        self.assertTrue(ask("Ürünleri fiyata göre sırala", goods).endswith("1. Silgi: 8\n2. Kalem: 15\n3. Defter: 45"))
        self.assertIsNone(ask("Kaç müşteri var?", goods))

    def test_the_line_is_shown_with_the_answer(self):
        step = [{"tool": "read_text_file", "arguments": {}, "output": json.dumps({"path": "a.md", "content": "Tarih: 5 Ocak\nKarar: Teklif cuma günü gidecek."})}]
        self.assertTrue(grounded.cited("Teklif ne zaman gidecek?", "5 Ocak.", step).endswith("Dosyada yazan: “Karar: Teklif cuma günü gidecek.”"))
        self.assertEqual(grounded.cited("Bunu özetle", "Özet.", step), "Özet.")

    def test_unclear_tables_are_left_to_the_model(self):
        self.assertIsNone(ask("En çok hangi gün?", "gun,adet\nSalı,3\nSalı,4\n"))
        self.assertIsNone(ask("En çok hangi gün?", "2024,5\n2025,6\n"))
        self.assertIsNone(ask("Toplam kaç?", self.SALES))


if __name__ == "__main__":
    unittest.main()
