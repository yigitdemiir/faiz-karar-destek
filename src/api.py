"""Faiz verilerini sunan API. Çalıştırma: .venv/bin/uvicorn src.api:app --reload"""

import os
import threading
from contextlib import asynccontextmanager
from datetime import date

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from src import rag
from src.ara import ara as ppk_ara
from src.cevap import CevapHatasi
from src.cevap import uret as cevap_uret

# 1. Adresi öğren: .env dosyasını okur, DATABASE_URL'i alır.
#    (Sunucu açılırken bir kez çalışır, her istekte değil.)
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Embedding modelini sunucu açılırken arka planda yükle (~10 sn). Böylece
    # ilk /ara isteği yüklemeyi beklemez; diğer endpoint'ler bu sırada zaten çalışır.
    threading.Thread(target=rag.model, daemon=True).start()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Faiz Karar Destek API",
    description="TCMB EVDS verileriyle mevduat faizi, enflasyon ve reel faiz. Yatırım tavsiyesi değildir.",
    version="0.5.0",
)


# --- Cevap modelleri (Pydantic) -------------------------------------------------
# Her endpoint'in döndürdüğü verinin "şekli". FastAPI bunlarla:
#  - cevabı göndermeden önce doğrular (eksik/yanlış alan varsa hata verir),
#  - Decimal -> float, date -> "YYYY-AA-GG" çevirisini yapar,
#  - /docs sayfasında cevabın biçimini gösterir.


class Saglik(BaseModel):
    durum: str = Field(examples=["ok"])


class Seri(BaseModel):
    kod: str = Field(description="EVDS seri kodu", examples=["TP.TRY.MT04"])
    ad: str = Field(description="Projedeki kısa ad", examples=["mevduat_1yil"])
    siklik: str = Field(description="haftalik, is_gunu ya da aylik", examples=["haftalik"])


class SonDeger(BaseModel):
    kod: str
    tarih: date
    deger: float


class Gozlem(BaseModel):
    tarih: date
    deger: float


class ReelFaiz(BaseModel):
    ay: str = Field(description="YYYY-AA", examples=["2026-11"])
    mevduat_faizi: float = Field(description="1 yıllık mevduat faizinin (MT04) aylık ortalaması, %")
    yillik_enflasyon: float = Field(description="TÜFE'nin 12 ay öncesine göre değişimi, %")
    reel_faiz: float = Field(description="Fisher: ((1+i)/(1+π) - 1) * 100, %")


class AramaSonucu(BaseModel):
    sayi: str = Field(description="TCMB duyuru sayısı", examples=["2020-15"])
    tarih: date = Field(description="Karar tarihi")
    url: str = Field(description="Kararın TCMB sitesindeki adresi (kaynak)")
    metin: str = Field(description="Soruya en yakın parça")
    benzerlik: float = Field(description="1'e yakın = anlamca daha yakın. Mutlak değer değil, sıralama önemli.")


class Cevap(BaseModel):
    cevap: str = Field(description="Dil modelinin kaynaklara dayanarak yazdığı cevap; [1], [2] kaynak numaraları")
    model: str = Field(description="Cevabı yazan model")
    kaynaklar: list[AramaSonucu] = Field(description="Modele verilen parçalar; cevaptaki [i], listenin i. elemanı")
    kullanilan: list[int] = Field(description="Cevapta atıf yapılan kaynak numaraları")


AY_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


# --- Endpoint'ler --------------------------------------------------------------


@app.get("/saglik", response_model=Saglik)
def saglik():
    return {"durum": "ok"}


@app.get("/seriler", response_model=list[Seri])
def seriler():
    # 2. Bağlan: blok bitince bağlantı kendiliğinden kapanır.
    with psycopg.connect(DATABASE_URL) as conn:
        # 3. Sorguyu çalıştır, bütün satırları al.
        #    rows bir tuple listesi: [("TP.APIFON4", "tcmb_fonlama_maliyeti", "is_gunu"), ...]
        rows = conn.execute("SELECT kod, ad, siklik FROM series ORDER BY kod").fetchall()

    # 4. Her tuple'ı sözlüğe çevir. Tuple'ın 3 parçası sırasıyla kod, ad, siklik.
    sonuc = []
    for kod, ad, siklik in rows:
        sonuc.append({"kod": kod, "ad": ad, "siklik": siklik})

    # 5. Listeyi döndür; FastAPI onu JSON'a çevirir.
    return sonuc


@app.get("/seriler/{kod}/son", response_model=SonDeger)
def seri_son_deger(kod: str):
    # {kod}: URL'deki o parça (ör. TP.TRY.MT04) fonksiyona "kod" parametresi olarak gelir.
    with psycopg.connect(DATABASE_URL) as conn:
        # %s: değeri psycopg güvenle yerleştirir. Asla f-string ile SQL'e gömme;
        # kötü niyetli biri kod yerine SQL yazarsa (SQL injection) veritabanında çalışır.
        row = conn.execute(
            """
            SELECT tarih, deger
            FROM observations
            WHERE seri_kodu = %s
            ORDER BY tarih DESC
            LIMIT 1
            """,
            (kod,),  # tek elemanlı tuple: sondaki virgül şart
        ).fetchone()

    # fetchone() satır yoksa None döner: böyle bir seri yok.
    if row is None:
        raise HTTPException(status_code=404, detail=f"'{kod}' kodlu bir seri bulunamadı.")

    tarih, deger = row
    return {"kod": kod, "tarih": tarih, "deger": deger}


@app.get("/seriler/{kod}/gozlemler", response_model=list[Gozlem])
def seri_gozlemleri(
    kod: str,
    # date tipi: FastAPI "2024-01-31" metnini date'e çevirir, geçersizse 422 döner.
    baslangic: date | None = Query(default=None, description="Bu tarih dahil, YYYY-AA-GG"),
    bitis: date | None = Query(default=None, description="Bu tarih dahil, YYYY-AA-GG"),
):
    if baslangic and bitis and baslangic > bitis:
        raise HTTPException(status_code=422, detail="baslangic, bitis'ten sonra olamaz.")

    with psycopg.connect(DATABASE_URL) as conn:
        # Önce seri var mı bak: yoksa 404. (Seri var ama aralıkta veri yoksa boş liste döner;
        # ikisini ayırmak için ayrı sorgu gerekiyor.)
        if conn.execute("SELECT 1 FROM series WHERE kod = %s", (kod,)).fetchone() is None:
            raise HTTPException(status_code=404, detail=f"'{kod}' kodlu bir seri bulunamadı.")

        # NULL ise o sınır uygulanmaz: "%s IS NULL OR tarih >= %s".
        rows = conn.execute(
            """
            SELECT tarih, deger
            FROM observations
            WHERE seri_kodu = %(kod)s
              AND (%(bas)s::date IS NULL OR tarih >= %(bas)s::date)
              AND (%(bit)s::date IS NULL OR tarih <= %(bit)s::date)
            ORDER BY tarih
            """,
            {"kod": kod, "bas": baslangic, "bit": bitis},
        ).fetchall()

    return [{"tarih": tarih, "deger": deger} for tarih, deger in rows]


# sql/alistirmalar/06_reel_faiz.sql'deki sorgu. Bütün aylar için hesaplar;
# tek ay ya da geçmiş, sonuna eklenen filtreyle seçilir.
# Dikkat: LAG(deger, 12) için TÜFE'nin TÜM geçmişi lazım. Ay filtresi bu yüzden
# en sonda (dış sorguda) uygulanıyor; içeride filtrelersek 12 ay önce görünmez ve
# enflasyon NULL çıkar (alıştırma 06'nın (b) sorusu).
REEL_FAIZ_SQL = """
WITH faiz_tablosu AS (
    SELECT date_trunc('month', tarih)::date AS ay, avg(deger) AS faiz
    FROM observations
    WHERE seri_kodu = 'TP.TRY.MT04'
    GROUP BY ay
),
tufe_tablosu AS (
    SELECT date_trunc('month', tarih)::date AS ay,
           (deger / lag(deger, 12) OVER (ORDER BY tarih) - 1) * 100 AS yillik_enflasyon
    FROM observations
    WHERE seri_kodu = 'TP.TUKFIY2025.GENEL'
)
SELECT to_char(f.ay, 'YYYY-MM'),
       round(f.faiz, 2),
       round(t.yillik_enflasyon, 2),
       round(((1 + f.faiz / 100) / (1 + t.yillik_enflasyon / 100) - 1) * 100, 2)
FROM faiz_tablosu f
JOIN tufe_tablosu t ON f.ay = t.ay
WHERE t.yillik_enflasyon IS NOT NULL
"""


def _reel_faiz_satiri(row) -> dict:
    ay, mevduat_faizi, yillik_enflasyon, reel = row
    return {
        "ay": ay,
        "mevduat_faizi": mevduat_faizi,
        "yillik_enflasyon": yillik_enflasyon,
        "reel_faiz": reel,
    }


@app.get("/reel-faiz", response_model=ReelFaiz)
def reel_faiz(
    # Query(...): ?ay=... parametresi. pattern uymazsa (ör. ay=kasim, ay=2026-13)
    # FastAPI fonksiyonu hiç çalıştırmadan 422 döner.
    ay: str = Query(pattern=AY_PATTERN, description="Ay, YYYY-AA biçiminde (ör. 2026-11)"),
):
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(REEL_FAIZ_SQL + "  AND f.ay = %s::date", (f"{ay}-01",)).fetchone()

    # Satır gelmeyen durumlar: o ayın TÜFE'si henüz yayımlanmamış (INNER JOIN eşleşmez)
    # ya da veri 2015'te başladığı için 12 ay öncesi yok (enflasyon NULL).
    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"{ay} için reel faiz hesaplanamıyor: o ayın faizi, TÜFE'si ya da 12 ay önceki TÜFE'si yok.",
        )

    return _reel_faiz_satiri(row)


@app.get("/reel-faiz/gecmis", response_model=list[ReelFaiz])
def reel_faiz_gecmis(
    baslangic: str | None = Query(default=None, pattern=AY_PATTERN, description="Bu ay dahil, YYYY-AA"),
):
    """Hesaplanabilen bütün aylar, eskiden yeniye. Panelin grafiği bunu kullanır."""
    sql = REEL_FAIZ_SQL
    params: tuple = ()
    if baslangic:
        sql += "  AND f.ay >= %s::date"
        params = (f"{baslangic}-01",)

    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(sql + " ORDER BY f.ay", params).fetchall()

    return [_reel_faiz_satiri(r) for r in rows]


@app.get("/ara", response_model=list[AramaSonucu])
def ara(
    soru: str = Query(min_length=3, max_length=300, description="Doğal dilde soru"),
    k: int = Query(default=5, ge=1, le=20, description="Kaç sonuç"),
):
    """PPK karar metinlerinde anlamsal arama: soruya anlamca en yakın k parça, kaynak linkiyle.

    İlk istek birkaç saniye sürer (embedding modeli belleğe yüklenir), sonrakiler hızlıdır.
    """
    with psycopg.connect(DATABASE_URL) as conn:
        return ppk_ara(conn, soru, k)


@app.get("/cevap", response_model=Cevap, responses={503: {"description": "Dil modeli kullanılamıyor (anahtar, kota, bağlantı)"}})
def cevap(
    soru: str = Query(min_length=3, max_length=300, description="Doğal dilde soru"),
    k: int = Query(default=5, ge=1, le=10, description="Modele verilecek parça sayısı"),
):
    """RAG: soruya en yakın k karar parçasını bulur, dil modeline (Gemini) okutup kaynaklı cevap yazdırır.

    Her çağrı Gemini API'nin ücretsiz kotasından bir istek harcar ve birkaç saniye sürer.
    """
    with psycopg.connect(DATABASE_URL) as conn:
        parcalar = ppk_ara(conn, soru, k)
    try:
        sonuc = cevap_uret(soru, parcalar)
    except CevapHatasi as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return {**sonuc, "kaynaklar": parcalar}
