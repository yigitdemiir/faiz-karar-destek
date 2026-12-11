"""EVDS bağlantı testi.

.env dosyasındaki EVDS_API_KEY ile TCMB EVDS3 web servisinden küçük bir veri çeker.
Çalıştırma:  .venv/bin/python -m src.evds_check

EVDS3 kuralları (TCMB "EVDS Web Servis Kılavuzu", Aralık 2026):
- Taban adres: https://evds3.tcmb.gov.tr/igmevdsms-dis/
- Anahtar URL'de DEĞİL, HTTP başlığında "key" olarak gönderilir.
- Anahtar yoksa veya yanlışsa servis 403 döner.
- Tarih biçimi: GG-AA-YYYY
"""

import os
import sys

import requests
from dotenv import load_dotenv

BASE_URL = "https://evds3.tcmb.gov.tr/igmevdsms-dis/"
TEST_SERIES = "TP.DK.USD.A"  # USD alış kuru: her iş günü yayımlanır, test için uygun


def main() -> int:
    load_dotenv()
    key = os.getenv("EVDS_API_KEY", "").strip()
    if not key or key.startswith("buraya_"):
        print("EVDS_API_KEY bulunamadı. .env dosyasına anahtarını yaz (bkz. .env.example).")
        return 1

    url = f"{BASE_URL}series={TEST_SERIES}&startDate=01-12-2026&endDate=10-12-2026&type=json"
    resp = requests.get(url, headers={"key": key}, timeout=30)

    if resp.status_code == 403:
        print("403: Anahtar reddedildi. EVDS'de Profilim > API Key Kopyala ile tekrar kopyala.")
        return 1
    resp.raise_for_status()

    items = resp.json().get("items", [])
    print(f"Bağlantı başarılı: {TEST_SERIES} için {len(items)} gözlem geldi.")
    for row in items[:3]:
        print(" ", row)
    return 0


if __name__ == "__main__":
    sys.exit(main())
