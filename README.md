# SametTalhaTozlu-Bilge-9B

**Türkçe Sohbet Asistanı: bilgisayarınızda çalışan, dosyalarınızı değiştirmeden önce size soran Türkçe yapay zeka ajanı.**

[Built with Bilge](https://bilge.gov.tr/license) · Bilge ile geliştirilmiştir · Geliştiren: [Samet Talha Tozlu](https://samettalhatozlu.github.io/)

Asistan seçtiğiniz klasördeki dosyaları listeler, okur, içlerinde arar; onayınızla not yazar, dosya taşır ve klasör açar.
E-posta ve metin yazar, çeviri yapar, tablo sorularını hesaplayarak yanıtlar. Model ve sohbetler bilgisayarınızda kalır.

**Tarayıcıda deneyin:** [SametTalhaTozlu-Bilge-9B Demo](https://huggingface.co/spaces/samettalha34/SametTalhaTozlu-Bilge-9B-Demo) (yalnızca sohbet; ücretsiz GPU yoğunken yanıt gecikebilir)

![Asistan bir tabloyu okuyup toplamı hesaplıyor ve dosyayı yazmadan önce onay istiyor](docs/screenshot.jpg)

*English: This is a local Turkish AI agent. It works inside one folder you choose and asks for approval before every file change. The model runs on your own computer: through oMLX on Apple Silicon Macs, through Ollama on Windows and Linux.*

## Kurulum

Gerekenler: [Python 3.11+](https://www.python.org), yaklaşık 8 GB boş disk, 16 GB bellek ve modeli çalıştıracak program: Apple Silicon Mac'te [oMLX](https://omlx.ai), Windows ve Linux'ta [Ollama](https://ollama.com). Ek Python paketi gerekmez.

1. Bu depoyu indirin.
2. [Hugging Face sayfasından](https://huggingface.co/samettalha34/SametTalhaTozlu-Bilge-9B) model dosyalarını indirip deponun içinde `model/` adlı bir klasöre koyun. Mac için `mlx` klasörü (`model/mlx/`), Windows ve Linux için `.gguf` dosyası ile `Modelfile` gerekir.
3. Başlatın:

| Sistem | Nasıl |
|---|---|
| Windows | `launch\start.bat` dosyasına çift tıklayın |
| macOS | `launch/start.command` dosyasına çift tıklayın veya terminalde `bash launch/start.sh` yazın |
| Linux | `bash launch/start.sh` |

Arayüz tarayıcıda açılır: `http://127.0.0.1:8765`. Windows ve Linux'ta ilk açılışta model Ollama'ya eklenir. Mac'te uygulama kendi oMLX sunucusunu açar ve kapanınca durdurur; sizin oMLX ayarlarınıza dokunmaz.

**Deneme durumu:** macOS'ta (Apple M5, 16 GB) gerçek modelle denendi. Windows ve Linux için otomatik testler hazırdır (`.github/workflows/ci.yml`); gerçek modelle bu sistemlerde henüz denenmedi.

**Kendi dosyalarınızla kullanmadan önce:** Önemli dosyalarınızın yedeğini alın ve ilk denemeyi kopyaların bulunduğu ayrı bir klasörde yapın. *Onayla* düğmesine basmadan önce yazılacak içeriği okuyun; model hata yapabilir.

## Nasıl çalışır?

```mermaid
flowchart LR
  UI["Web arayüzü<br/>React, TypeScript"] -->|yerel HTTP| S["Sunucu ve ajan döngüsü<br/>Python"]
  S --> M["Model<br/>oMLX veya Ollama"]
  S -->|MCP| T["Dosya araçları<br/>tek klasöre kilitli"]
  S -.->|yalnızca internet açıksa| W["Hava, kur, rota, Vikipedi"]
```

- **Onay:** Her yazma ve taşıma işlemi *Onayla / Reddet* ile sorulur. Silme aracı yoktur, üzerine yazılan dosya yedeklenir.
- **Kod denetimi:** Tarih, dosya işleminin sonucu ve sayıların doğruluğu modele bırakılmaz, kodla belirlenir.
- **İnternet:** Varsayılan olarak kapalıdır. Açıldığında yalnızca sabit adreslere gidilir. Model Vikipedi metnini dosya araçları kapalıyken okur. Ayrıntı: [SECURITY.md](SECURITY.md).

| Klasör | İçerik |
|---|---|
| `src/assistant/` | Ajan döngüsü, klasör kilidi, MCP sunucusu, internet kaynakları, web sunucusu |
| `ui/` | Arayüz; derlenmiş hali `ui/dist/` |
| `launch/` | Başlatıcılar |
| `tests/` | Birim testleri ve sunucu denemesi |
| [`evaluation/`](evaluation/README.md) | Test soruları, model yanıtları ve puanları yeniden hesaplayan kod |
| `notebooks/` | Bilge tabanlı açık modelleri aynı sorularla karşılaştıran Colab defteri |

## Ekran görüntüleri

| Dosya özetleme | Tablo sorusu ve hava durumu, koyu tema |
|---|---|
| ![Asistan bir toplantı notunu okuyup özetliyor](docs/file-summary.jpg) | ![Asistan hava durumunu kaynağıyla veriyor ve tablodaki en yüksek tutarı buluyor](docs/table-and-weather-dark.jpg) |

| Tarayıcıdaki deneme sayfası | Telefonda |
|---|---|
| ![Deneme sayfasında fotosentez sorusunun yanıtı](docs/demo.jpg) | <img src="docs/demo-phone.jpg" alt="Deneme sayfasının telefon görünümü" width="240"> |

Görüntüler gerçek modelle alındı; dosyalardaki veriler örnektir.

## Sonuçlar

Bilge tabanlı on açık modelle aynı sorular ve aynı koşullar (BF16, örneksiz) kullanıldı.

| Model | ARC, GSM8K, HellaSwag, PIQA ortalaması | IFEval |
|---|---:|---:|
| **SametTalhaTozlu** | **75,8** | 52,9 |
| omerahat | 75,4 | 65,1 |
| Beegy | 72,7 | 38,6 |
| Kıvılcım | 72,5 | 52,3 |
| Kervan | 71,1 | **69,1** |
| Defne | 71,0 | 60,9 |
| Talimat | 70,8 | 60,0 |
| SBC | 70,8 | 41,1 |
| AlicanKiraz0 | 69,3 | 41,4 |
| Tigin | 67,8 | 33,1 |
| Ersa | 49,0 | 38,0 |

- Dört testte (5.883 soru) dokuz modele göre fark istatistiksel olarak anlamlıdır (McNemar, p < 0,001). omerahat ile fark kesin değildir (p = 0,34).
- Talimat takibini ölçen IFEval'de omerahat, Kervan, Defne ve Talimat öndedir.
- Ölçümü ben yaptım; bağımsız bir doğrulama yoktur. Ersa'nın 1.652 yanıtı otomatik okunamadı ve yanlış sayıldı.

## Eğitim

Model, TÜBİTAK BİLGEM'in `Bilge-9B-base` modeli üzerine Google Colab Pro'da A100 (80 GB) GPU ile LoRA kullanılarak eğitildi: 58.295 satır, iki tur, 1.880 adım. Uygulama Mac'te geliştirildi ve denendi. Ayrıntılar [model sayfasındadır](https://huggingface.co/samettalha34/SametTalhaTozlu-Bilge-9B).

## Topluluğa katkı

Eğitim sırasında, araç verisi ağır basınca modelin satır başındaki "1" yerine `<tool_call>` yazabildiğini gördüm. Ölçümleri, denediklerimi ve önerilerimi Bilge-9B-base sayfasındaki [tartışmada](https://huggingface.co/BILGEM-AI/Bilge-9B-base/discussions/35) paylaştım. Bu kişisel bir bulgudur, TÜBİTAK BİLGEM'in görüşü değildir.

![Bilge-9B-base sayfasındaki tartışma yazısı](docs/community-finding.jpg)

## Sınırlar

- Din, tarih, siyaset ve kişiler hakkında ezberden yanlış bilgi verebilir; denemelerimizde bunu gördük. Uygulama bu soruları modele sormaz; internet açıksa Vikipedi'den alıntı gösterir, kapalıysa bunu söyler.
- Çeviride ve verilen biçime tam uymada zayıftır: 25 soruluk çeviri bölümünde 68, IFEval'de 52,9 aldı.
- 9 milyar parametreli küçük bir modeldir ve 4 bit dağıtılır; güncel olayları bilmez.

## Geliştirme

```bash
PYTHONPATH=src python -m unittest discover -s tests
```

Apple Silicon'da MLX ile çalıştırma:

```bash
pip install -e ".[mlx]"
```

```bash
python -m assistant.web --model model/mlx --open
```

## Lisans ve kullanım

- Kod: [Apache 2.0](LICENSE). Model: [`bilge-community-1.0`](licenses/bilge-community-1.0.txt). Kaynaklar ve atıflar: [NOTICE.md](NOTICE.md).
- Bağımsız bir çalışmadır; TÜBİTAK veya TÜBİTAK BİLGEM'in resmi ürünü değildir, bu kurumlarca onaylanmamış ve desteklenmemektedir.
- Hava durumu kaynağı Open-Meteo'nun ücretsiz hizmeti yalnızca ticari olmayan kullanım içindir.
- Yanıtlar yapay zeka tarafından üretilir ve hatalı olabilir. Hukuk, sağlık ve finans gibi konularda uzman görüşünün yerine geçmez.
