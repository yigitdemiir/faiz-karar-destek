# Faiz Karar Destek Paneli

TCMB'nin açık verileriyle mevduat ve kredi faizlerini, enflasyonu ve reel faizi izleyen, TCMB yayınları üzerinde kaynak göstererek cevap veren bir karar destek paneli.

> Eğitim amaçlı kişisel bir projedir; yatırım tavsiyesi değildir. Yalnızca herkese açık veriler kullanılır.

## Durum

Geliştirme aşamasında (Hafta 0: kurulum).

## Mimari (hedef)

TCMB EVDS → Python veri hattı (pandas) → PostgreSQL + pgvector → FastAPI → Streamlit paneli. Docker ile paketlenip Google Cloud Run'da yayınlanacak.

## Kurulum

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # sonra .env içine kendi anahtarlarını yaz
```

## Yapay zekâ kullanımı

Bu proje Claude Code yardımıyla geliştiriliyor. Mimari, veri modeli ve değerlendirme kararları bana ait. Yapay zekânın yaptığı hatalar ve nasıl yakalandıkları [YZ_NOTLARI.md](YZ_NOTLARI.md) dosyasında.
