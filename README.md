# Faiz Karar Destek Paneli

TCMB'nin açık verileriyle mevduat ve kredi faizlerini, enflasyonu ve reel faizi izleyen, TCMB yayınları üzerinde kaynak göstererek cevap veren bir karar destek paneli.

> Eğitim amaçlı kişisel bir projedir; yatırım tavsiyesi değildir. Yalnızca herkese açık veriler kullanılır.

## Durum

Geliştirme aşamasında (Hafta 1: veri çekme).

## Mimari (hedef)

TCMB EVDS → Python veri hattı (pandas) → PostgreSQL + pgvector → FastAPI → Streamlit paneli. Docker ile paketlenip Google Cloud Run'da yayınlanacak.

## Kurulum

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # sonra .env içine kendi anahtarlarını yaz
```

## Veriyi çekme

```bash
.venv/bin/python -m src.fetch   # data/evds_long.csv dosyasını üretir
```

Kullanılan seriler ve seçim gerekçeleri: [src/series.py](src/series.py).

## Testler

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
```

Testler internete çıkmaz; EVDS yanıtları sahte nesnelerle taklit edilir.

## Yapay zekâ kullanımı

Bu proje Claude Code yardımıyla geliştiriliyor. Mimari, veri modeli ve değerlendirme kararları bana ait. Yapay zekânın yaptığı hatalar ve nasıl yakalandıkları [YZ_NOTLARI.md](YZ_NOTLARI.md) dosyasında.
