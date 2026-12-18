# olay-zaman-cizelgesi

Farklı log dosyalarını (SSH, web sunucu, uygulama...) **tek bir zaman çizelgesinde** birleştirir;
olay müdahalesinde "önce ne, sonra ne oldu" sorusunu yanıtlamak için. Sadece okur, ağ yok.
Sadece standart kütüphane.

## Kullanım

```
python zaman.py samples/auth.log samples/access.log samples/app.log --year 2026
python zaman.py *.log --format html --cikti zaman.html
python zaman.py a.log --format csv --tz-saat 3
```

Tüm zamanlar UTC'ye çevrilir. Saat dilimi belirtilmeyen kayıtlar UTC sayılır; yerel saatteyse
`--tz-saat 3` ile (UTC+3) belirt. Zamanı okunamayan satırlar atlanır ve sayısı stderr'e yazılır.

Desteklenen biçimler: ISO-8601, syslog (`--year` gerekir), Apache/Nginx CLF, epoch saniye.

## Güvenlik notları

- HTML çıktısında tüm değerler escape edilir (loglardaki `<script>` çalışmaz).
- CSV çıktısında `=`, `+`, `-`, `@` ile başlayan değerler etkisizleştirilir.
- Kontrol karakterleri temizlenir, dosya boyutu sınırlıdır.

## Sınırlar

Çok satırlı kayıtlar (stack trace) zamansız satır olarak atlanır. Saat dilimi tahmini yapılmaz.

## Test

```
python -m unittest discover -s tests
```
