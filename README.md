# Faiz Karar Destek Paneli

[![Testler](https://github.com/yigitdemiir/faiz-karar-destek/actions/workflows/tests.yml/badge.svg)](https://github.com/yigitdemiir/faiz-karar-destek/actions/workflows/tests.yml)

TCMB'nin açık verileriyle mevduat ve kredi faizlerini, enflasyonu ve reel faizi izleyen, TCMB yayınları üzerinde kaynak göstererek cevap veren bir karar destek paneli.

> Eğitim amaçlı kişisel bir projedir; yatırım tavsiyesi değildir. Yalnızca herkese açık veriler kullanılır.

## Durum

Geliştirme aşamasında (Hafta 7: Docker ile konteynerlerde çalıştırma).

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
| `GET /seriler/{kod}/gozlemler?baslangic=&bitis=` | Serinin tarih aralığındaki değerleri (iki uç dahil, ikisi de isteğe bağlı) | `/seriler/TP.APIFON4/gozlemler?baslangic=2026-01-01` |
| `GET /reel-faiz?ay=YYYY-AA` | 1 yıllık mevduat faizinin aylık ortalaması, yıllık TÜFE enflasyonu ve Fisher reel faizi | `/reel-faiz?ay=2026-11` → 39.76 / 30.08 / 7.44 |
| `GET /ara?soru=...&k=5` | PPK karar metinlerinde soruya anlamca en yakın parçalar, kaynak linkiyle (bkz. aşağıda) | `/ara?soru=Pandemi döneminde ne yapıldı` |
| `GET /cevap?soru=...&k=5` | Aramanın bulduğu parçaları Gemini'ye okutup kaynak numaralı cevap yazdırır | `/cevap?soru=Pandemi döneminde ne yapıldı` |
| `GET /reel-faiz/gecmis?baslangic=YYYY-AA` | Aynı hesap, hesaplanabilen bütün aylar (2016-01'den itibaren) | `/reel-faiz/gecmis?baslangic=2024-01` |

`/reel-faiz`: Ay biçimi yanlışsa 422 döner, veritabanına hiç gidilmez. O ayın TÜFE'si henüz yayımlanmamışsa ya da 12 ay öncesinin TÜFE'si yoksa 404 döner. Sorgulara kullanıcıdan gelen değerler her zaman parametre olarak geçirilir (SQL injection'a karşı). Her endpoint'in cevap biçimi Pydantic modeliyle tanımlı: eksik ya da yanlış tipte bir cevap istemciye gönderilmez, biçimler `/docs` sayfasında görünür. Kod: [src/api.py](src/api.py).

## Panel (Streamlit)

API açıkken, ikinci bir terminalde:

```bash
.venv/bin/streamlit run panel/app.py
```

![Panel ekran görüntüsü](docs/panel.jpg)

- **Özet kutuları:** 1 yıllık mevduat faizi, TCMB fonlama maliyeti, yıllık enflasyon, reel faiz; her biri bir önceki döneme göre farkıyla.
- **Mevduat faizi ve enflasyon:** iki seri aynı grafikte; fareyle bir aya gelince o ayın üç değeri görünür.
- **Reel faiz:** pozitif aylar mavi, negatif aylar kırmızı; altında tablo görünümü.
- **TCMB kararlarında ara:** doğal dilde soru; ilgili karar paragrafları ve TCMB'deki orijinal duyurunun linki. "Yapay zekâ ile cevapla" düğmesi bu paragraflara dayanan, [1] [2] gibi kaynak numaralı bir cevap yazdırır.
- **Seri gezgini:** 10 seriden birini ve tarih aralığını seç.

Panel veritabanına bağlanmaz, her veriyi API'den alır ([panel/api_client.py](panel/api_client.py)). API'nin adresi `API_URL` ortam değişkeniyle değiştirilebilir (varsayılan `http://127.0.0.1:8000`). API kapalıysa panel ne yapılması gerektiğini söyleyen bir hata gösterir. Veriler 10 dakika önbellekte tutulur.

## TCMB kararları üzerinde RAG (arama + cevap)

Para Politikası Kurulu'nun 2017'den bu yana yayımladığı faiz kararı metinlerinde **anlamsal arama**: soru kelimelere değil anlama göre eşleşir ("pandemi" sorusu, içinde "pandemi" geçmeyen "Koronavirüs salgını..." paragrafını bulur).

```bash
.venv/bin/python -m src.ppk_fetch                          # TCMB'den karar metinleri -> data/ppk_kararlar.jsonl
psql -d faiz_karar_destek -f sql/rag_schema.sql            # pgvector tabloları
.venv/bin/python -m src.ppk_index                          # parçala, vektöre çevir, veritabanına yaz
.venv/bin/python -m src.ara "Pandemi döneminde Merkez Bankası ne yaptı?" --k 3
```

| Adım | Nasıl | Kod |
|---|---|---|
| Toplama | tcmb.gov.tr basın duyurularından "Faiz Oranlarına İlişkin Basın Duyurusu" sayfaları (101 karar). İstekler arası 1 sn bekleme; indirilmiş kararlar tekrar indirilmez. | [src/ppk_fetch.py](src/ppk_fetch.py) |
| Parçalama | Ardışık paragraflar ~900 karakteri geçmeyecek şekilde birleştirilir; paragraf bölünmez (426 parça). | [src/rag.py](src/rag.py) |
| Vektöre çevirme | [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), yerel ve ücretsiz, 384 boyut. Parçaya karar tarihi başlık olarak eklenerek vektörlenir. | [src/rag.py](src/rag.py), [src/ppk_index.py](src/ppk_index.py) |
| Saklama | PostgreSQL + pgvector, `vector(384)` kolonu ve HNSW indeksi | [sql/rag_schema.sql](sql/rag_schema.sql) |
| Arama | Kosinüs uzaklığına (`<=>`) göre en yakın k parça | [sql/rag_arama.sql](sql/rag_arama.sql) |

Model ilk kullanımda Hugging Face'ten indirilir (~450 MB) ve API açılırken arka planda belleğe yüklenir.

**Cevap üretme** ([src/cevap.py](src/cevap.py)): bulunan k parça numaralı `<kaynak>` etiketleriyle Google Gemini'ye (`gemini-3.5-flash-lite`, API'nin ücretsiz katmanı) verilir. Sistem talimatı modele yalnızca bu parçalara dayanmasını, her bilgiyi `[i]` ile kaynaklamasını, parçalarda cevap yoksa bunu söylemesini ve yatırım tavsiyesi vermemesini söyler. Engellenen, boş ya da kesilen cevaplar cevap gibi gösterilmez. Modele özgü kod tek fonksiyonda (`_modele_sor`); başka bir sağlayıcıya geçmek için yalnızca o değişir. Ücretsiz kotayı harcamamak için panel yalnızca düğmeye basılınca istek atar.

```bash
# .env: GEMINI_API_KEY=... (Google AI Studio'dan); isteğe bağlı GEMINI_MODEL=...
.venv/bin/python -m src.cevap "Pandemi döneminde Merkez Bankası ne yaptı?"
```

**Bilinen sınırlar:** Anlamsal arama konuya bakar, zamana ve yöne bakmaz. "Politika faizi **en son** ne kadar?" sorusu en yeni kararı değil, faiz kararı anlatan herhangi bir paragrafı getirebilir; "faiz artırıldı" ile "faiz indirildi" de birbirine yakın düşer. Cevap adımı tarihleri modele verir ve zaman sorularında tarihe dikkat etmesini ister; ama arama en yeni kararı getirmediyse model onu bilemez. Çözüm adayı: tarih filtresiyle hibrit arama.

## Docker ile çalıştırma

Bilgisayarda Python ya da PostgreSQL kurmadan, her şey konteynerlerde ([Dockerfile](Dockerfile), [docker-compose.yml](docker-compose.yml)):

```bash
cp .env.example .env                              # EVDS_API_KEY ve GEMINI_API_KEY'i yaz
docker compose up -d --build                      # veritabanı + API + panel
docker compose --profile veri run --rm veri       # ilk seferde bir kez: veriyi çek, yükle, vektörle
```

Panel: http://localhost:8502 · API: http://localhost:8000/docs

İlk derleme ~4 dakika sürer (torch + embedding modeli); imaj ~3.3 GB. İlk veri yüklemesi ~1.5 dakika.

| Servis | Ne yapar |
|---|---|
| `db` | PostgreSQL 18 + pgvector. Tablolar ilk açılışta `sql/schema.sql` ve `sql/rag_schema.sql` ile kurulur; veri `pgdata` volume'unda kalır. Dışarıya port açmaz. |
| `api` | FastAPI. Embedding modeli imajın içinde, açılışta internete çıkmaz. |
| `panel` | Streamlit; API'ye konteyner ağı üzerinden (`http://api:8000`) bağlanır. |
| `veri` | Yalnızca istenince: EVDS serileri, TCMB karar metinleri, parçalama ve vektörleme. İndirilenler `data/` klasöründe kalır, tekrar indirilmez. |

- Tek imaj üç işi de görür; hangisinin çalışacağını compose'daki `command` seçer.
- Portlar yalnızca bu bilgisayara açık (`127.0.0.1`). `.env`, `.dockerignore` sayesinde imaja girmez.
- Durdurmak: `docker compose down` (veri kalır) · her şeyi silmek: `docker compose down -v`.

## Testler

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
```

Testler internete çıkmaz; EVDS yanıtları, veritabanı bağlantısı ve API cevapları sahte nesnelerle taklit edilir. Panel Streamlit'in `AppTest` aracıyla tarayıcısız çalıştırılıp ekrandaki değerler kontrol edilir. Reel faiz SQL'inin kendisini denetleyen birkaç test ([tests/test_api_db.py](tests/test_api_db.py)) gerçek veritabanında çalışır, veritabanına ulaşılamazsa atlanır. GitHub Actions her push'ta aynı testleri otomatik çalıştırır (`.github/workflows/tests.yml`); sonuç README'nin başındaki rozette görünür.

## Yapay zekâ kullanımı

Bu proje Claude Code yardımıyla geliştiriliyor. Mimari, veri modeli ve değerlendirme kararları bana ait. Yapay zekânın yaptığı hatalar ve nasıl yakalandıkları [YZ_NOTLARI.md](YZ_NOTLARI.md) dosyasında.
