"""PPK karar metinlerini parçalayıp vektöre çevirir ve PostgreSQL'e (pgvector) yazar.

Çalıştırma:  .venv/bin/python -m src.ppk_index
Önce:        .venv/bin/python -m src.ppk_fetch          (data/ppk_kararlar.jsonl)
             psql -d faiz_karar_destek -f sql/rag_schema.sql

Kararlar:
- Her çalıştırmada parçalar baştan yazılır (silip yeniden ekleme, tek işlemde).
  Yüz civarı karar için birkaç saniye sürer; "hangi parça değişti" takibine gerek yok.
- Vektöre çevrilen metin = bağlam başlığı + parça. Veritabanında ise parçanın
  kendisi saklanır (kullanıcıya gösterilecek olan bu).
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector

from src.ppk_fetch import OUTPUT as KARARLAR
from src.rag import baglam_basligi, parca_vektorleri, parcala

log = logging.getLogger(__name__)


def kararlari_oku(path: Path = KARARLAR) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(satir) for satir in f if satir.strip()]


def satirlari_hazirla(kararlar: list[dict], vektorlestir=parca_vektorleri) -> list[tuple]:
    """(sayi, sira, metin, embedding) satırları."""
    satirlar = []
    for k in kararlar:
        parcalar = parcala(k["paragraflar"])
        baslik = baglam_basligi(k["tarih"])
        vektorler = vektorlestir([f"{baslik}\n{p}" for p in parcalar])
        for sira, (metin, v) in enumerate(zip(parcalar, vektorler, strict=True)):
            satirlar.append((k["sayi"], sira, metin, v))
    return satirlar


def run_index(url: str, path: Path = KARARLAR) -> dict:
    kararlar = kararlari_oku(path)
    basla = time.monotonic()
    satirlar = satirlari_hazirla(kararlar)
    log.info("%d karar -> %d parça vektöre çevrildi (%.1f sn).", len(kararlar), len(satirlar), time.monotonic() - basla)

    with psycopg.connect(url) as conn:
        register_vector(conn)  # Python listesi <-> pgvector "vector" tipi
        with conn.transaction(), conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO ppk_kararlar (sayi, tarih, baslik, url) VALUES (%s, %s, %s, %s)
                ON CONFLICT (sayi) DO UPDATE
                   SET tarih = EXCLUDED.tarih, baslik = EXCLUDED.baslik, url = EXCLUDED.url
                """,
                [(k["sayi"], k["tarih"], k["baslik"], k["url"]) for k in kararlar],
            )
            cur.execute("DELETE FROM ppk_parcalar")
            cur.executemany(
                "INSERT INTO ppk_parcalar (sayi, sira, metin, embedding) VALUES (%s, %s, %s, %s::vector)",
                satirlar,
            )
    return {"karar": len(kararlar), "parca": len(satirlar)}


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    load_dotenv()
    url = os.getenv("DATABASE_URL")
    if not url:
        log.error("DATABASE_URL bulunamadı. .env dosyasına ekle (bkz. .env.example).")
        return 1
    if not KARARLAR.exists():
        log.error("%s yok. Önce: .venv/bin/python -m src.ppk_fetch", KARARLAR)
        return 1
    try:
        sonuc = run_index(url)
    except Exception:
        log.exception("İndeksleme başarısız.")
        return 1
    log.info("Bitti: %d karar, %d parça veritabanında.", sonuc["karar"], sonuc["parca"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
