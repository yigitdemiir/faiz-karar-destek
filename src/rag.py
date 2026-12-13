"""RAG'in ortak parçaları: metni parçalara bölmek ve vektöre (embedding) çevirmek.

Model: intfloat/multilingual-e5-small (çok dilli, Türkçede iyi, 384 boyut, ücretsiz,
bilgisayarda çalışır). İlk kullanımda Hugging Face'ten bir kez indirilir (~470 MB),
sonra önbellekten (~/.cache/huggingface) okunur.

E5 modelleri iki tür metni ayırt etmek ister: aranacak metinlerin başına "passage: ",
sorunun başına "query: " eklenir. Bunu atlamak arama kalitesini belirgin düşürür.
"""

from __future__ import annotations

import threading
from functools import lru_cache
from pathlib import Path

MODEL_ADI = "intfloat/multilingual-e5-small"
BOYUT = 384
PARCA_KARAKTER = 900  # bir parçanın hedef uzunluğu (karakter)
ARAMA_SQL_DOSYASI = Path(__file__).resolve().parents[1] / "sql" / "rag_arama.sql"

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
         "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def parcala(paragraflar: list[str], hedef: int = PARCA_KARAKTER) -> list[str]:
    """Ardışık paragrafları hedef uzunluğu geçmeyecek şekilde birleştirir.

    Paragraf sınırları korunur (bir paragraf ikiye bölünmez); hedeften uzun tek bir
    paragraf kendi başına bir parça olur. Böylece her parça anlamca bütün kalır.
    """
    parcalar: list[str] = []
    birikim: list[str] = []
    uzunluk = 0
    for p in paragraflar:
        if birikim and uzunluk + 1 + len(p) > hedef:
            parcalar.append("\n".join(birikim))
            birikim, uzunluk = [], 0
        birikim.append(p)
        uzunluk += len(p) + (1 if uzunluk else 0)
    if birikim:
        parcalar.append("\n".join(birikim))
    return parcalar


def baglam_basligi(tarih_iso: str) -> str:
    """Parçanın vektörüne katılan kısa bağlam: hangi kararın parçası olduğu.

    Böylece "Mart 2023 kararında ne denmişti?" gibi sorular doğru karara yaklaşır.
    """
    yil, ay, gun = tarih_iso.split("-")
    return f"TCMB Para Politikası Kurulu faiz kararı, {int(gun)} {AYLAR[int(ay) - 1]} {yil}."


_yukleme_kilidi = threading.Lock()


@lru_cache(maxsize=1)
def _model_yukle():
    from sentence_transformers import SentenceTransformer  # ağır içe aktarım; gerekince

    try:
        # Önce yalnızca önbellekten dene: internete sormak her açılışta ~15 sn ekliyor.
        return SentenceTransformer(MODEL_ADI, local_files_only=True)
    except OSError:
        return SentenceTransformer(MODEL_ADI)  # ilk kullanım: indir


def model():
    """Modeli bir kez yükler (~10 sn), sonra aynı nesneyi döndürür.

    Kilit: API aynı anda birden çok isteği ayrı thread'lerde işler; ilk iki istek
    gelirse model iki kez yüklenmesin, ikincisi birincinin bitirmesini beklesin.
    """
    with _yukleme_kilidi:
        return _model_yukle()


def parca_vektorleri(metinler: list[str]) -> list[list[float]]:
    vekt = model().encode(
        ["passage: " + m for m in metinler],
        normalize_embeddings=True,  # birim uzunluk: kosinüs benzerliği = iç çarpım
        batch_size=32,
        show_progress_bar=False,
    )
    return vekt.tolist()


def soru_vektoru(soru: str) -> list[float]:
    return model().encode("query: " + soru, normalize_embeddings=True).tolist()


def arama_sql() -> str:
    """sql/rag_arama.sql'deki sorgu. Parametreler: %(soru_vektoru)s, %(k)s."""
    return ARAMA_SQL_DOSYASI.read_text(encoding="utf-8")
