"""data/evds_long.csv dosyasını PostgreSQL'e yükler.

Çalıştırma:  .venv/bin/python -m src.load
Önce:        .venv/bin/python -m src.fetch   (CSV'yi üretir)
             psql -d faiz_karar_destek -f sql/schema.sql   (tabloları kurar)

Kararlar:
- Değerler NUMERIC'e Decimal olarak yazılır: CSV'deki metin, float'a çevrilmeden
  doğrudan ondalık sayıya dönüşür, yuvarlama hatası olmaz.
- Var olan bir tarih yeniden gelirse değer GÜNCELLENİR (TCMB revizyonları içeri girsin).
  Değer değişmemişse satıra hiç dokunulmaz.
- Her şey tek bir işlem (transaction) içinde: yarıda hata olursa hiçbir şey yazılmaz.
"""

from __future__ import annotations

import csv
import logging
import os
import sys
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from src.series import DESCRIPTIONS, SERIES

INPUT = Path("data/evds_long.csv")

UPSERT_SERIES = """
    INSERT INTO series (kod, ad, siklik, aciklama)
    VALUES (%s, %s, %s, %s)
    ON CONFLICT (kod) DO UPDATE
       SET ad = EXCLUDED.ad, siklik = EXCLUDED.siklik, aciklama = EXCLUDED.aciklama
"""

# Geçici tablodan asıl tabloya tek komutla aktarım.
# WHERE ... IS DISTINCT FROM: değer aynıysa satırı yeniden yazma (gereksiz disk yazımı olmasın,
# ve "güncellendi" sayısı sadece gerçekten değişenleri göstersin).
MERGE_OBSERVATIONS = """
    INSERT INTO observations (seri_kodu, tarih, deger)
    SELECT seri_kodu, tarih, deger FROM staging
    ON CONFLICT (seri_kodu, tarih) DO UPDATE
       SET deger = EXCLUDED.deger
     WHERE observations.deger IS DISTINCT FROM EXCLUDED.deger
"""


def read_rows(path: Path) -> list[tuple[str, str, Decimal]]:
    """CSV'den (seri_kodu, tarih, deger) üçlülerini okur. Değer metinden Decimal'e çevrilir."""
    with path.open(newline="", encoding="utf-8") as f:
        return [(r["seri_kodu"], r["tarih"][:10], Decimal(r["deger"])) for r in csv.DictReader(f)]


def series_rows() -> list[tuple[str, str, str, str]]:
    """series.py'deki seçimleri series tablosu satırlarına çevirir (tek doğruluk kaynağı)."""
    return [
        (code, name, frequency, DESCRIPTIONS[code])
        for frequency, names in SERIES.items()
        for code, name in names.items()
    ]


def load(conn: psycopg.Connection, rows: list[tuple[str, str, Decimal]]) -> dict[str, int]:
    """Serileri ve gözlemleri tek işlemde yükler; eklenen/güncellenen sayılarını döndürür."""
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(UPSERT_SERIES, series_rows())

        before = cur.execute("SELECT count(*) FROM observations").fetchone()[0]

        cur.execute(
            "CREATE TEMP TABLE staging (LIKE observations INCLUDING DEFAULTS) ON COMMIT DROP"
        )
        with cur.copy("COPY staging (seri_kodu, tarih, deger) FROM STDIN") as copy:
            for row in rows:
                copy.write_row(row)

        cur.execute(MERGE_OBSERVATIONS)
        changed = cur.rowcount  # eklenen + gerçekten değişen satırlar

        after = cur.execute("SELECT count(*) FROM observations").fetchone()[0]

    inserted = after - before
    return {"okunan": len(rows), "eklenen": inserted, "guncellenen": changed - inserted,
            "toplam": after}


log = logging.getLogger(__name__)


def run_load(url: str, path: Path = INPUT) -> dict[str, int]:
    """CSV'yi okuyup veritabanına yükler, sayıları döndürür."""
    rows = read_rows(path)
    with psycopg.connect(url) as conn:
        stats = load(conn, rows)
    log.info("Okunan: %d | eklenen: %d | güncellenen: %d | tablodaki toplam: %d",
             stats["okunan"], stats["eklenen"], stats["guncellenen"], stats["toplam"])
    return stats


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_dotenv()
    url = os.getenv("DATABASE_URL")
    if not url:
        log.error("DATABASE_URL bulunamadı. .env dosyasına ekle (bkz. .env.example).")
        return 1
    if not INPUT.exists():
        log.error("%s yok. Önce: .venv/bin/python -m src.fetch", INPUT)
        return 1
    run_load(url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
