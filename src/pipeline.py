"""Veri hattının tamamı tek komutta: EVDS'den çek -> CSV -> PostgreSQL.

Çalıştırma:  .venv/bin/python -m src.pipeline
Log dosyası: logs/pipeline.log (ekrana da yazılır)

Her adım bir öncekinin başarılı olmasına bağlı. Bir adım hata verirse hat durur,
hata log'a yazılır ve komut 1 koduyla çıkar. Böylece ileride bunu otomatik
çalıştıran bir zamanlayıcı (cron, GitHub Actions) hatayı fark edebilir.
"""

from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from src.fetch import get_key, run_fetch
from src.load import run_load

LOG_FILE = Path("logs/pipeline.log")
log = logging.getLogger("pipeline")


def setup_logging() -> None:
    LOG_FILE.parent.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(LOG_FILE, encoding="utf-8")],
    )


def main() -> int:
    setup_logging()
    load_dotenv()
    key, url = get_key(), os.getenv("DATABASE_URL")
    if not key or not url:
        log.error("Eksik ayar: %s. .env dosyasını kontrol et.",
                  ", ".join(n for n, v in [("EVDS_API_KEY", key), ("DATABASE_URL", url)] if not v))
        return 1

    started = time.monotonic()
    log.info("Veri hattı başladı.")
    try:
        log.info("1/2 EVDS'den çekiliyor...")
        run_fetch(key)
        log.info("2/2 Veritabanına yükleniyor...")
        run_load(url)
    except Exception:
        # Hatanın tamamını (hangi satırda, neden) log'a yaz; sonra hattı durdur.
        log.exception("Veri hattı HATA ile durdu.")
        return 1
    log.info("Veri hattı bitti (%.1f sn).", time.monotonic() - started)
    return 0


if __name__ == "__main__":
    sys.exit(main())
