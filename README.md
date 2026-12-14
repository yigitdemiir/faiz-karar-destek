# Faiz Karar Destek Paneli

[![Testler](https://github.com/yigitdemiir/faiz-karar-destek/actions/workflows/tests.yml/badge.svg)](https://github.com/yigitdemiir/faiz-karar-destek/actions/workflows/tests.yml)

TCMB'nin açık verileriyle mevduat ve kredi faizlerini, enflasyonu ve reel faizi izleyen bir panel. TCMB'nin faiz kararı metinlerinde arama yapıyor ve sorulara bu metinlere dayanarak, kaynak göstererek cevap veriyor.

> Eğitim amaçlı kişisel bir projedir; yatırım tavsiyesi değildir. Yalnızca herkese açık veriler kullanılır.

![Panel: özet kutuları ve mevduat faizi ile enflasyon grafiği](docs/panel.jpg)

## Ne yapar?

- **Veri hattı:** TCMB EVDS'den 10 seriyi tek komutla çeker ve PostgreSQL'e yükler. Seriler: mevduat faizleri (5 vade ve toplam), tüketici ve ticari kredi faizi, TCMB fonlama maliyeti, TÜFE. Geçici hatalarda istekleri tekrar dener; TCMB'nin geçmişe dönük düzeltmelerini de veritabanına yansıtır.
- **API (FastAPI):** Seriler, tarih aralıklı gözlemler ve aylık reel faiz (Fisher). Tüm girdiler doğrulanır; sorgularda kullanıcı girdisi her zaman parametre olarak geçer.
- **Panel (Streamlit):** Özet göstergeler, faiz–enflasyon ve reel faiz grafikleri, seri gezgini.
- **TCMB kararlarında RAG:**
  - Kaynak: 2017'den bu yana Para Politikası Kurulu'nun 101 faiz kararı.
  - Anlamsal arama: yerel embedding modeli + pgvector.
  - Cevap: Gemini, yalnızca bulunan parçalara dayanarak ve `[1] [2]` gibi kaynak numaralarıyla yazar.
- **Docker:** Veritabanı, API, panel ve veri hattı tek `docker compose` ile ayağa kalkar.

![RAG: soru, kaynak numaralı cevap ve kaynak karar](docs/rag.jpg)

## Hızlı başlangıç (Docker)

Gerekenler:
- Docker Desktop
- [EVDS API anahtarı](https://evds3.tcmb.gov.tr/) (ücretsiz)
- İsteğe bağlı, yapay zekâ cevabı için: [Google AI Studio](https://aistudio.google.com/)'dan Gemini anahtarı (ücretsiz katman)

```bash
cp .env.example .env                              # anahtarları yaz
docker compose up -d --build                      # veritabanı + API + panel
docker compose --profile veri run --rm veri       # ilk seferde bir kez: veriyi çek, yükle, vektörle
```

Panel: http://localhost:8502 · API belgeleri: http://localhost:8000/docs

- İlk derleme yaklaşık 4 dakika sürer (torch ve embedding modeli indirilir); imaj yaklaşık 3.3 GB.
- İlk veri yüklemesi yaklaşık 1.5 dakika.
- Durdurmak için `docker compose down` (veri silinmez).

Docker'sız kurulum: [aşağıda](#dockersız-kurulum). 5 dakikalık demo akışı: [docs/demo.md](docs/demo.md).

## Mimari

```mermaid
flowchart LR
    EVDS[TCMB EVDS API] -->|src.pipeline| PG[(PostgreSQL 18<br/>+ pgvector)]
    TCMB[tcmb.gov.tr<br/>PPK kararları] -->|src.ppk_fetch| JSON[data/ppk_kararlar.jsonl]
    JSON -->|src.ppk_index<br/>parçala + e5-small| PG
    PG --> API[FastAPI]
    API -->|/cevap| GEM[Gemini API]
    API --> PANEL[Streamlit paneli]
```

| Katman | Teknoloji | Neden bu seçim |
|---|---|---|
| Veri hattı | Python, requests, pandas | EVDS tek istekte en fazla 1000 satır veriyor; veri yıl yıl çekilip birleştiriliyor. |
| Veritabanı | PostgreSQL 18, `NUMERIC(18,8)` | Faiz ve endeks değerleri yuvarlanmadan, EVDS'nin hassasiyetiyle saklanıyor. |
| Vektör arama | pgvector (HNSW, kosinüs) | Vektörler ayrı bir vektör veritabanında değil, aynı PostgreSQL'de; tek sistem, tek yedek. |
| Embedding | `intfloat/multilingual-e5-small` | Türkçeyi destekliyor, yerelde çalışıyor, ücretsiz; 384 boyut. |
| Cevap üretme | Gemini (`gemini-3.5-flash-lite`) | Ücretsiz katmanda denenen modeller arasında en hızlısı (~1 sn). Modele özgü kod tek fonksiyonda; sağlayıcı değiştirmek kolay. |
| API | FastAPI + Pydantic | Girdi doğrulama ve cevap şemaları otomatik; `/docs` sayfası kendiliğinden oluşuyor. |
| Panel | Streamlit + Altair | Python'la hızlı arayüz. Panel veritabanına değil yalnızca API'ye bağlanıyor. |
| Paketleme | Docker, Docker Compose | API, panel ve veri hattı tek imajda; model imajın içinde. |
| Test / CI | pytest, GitHub Actions | Her push'ta testler çalışıyor. |

## Proje yapısı

```
src/
  pipeline.py, fetch.py, load.py, series.py   EVDS veri hattı
  api.py                                      FastAPI uygulaması
  ppk_fetch.py, ppk_index.py, rag.py          karar metinleri: indir, parçala, vektörle
  ara.py, cevap.py                            RAG: arama ve cevap üretme
panel/            Streamlit paneli ve API istemcisi
sql/              şemalar, arama sorgusu, SQL alıştırmaları
tests/            pytest testleri
Dockerfile, docker-compose.yml
```

## Veri hattı

```bash
.venv/bin/python -m src.pipeline   # EVDS'den çek -> data/evds_long.csv -> PostgreSQL
```

- Her adım ekrana ve `logs/pipeline.log` dosyasına yazılır.
- Geçici hatalarda (bağlantı kopması, zaman aşımı, 429, 5xx) istek 3 kez denenir, aralarda 2 ve 4 saniye beklenir. Yanlış anahtar (403) gibi kalıcı hatalarda tekrar denenmez.
- Bir adım başarısız olursa hat durur ve komut `1` koduyla çıkar; zamanlayıcılar hatayı böyle anlar.
- Adımlar ayrı ayrı da çalışır: `python -m src.fetch` (sadece CSV), `python -m src.load` (sadece yükleme).

Seriler ve seçim gerekçeleri: [src/series.py](src/series.py).

Şema [sql/schema.sql](sql/schema.sql)'de, iki tablo var:
- `series`: her seri için bir satır.
- `observations`: seri + tarih + değer.

Yeniden yüklemede var olan tarihlerin değeri güncellenir. SQL alıştırmaları (aylık ortalama, hareketli ortalama, reel faiz vb.) [sql/alistirmalar/](sql/alistirmalar/) klasöründe.

## API

| Endpoint | Ne döndürür | Örnek |
|---|---|---|
| `GET /saglik` | Sunucu ayakta mı | `{"durum": "ok"}` |
| `GET /seriler` | 10 serinin kodu, adı, sıklığı | |
| `GET /seriler/{kod}/son` | Serinin en son değeri; kod yoksa 404 | `/seriler/TP.TRY.MT04/son` |
| `GET /seriler/{kod}/gozlemler?baslangic=&bitis=` | Tarih aralığındaki değerler (iki uç dahil, ikisi de isteğe bağlı) | `/seriler/TP.APIFON4/gozlemler?baslangic=2026-01-01` |
| `GET /reel-faiz?ay=YYYY-AA` | 1 yıllık mevduat faizinin aylık ortalaması, yıllık TÜFE enflasyonu ve Fisher reel faizi | `/reel-faiz?ay=2026-11` → 39.76 / 30.08 / 7.44 |
| `GET /reel-faiz/gecmis?baslangic=YYYY-AA` | Aynı hesap, hesaplanabilen bütün aylar (2016-01'den itibaren) | `/reel-faiz/gecmis?baslangic=2024-01` |
| `GET /ara?soru=...&k=5` | Karar metinlerinde soruya anlamca en yakın parçalar, kaynak linkiyle | `/ara?soru=Pandemi döneminde ne yapıldı` |
| `GET /cevap?soru=...&k=5` | Bu parçalara dayanan, kaynak numaralı cevap | `/cevap?soru=Pandemi döneminde ne yapıldı` |

Hata durumları:
- Biçimi yanlış girdiler 422 döner ve veritabanına hiç gidilmez.
- Olmayan seri ya da hesaplanamayan ay 404 döner.
- Dil modeline ulaşılamazsa (anahtar, kota, bağlantı) 503 döner ve sebebi mesajda yazar.

Her cevabın biçimi bir Pydantic modeliyle tanımlı. Kod: [src/api.py](src/api.py).

## Panel

- **Özet kutuları:** Mevduat faizi, fonlama maliyeti, enflasyon ve reel faiz; her biri bir önceki döneme göre farkıyla.
- **Grafikler:** Faiz ve enflasyon aynı grafikte, fareyle üzerine gelince ayın değerleri görünüyor. Reel faiz grafiğinde pozitif aylar mavi, negatif aylar kırmızı; altında tablo görünümü var.
- **TCMB kararlarında ara:** Soru, ilgili karar paragrafları ve TCMB'deki orijinal duyurunun linki. "Yapay zekâ ile cevapla" düğmesi kaynak numaralı bir cevap yazdırır. Ücretsiz kotayı harcamamak için istek yalnızca düğmeye basınca gider.
- **Seri gezgini:** 10 seriden birini ve tarih aralığını seçme.

API kapalıysa panel ne yapılması gerektiğini söyleyen bir hata gösterir. API adresi `API_URL` ortam değişkeniyle değiştirilebilir. Kod: [panel/app.py](panel/app.py).

## RAG: TCMB kararlarında arama ve cevap

| Adım | Nasıl | Kod |
|---|---|---|
| Toplama | tcmb.gov.tr'deki "Faiz Oranlarına İlişkin Basın Duyurusu" sayfaları (101 karar). İstekler arasında 1 sn beklenir; indirilmiş kararlar tekrar indirilmez. | [src/ppk_fetch.py](src/ppk_fetch.py) |
| Parçalama | Ardışık paragraflar ~900 karakteri geçmeyecek şekilde birleştirilir, paragraflar bölünmez (426 parça). | [src/rag.py](src/rag.py) |
| Vektörleme | multilingual-e5-small, 384 boyut. Parçanın başına karar tarihi eklenerek vektörlenir; böylece tarihli sorular da eşleşir. | [src/ppk_index.py](src/ppk_index.py) |
| Arama | Kosinüs uzaklığına (`<=>`) göre en yakın k parça, HNSW indeksiyle | [sql/rag_arama.sql](sql/rag_arama.sql) |
| Cevap | Parçalar numaralı `<kaynak>` etiketleriyle modele verilir. Talimatlar: yalnızca bu parçalara dayan, her bilgiyi `[i]` ile kaynakla, bilgi yoksa söyle, yatırım tavsiyesi verme. Engellenen, boş ya da kesilen cevaplar cevap gibi gösterilmez. | [src/cevap.py](src/cevap.py) |

```bash
.venv/bin/python -m src.ara "Pandemi döneminde Merkez Bankası ne yaptı?" --k 3     # yalnızca arama
.venv/bin/python -m src.cevap "Pandemi döneminde Merkez Bankası ne yaptı?"         # arama + cevap
```

## Bilinen sınırlar

- **Anlamsal arama konuya bakar, zamana ve yöne bakmaz.** "Politika faizi en son ne kadar?" sorusu en yeni kararı getirmeyebilir; "faiz artırıldı" ile "faiz indirildi" de birbirine yakın düşer. Model bu durumda "kaynaklar arasında en yenisi şu tarihli karar, daha yenileri olabilir" der, ama doğru güncel değeri veremez. Çözüm adayı: tarih filtreli hibrit arama.
- **Arama ilgili paragrafı kaçırabilir.** Örneğin "enflasyon hedefi kaç?" sorusunda %5 hedefinin geçtiği paragraf ilk sonuçlara gelmedi; model de "kaynaklarda yok" dedi, uydurmadı.
- **Ücretsiz katmanın sınırları.** Gemini'nin dakikalık ve günlük istek kotası var, Google bu kotaları değiştirebiliyor. Kota dolunca API 503 ve açıklayıcı bir mesaj döner.
- **Yalnızca yerelde çalışıyor.** Proje henüz herkese açık bir adreste yayında değil.

## Testler

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
```

- Testler internete ve dil modeline çıkmaz. EVDS yanıtları, TCMB sayfaları, veritabanı ve Gemini sahte nesnelerle taklit edilir.
- Panel, Streamlit'in `AppTest` aracıyla tarayıcısız çalıştırılır ve ekrandaki değerler kontrol edilir.
- Reel faiz SQL'ini ve aramanın sonuçlarını denetleyen birkaç test ([tests/test_api_db.py](tests/test_api_db.py)) gerçek veritabanında çalışır; veritabanına ulaşılamazsa atlanır.
- Testlerin hataları gerçekten yakaladığı, koda bilerek hata eklenerek de denendi. Kaçırılan durumlar ve düzeltmeleri [YZ_NOTLARI.md](YZ_NOTLARI.md)'de.
- GitHub Actions her push'ta testleri çalıştırır; sonuç baştaki rozette görünür.

## Docker'sız kurulum

macOS, Homebrew ile:

```bash
brew install postgresql@18 pgvector
brew services run postgresql@18
createdb faiz_karar_destek
psql -d faiz_karar_destek -f sql/schema.sql -f sql/rag_schema.sql

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env                       # anahtarları yaz

.venv/bin/python -m src.pipeline           # EVDS verisi
.venv/bin/python -m src.ppk_fetch          # karar metinleri
.venv/bin/python -m src.ppk_index          # parçala + vektörle

.venv/bin/uvicorn src.api:app --reload     # API: http://127.0.0.1:8000/docs
.venv/bin/streamlit run panel/app.py       # panel (ikinci terminalde)
```

## Yapay zekâ kullanımı

Bu proje Claude Code yardımıyla geliştiriliyor. Mimari, veri modeli ve değerlendirme kararları bana ait. Yapay zekânın yaptığı hatalar ve nasıl yakalandıkları [YZ_NOTLARI.md](YZ_NOTLARI.md) dosyasında.
