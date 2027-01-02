# Ölçümleri tekrarlama

Bu klasörde test soruları, modellerin kayıtlı yanıtları ve puanlama kodu bulunur.

## Modelsiz: kayıtlı yanıtları yeniden puanlama

Python 3.11 veya üstü yeterlidir; ek paket, model ya da GPU gerekmez.

```bash
python evaluation/rescore.py
```

Komut her testin puanını ve 350 soruluk karşılaştırmanın McNemar p değerini baştan hesaplar.

## Modelle: yanıtları yeniden üretme

[Model sayfasındaki](https://huggingface.co/samettalha34/SametTalhaTozlu-Bilge-9B) GGUF dosyasını Ollama'ya ekledikten sonra:

```bash
python evaluation/eval_tools.py --dataset tr50 --backend ollama-raw --model samettalhatozlu-bilge-9b --label deneme
```

`--dataset` için `tr50`, `kor60`, `bfcl_tr` ve `kisa30` kullanılabilir. Tablodaki `bilge` yanıtları Mac'te 4 bit MLX modelle üretildi; GGUF sürümü küçük farklar verebilir.

## Dosyalar

| Yer | İçerik |
|---|---|
| `tests/` | Test soruları ve beklenen cevaplar |
| `answers/bilge/` | Yayınlanan modelin yanıtları |
| `answers/previous-version/` | Yayınlanmayan önceki sürümün yanıtları |
| `answers/qwen3.5-9b/`, `answers/gemma-4-12b/` | Karşılaştırılan modellerin yanıtları |
| `rescore.py` | Bütün yanıtları yeniden puanlayan komut |

## Bilinmesi gerekenler

- BFCL-TR, [Berkeley Function Calling Leaderboard](https://huggingface.co/datasets/gorilla-llm/Berkeley-Function-Calling-Leaderboard) sorularının Türkçe uyarlamasıdır (Apache 2.0). Diğer testler bu proje için yapay zeka araçlarının desteğiyle hazırlandı; bağımsız bir sınav değildir.
- Yazı ve çeviri soruları zorunlu bilgi ve kavramlara göre kodla puanlanır. Üslup ve akıcılık ölçülmez; doğru bir eş anlamlı yanlış sayılabilir.
- Qwen ve Gemma'nın UYGULAMA40 araç çağrıları ham yanıtla birlikte saklanmadığı için bu testteki puanları buradan yeniden hesaplanamaz.
- ARC, GSM8K, HellaSwag, PIQA ve IFEval ölçümünün kodu [notebooks/model-comparison.ipynb](../notebooks/model-comparison.ipynb) dosyasındadır.
- Bu sorular artık herkese açıktır. Yeni bir model eğitirken eğitim verisine katılmamalıdır.
