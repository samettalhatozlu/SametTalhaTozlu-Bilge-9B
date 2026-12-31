# Kaynaklar, lisanslar ve atıflar

**Bilge ile geliştirilmiştir (Built with Bilge)**: https://bilge.gov.tr/license

SametTalhaTozlu-Bilge-9B, TÜBİTAK BİLGEM'in geliştirdiği `BILGEM-AI/Bilge-9B-base` modelinin değiştirilmiş bir türevidir.
Yapılan değişiklik: ham model üzerinde LoRA ince ayarı, ağırlıkların birleştirilmesi ve dağıtım için 4 bit nicemleme (GGUF Q4_K_M ve MLX 4 bit).
Bağımsız bir çalışmadır; TÜBİTAK veya TÜBİTAK BİLGEM tarafından onaylanmamış, sınanmamış ve desteklenmemektedir.

© 2026 Samet Talha Tozlu: uygulamanın özgün kodu ve arayüzü.

## Model ve eğitim verisi

| Bileşen | Kaynak | Lisans |
|---|---|---|
| Taban model | [BILGEM-AI/Bilge-9B-base](https://huggingface.co/BILGEM-AI/Bilge-9B-base) | bilge-community-1.0 |
| Genel talimat ve sohbet (15.200 satır; ayrıca 3.138 satırın yalnızca isteği, yanıtları Gemma 4 12B yazdı) | [zonay/turkish-instruct-50k](https://huggingface.co/datasets/zonay/turkish-instruct-50k) | Apache 2.0 |
| Genel talimat (3.739 satır) | [merterbak/Gokada-Instruct-TR](https://huggingface.co/datasets/merterbak/Gokada-Instruct-TR); kullanıcı sorularının bir bölümü [allenai/WildChat-4.8M](https://huggingface.co/datasets/allenai/WildChat-4.8M) kaynaklıdır | ODC-BY |
| Matematik (11.494 satır) | Sorular [malhajar/gsm8k-tr](https://huggingface.co/datasets/malhajar/gsm8k-tr) eğitim bölümünden veya Gemma 4 12B'den, çözümler Gemma 4 12B'den | MIT / Apache 2.0 |
| Günlük mantık soruları (3.307 satır) | [tau/commonsense_qa](https://huggingface.co/datasets/tau/commonsense_qa) eğitim bölümü; Türkçeye Gemma 4 12B ile çevrildi | MIT |
| Türkçe araç çağırma (1.745 satır) | [atasoglu/turkish-tool-calling-10k](https://huggingface.co/datasets/atasoglu/turkish-tool-calling-10k); hatalı satırlar elendi | MIT |
| İngilizce araç çağırma (1.500 satır) | [nvidia/Nemotron-Agentic-v1](https://huggingface.co/datasets/nvidia/Nemotron-Agentic-v1), `tool_calling`; istem biçimine dönüştürüldü ve süzüldü | CC BY 4.0 |
| Cümle çiftleri (549 satır) | [Tatoeba](https://tatoeba.org); yazar adları model sayfasındaki `TATOEBA_CREDITS.md` dosyasında | CC BY 2.0 FR |
| Bu proje için üretilen metinler (6.304 + 6.668 satır) | [google/gemma-4-12B-it](https://huggingface.co/google/gemma-4-12B-it) ve onun resmi 4 bit sürümü `google/gemma-4-12B-it-qat-w4a16-ct` ile yazıldı; araç çağrıları ve hesaplar kodla belirlendi | Apache 2.0 (öğretmen model) |
| Projenin önceki verisi (4.687 satır) | Bilge-9B ve Gemma 4 ile bu proje için üretildi | bilge-community-1.0 / Apache 2.0 |

Kaynak veriler süzüldü ve istem biçimine dönüştürüldü. Yukarıdaki sayılar hazırlanan veriyi gösterir;
2.048 belirteci aşan az sayıda satır eğitimde atlanmıştır.

Bilerek hiçbir kapalı ticari yapay zeka hizmetinin çıktısı eğitim hedefi olarak seçilmedi. Açık veri setlerinde sahiplerinin veri kartındaki kaynak beyanları esas alındı.

## Yalnızca test için kullanılanlar

[enescobann/bfcl-tr](https://huggingface.co/datasets/enescobann/bfcl-tr) ve aslı Berkeley Function-Calling Leaderboard (Apache 2.0); bu proje için yazılan TR50,
KOR60, KOR200, UYGULAMA40, KISA30 ve YENI150 (soruların bir bölümü bir dil modeliyle üretildi). Bu sorular eğitim verisinden süzüldü.

## Yazılım

Arayüzde paketlenen bütün kitaplıkların tam lisans metinleri: `ui/public/licenses/third-party.txt`.

| Bileşen | Lisans |
|---|---|
| React, Vite, Tailwind CSS, Radix UI, react-markdown, remark-gfm, clsx | MIT |
| Lucide simgeleri | ISC |
| Geist yazı tipi | SIL OFL 1.1 |
| llama.cpp (yalnızca dönüştürme aracı) | MIT |

## İsteğe bağlı internet hizmetleri

- `src/assistant/places_tr.json`: © OpenStreetMap katkıda bulunanlar, [ODbL 1.0](https://www.openstreetmap.org/copyright). Kodun lisansından ayrıdır.
- Rota: FOSSGIS OSRM hizmeti, © OpenStreetMap katkıda bulunanlar.
- Hava durumu: [Open-Meteo](https://open-meteo.com/), CC BY 4.0. Ücretsiz hizmet yalnızca ticari olmayan kullanım içindir.
- Döviz kuru: [Frankfurter](https://frankfurter.dev/).
- Genel bilgi: [Vikipedi](https://tr.wikipedia.org/), CC BY-SA 4.0; kaynak bağlantısıyla gösterilir.
