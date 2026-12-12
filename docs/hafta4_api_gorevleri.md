# Hafta 4 — FastAPI görevleri

API'yi **sen** yazıyorsun: `src/api.py` dosyasını kendin oluştur. Her görevin altında
beklenen cevap var; kendi çıktını onunla karşılaştır. Takılınca ipucu iste.

Sunucuyu çalıştırmak (dosyayı her kaydedişte kendini yeniden başlatır):

```bash
.venv/bin/uvicorn src.api:app --reload
```

Sonra tarayıcıda:
- `http://127.0.0.1:8000/saglik` → endpoint'in cevabı
- `http://127.0.0.1:8000/docs` → FastAPI'nin otomatik ürettiği deneme sayfası

Durdurmak: terminalde `Ctrl+C`.

---

## Görev 1 — İlk endpoint: `/saglik`

Bir FastAPI uygulaması (`app`) oluştur ve `GET /saglik` adresine şu cevabı döndür:

```json
{"durum": "ok"}
```

Öğrenilecek: `FastAPI()`, `@app.get(...)`, Python sözlüğünün otomatik JSON'a dönmesi.

---

## Görev 2 — Veritabanından liste: `/seriler`

`GET /seriler` veritabanındaki 10 seriyi döndürsün. Her biri için `kod`, `ad`, `siklik`.
Koda göre sıralı. Beklenen (ilk iki ve son eleman):

```json
[
  {"kod": "TP.APIFON4", "ad": "tcmb_fonlama_maliyeti", "siklik": "is_gunu"},
  {"kod": "TP.KTF17", "ad": "kredi_ticari", "siklik": "haftalik"},
  ...
  {"kod": "TP.TUKFIY2025.GENEL", "ad": "tufe_endeks", "siklik": "aylik"}
]
```

Öğrenilecek: `.env`'deki `DATABASE_URL` ile `psycopg.connect`, sorgu çalıştırıp
satırları sözlük listesine çevirmek. (`src/load.py` bağlanmayı nasıl yapıyor, bakabilirsin.)

---

## Görev 3 — Path parametresi ve 404: `/seriler/{kod}/son`

`GET /seriler/TP.TRY.MT04/son` o serinin **en son** değerini döndürsün:

```json
{"kod": "TP.TRY.MT04", "tarih": "2026-12-04", "deger": 41.88}
```

Kontrol için birkaç tane daha:

| kod | tarih | deger |
|---|---|---|
| TP.APIFON4 | 2026-12-11 | 39.00 |
| TP.TUKFIY2025.GENEL | 2026-11-01 | 142.33 |

Olmayan bir kod gelirse (`/seriler/YOK/son`) **404** dönsün, mesajı Türkçe olsun.

Öğrenilecek: URL'den değer almak, SQL'e değeri **güvenli** geçirmek (`%s`, asla f-string değil),
`HTTPException`.

---

## Görev 4 — Query parametresi: `/reel-faiz?ay=2026-11`

1 yıllık mevduat faizinin (MT04) o aydaki ortalaması, TÜFE'den hesaplanan yıllık enflasyon
ve Fisher reel faizi. `sql/alistirmalar/06_reel_faiz.sql`'de yazdığın sorgu burada işe yarayacak.

```json
{"ay": "2026-11", "mevduat_faizi": 39.76, "yillik_enflasyon": 30.08, "reel_faiz": 7.44}
```

- TÜFE'si henüz yayımlanmamış bir ay (`ay=2026-12`) → **404**.
- Yanlış biçim (`ay=kasim`) → **422** (FastAPI'ye bıraktırmanın yolunu bul).

Öğrenilecek: query parametresi, girdi doğrulama, kendi SQL'ini Python'dan parametreyle çalıştırmak.

---

Bitince: endpoint'ler için testleri ben yazacağım (gerçek veritabanına bağlanmadan).
