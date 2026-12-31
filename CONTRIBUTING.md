# Katkı

1. Bir konu (issue) açıp ne değiştirmek istediğinizi yazın.
2. Değişikliğinize test ekleyin. Testler model olmadan çalışır:

```bash
PYTHONPATH=src python -m unittest discover -s tests
```

3. Arayüzü değiştirdiyseniz `ui/` içinde `npm ci` ve `npm run build` çalıştırıp `ui/dist/` klasörünü de gönderin.

Uygulama yalnızca Python standart kütüphanesini kullanır; yeni bir bağımlılık eklemeden önce konuşalım.
Hata bildirirken sohbetinizdeki kişisel bilgileri çıkarın.
