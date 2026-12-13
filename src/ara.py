"""PPK metinlerinde anlamsal arama, komut satırından.

Çalıştırma:  .venv/bin/python -m src.ara "Pandemi döneminde Merkez Bankası ne yaptı?"
             .venv/bin/python -m src.ara "enflasyon hedefi" --k 5

Arama sorgusu sql/rag_arama.sql dosyasından okunur.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys

import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector

from src.rag import arama_sql, soru_vektoru

BEKLENEN_KOLONLAR = ["sayi", "tarih", "url", "metin", "benzerlik"]


def ara(conn, soru: str, k: int = 5) -> list[dict]:
    """Soruya anlamca en yakın k parça, en benzerden başlayarak."""
    register_vector(conn)
    cur = conn.execute(arama_sql(), {"soru_vektoru": soru_vektoru(soru), "k": k})
    kolonlar = [d.name for d in cur.description]
    if kolonlar != BEKLENEN_KOLONLAR:
        raise ValueError(f"Sorgu şu kolonları döndürmeli: {BEKLENEN_KOLONLAR}. Dönen: {kolonlar}")
    return [dict(zip(kolonlar, satir)) for satir in cur.fetchall()]


def main() -> int:
    logging.basicConfig(level=logging.WARNING)
    parser = argparse.ArgumentParser(description="PPK karar metinlerinde anlamsal arama")
    parser.add_argument("soru")
    parser.add_argument("--k", type=int, default=5, help="kaç sonuç (varsayılan 5)")
    args = parser.parse_args()

    load_dotenv()
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        sonuclar = ara(conn, args.soru, args.k)

    for i, s in enumerate(sonuclar, 1):
        print(f"\n{i}. {s['tarih']}  ({s['sayi']})  benzerlik {float(s['benzerlik']):.3f}")
        print(f"   {s['url']}")
        print("   " + s["metin"][:300].replace("\n", "\n   ") + ("…" if len(s["metin"]) > 300 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
