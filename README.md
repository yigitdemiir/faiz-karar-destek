# Faiz Karar Destek Paneli

[![Testler](https://github.com/yigitdemiir/faiz-karar-destek/actions/workflows/tests.yml/badge.svg)](https://github.com/yigitdemiir/faiz-karar-destek/actions/workflows/tests.yml)

TCMB'nin açık verileriyle mevduat ve kredi faizlerini, enflasyonu ve reel faizi izleyen, TCMB yayınları üzerinde kaynak göstererek cevap veren bir karar destek paneli.

> Eğitim amaçlı kişisel bir projedir; yatırım tavsiyesi değildir. Yalnızca herkese açık veriler kullanılır.

## Durum

Geliştirme aşamasında (Hafta 4: FastAPI).

## Mimari (hedef)

TCMB EVDS → Python veri hattı (pandas) → PostgreSQL + pgvector → FastAPI → Streamlit paneli. Docker ile paketlenip Google Cloud Run'da yayınlanacak.

## Kurulum

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # sonra .env içine kendi anahtarlarını yaz
```

## Veri hattı

Veritabanı kurulduktan sonra (aşağıdaki bölüm) tek komut yeterli:

```bash
.venv/bin/python -m src.pipeline   # EVDS'den çek -> data/evds_long.csv -> PostgreSQL
```

- Her adım ekrana ve `logs/pipeline.log` dosyasına yazılır.
- EVDS geçici bir hata verirse (bağlantı kopması, zaman aşımı, 429, 5xx) istek 3 kez denenir; aralarda 2 ve 4 saniye beklenir. Yanlış anahtar (403) gibi kalıcı hatalarda tekrar denenmez.
- Bir adım başarısız olursa hat durur ve komut `1` koduyla çıkar; zamanlayıcılar hatayı böyle anlar.
- Adımlar ayrı ayrı da çalışır: `python -m src.fetch` (sadece CSV), `python -m src.load` (sadece yükleme).

Kullanılan seriler ve seçim gerekçeleri: [src/series.py](src/series.py).

## Veritabanı (PostgreSQL)

macOS'ta Homebrew ile:

```bash
brew install postgresql@18 pgvector
brew services run postgresql@18          # şimdilik başlat (açılışta otomatik başlamaz)
createdb faiz_karar_destek
psql -d faiz_karar_destek -f sql/schema.sql
.venv/bin/python -m src.load             # data/evds_long.csv -> veritabanı
```

Şema: [sql/schema.sql](sql/schema.sql). İki tablo var: `series` (her seri için bir satır) ve `observations` (seri + tarih + değer). Değerler `NUMERIC(18,8)` olarak saklanır, yani EVDS'nin gönderdiği hassasiyetle birebir. Yeniden yüklemede var olan tarihlerin değeri güncellenir; böylece TCMB'nin geçmişe dönük düzeltmeleri de veritabanına yansır. Yükleme kodu: [src/load.py](src/load.py).

## API (FastAPI)

Veritabanı hazırken:

```bash
.venv/bin/uvicorn src.api:app --reload
```

Otomatik belge ve deneme sayfası: http://127.0.0.1:8000/docs

| Endpoint | Ne döndürür | Örnek |
|---|---|---|
| `GET /saglik` | Sunucu ayakta mı | `{"durum": "ok"}` |
| `GET /seriler` | 10 serinin kodu, adı, sıklığı | |
| `GET /seriler/{kod}/son` | Serinin en son değeri; kod yoksa 404 | `/seriler/TP.TRY.MT04/son` |
| `GET /reel-faiz?ay=YYYY-AA` | 1 yıllık mevduat faizinin aylık ortalaması, yıllık TÜFE enflasyonu ve Fisher reel faizi | `/reel-faiz?ay=2026-11` → 39.76 / 30.08 / 7.44 |

`/reel-faiz`: Ay biçimi yanlışsa 422 döner, veritabanına hiç gidilmez. O ayın TÜFE'si henüz yayımlanmamışsa ya da 12 ay öncesinin TÜFE'si yoksa 404 döner. Sorgulara kullanıcıdan gelen değerler her zaman parametre olarak geçirilir (SQL injection'a karşı). Kod: [src/api.py](src/api.py).

## Testler

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
```

Testler internete çıkmaz; EVDS yanıtları ve veritabanı bağlantısı sahte nesnelerle taklit edilir. Reel faiz SQL'inin kendisini denetleyen birkaç test ([tests/test_api_db.py](tests/test_api_db.py)) gerçek veritabanında çalışır, veritabanına ulaşılamazsa atlanır. GitHub Actions her push'ta aynı testleri otomatik çalıştırır (`.github/workflows/tests.yml`); sonuç README'nin başındaki rozette görünür.

## Yapay zekâ kullanımı

Bu proje Claude Code yardımıyla geliştiriliyor. Mimari, veri modeli ve değerlendirme kararları bana ait. Yapay zekânın yaptığı hatalar ve nasıl yakalandıkları [YZ_NOTLARI.md](YZ_NOTLARI.md) dosyasında.
