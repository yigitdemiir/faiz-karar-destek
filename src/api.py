"""Faiz verilerini sunan API. Çalıştırma: .venv/bin/uvicorn src.api:app --reload"""

import os

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query

# 1. Adresi öğren: .env dosyasını okur, DATABASE_URL'i alır.
#    (Sunucu açılırken bir kez çalışır, her istekte değil.)
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

app = FastAPI()

@app.get("/saglik")
def saglik():
    return {"durum":"ok"}


@app.get("/seriler")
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


@app.get("/seriler/{kod}/son")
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


# sql/alistirmalar/06_reel_faiz.sql'deki sorgunun tek aya indirgenmiş hâli.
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
SELECT round(f.faiz, 2),
       round(t.yillik_enflasyon, 2),
       round(((1 + f.faiz / 100) / (1 + t.yillik_enflasyon / 100) - 1) * 100, 2)
FROM faiz_tablosu f
JOIN tufe_tablosu t ON f.ay = t.ay
WHERE f.ay = %s::date
  AND t.yillik_enflasyon IS NOT NULL
"""


@app.get("/reel-faiz")
def reel_faiz(
    # Query(...): ?ay=... parametresi. pattern uymazsa (ör. ay=kasim, ay=2026-13)
    # FastAPI fonksiyonu hiç çalıştırmadan 422 döner.
    ay: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="Ay, YYYY-AA biçiminde (ör. 2026-11)"),
):
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(REEL_FAIZ_SQL, (f"{ay}-01",)).fetchone()

    # Satır gelmeyen durumlar: o ayın TÜFE'si henüz yayımlanmamış (INNER JOIN eşleşmez)
    # ya da veri 2015'te başladığı için 12 ay öncesi yok (enflasyon NULL).
    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"{ay} için reel faiz hesaplanamıyor: o ayın faizi, TÜFE'si ya da 12 ay önceki TÜFE'si yok.",
        )

    mevduat_faizi, yillik_enflasyon, reel = row
    return {
        "ay": ay,
        "mevduat_faizi": mevduat_faizi,
        "yillik_enflasyon": yillik_enflasyon,
        "reel_faiz": reel,
    }
