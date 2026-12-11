"""EVDS'den seçilen serileri çekip tek bir "uzun" tabloya dönüştürür.

Çalıştırma:  .venv/bin/python -m src.fetch
Çıktı:       data/evds_long.csv

Uzun (long) tablo biçimi: her satır = bir serinin bir tarihteki tek değeri.
    tarih | seri_kodu | seri_adi | siklik | deger
Bu biçim, sıklıkları farklı serileri aynı tabloda tutabilmek ve ileride
PostgreSQL'deki `observations` tablosuna doğrudan yazabilmek için seçildi.
"""

from __future__ import annotations

import os
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

from src.series import SERIES, START_DATE

BASE_URL = "https://evds3.tcmb.gov.tr/igmevdsms-dis/"
OUTPUT = Path("data/evds_long.csv")
MAX_ROWS = 1000  # EVDS'nin tek istekte döndürdüğü en fazla satır

_MONTHLY = re.compile(r"^\d{4}-\d{1,2}$")  # aylık veri: "2026-11"


def parse_tarih(text: str) -> pd.Timestamp:
    """EVDS'nin 'Tarih' alanını tarihe çevirir.

    Günlük/haftalık veri "GG-AA-YYYY" (06-11-2026), aylık veri "YYYY-A"
    (2026-11) biçiminde gelir. Aylık değer ayın ilk gününe yazılır.
    """
    if _MONTHLY.match(text):
        year, month = text.split("-")
        return pd.Timestamp(year=int(year), month=int(month), day=1)
    return pd.to_datetime(text, format="%d-%m-%Y")


def fetch_group(codes: list[str], start: str, end: str, key: str) -> list[dict]:
    """Aynı sıklıktaki serileri tek istekte çeker, ham 'items' listesini döndürür."""
    url = f"{BASE_URL}series={'-'.join(codes)}&startDate={start}&endDate={end}&type=json"
    resp = requests.get(url, headers={"key": key}, timeout=60)
    if resp.status_code == 403:
        raise RuntimeError("EVDS anahtarı reddedildi (403). .env dosyasını kontrol et.")
    resp.raise_for_status()

    items = resp.json().get("items", [])
    if len(items) >= MAX_ROWS:
        # EVDS bir istekte en fazla 1000 satır döndürür ve fazlasını sessizce keser
        # (en ESKİ tarihler atılır). totalCount da kesilmiş sayıyı bildirdiği için
        # ona güvenilemez. Tam sınırda gelen yanıtı eksik kabul et.
        raise RuntimeError(f"{start}-{end} aralığı {MAX_ROWS} satır sınırına takıldı; aralığı küçült.")
    return items


def year_ranges(start: str, end: str) -> list[tuple[str, str]]:
    """GG-AA-YYYY biçimindeki [start, end] aralığını takvim yıllarına böler.

    En sık seri iş günü (~260 satır/yıl) olduğu için yıllık parçalar 1000 sınırının
    çok altında kalır.
    """
    s = pd.to_datetime(start, format="%d-%m-%Y")
    e = pd.to_datetime(end, format="%d-%m-%Y")
    ranges = []
    for year in range(s.year, e.year + 1):
        lo = max(s, pd.Timestamp(year=year, month=1, day=1))
        hi = min(e, pd.Timestamp(year=year, month=12, day=31))
        ranges.append((lo.strftime("%d-%m-%Y"), hi.strftime("%d-%m-%Y")))
    return ranges


def to_long(items: list[dict], names: dict[str, str], frequency: str) -> pd.DataFrame:
    """Ham EVDS satırlarını uzun tabloya çevirir. Boş değerler atılır."""
    rows = []
    for item in items:
        tarih = parse_tarih(item["Tarih"])
        for code, name in names.items():
            raw = item.get(code.replace(".", "_"))  # EVDS sütun adında '.' yerine '_' kullanır
            if raw in (None, ""):
                continue
            rows.append(
                {"tarih": tarih, "seri_kodu": code, "seri_adi": name,
                 "siklik": frequency, "deger": float(raw)}
            )
    return pd.DataFrame(rows, columns=["tarih", "seri_kodu", "seri_adi", "siklik", "deger"])


def drop_duplicate_dates(df: pd.DataFrame) -> pd.DataFrame:
    """Aynı seri + tarih için gelen tekrar satırları atar.

    Yıl yıl çekerken, yıl sınırına denk gelen hafta (ör. 01.01.2016 haftası)
    iki komşu yılın isteğinde de gelir. Değerler aynıysa birini tutmak güvenlidir;
    farklıysa hangisinin doğru olduğunu bilemeyiz, o yüzden hata verilir.
    """
    keys = ["seri_kodu", "tarih"]
    conflicts = df.groupby(keys)["deger"].nunique()
    conflicts = conflicts[conflicts > 1]
    if not conflicts.empty:
        raise RuntimeError(f"Aynı tarih için farklı değerler geldi:\n{conflicts}")
    return df.drop_duplicates(subset=keys, keep="first")


def main() -> int:
    load_dotenv()
    key = os.getenv("EVDS_API_KEY", "").strip()
    if not key or key.startswith("buraya_"):
        print("EVDS_API_KEY bulunamadı. .env dosyasına anahtarını yaz.")
        return 1

    end = date.today().strftime("%d-%m-%Y")
    frames = []
    for frequency, names in SERIES.items():
        items = []
        for lo, hi in year_ranges(START_DATE, end):
            items += fetch_group(list(names), lo, hi, key)
        frames.append(to_long(items, names, frequency))
        print(f"{frequency:9s}: {len(items)} tarih çekildi")

    df = drop_duplicate_dates(pd.concat(frames, ignore_index=True))
    df = df.sort_values(["seri_kodu", "tarih"])
    OUTPUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUTPUT, index=False)

    summary = df.groupby("seri_adi").agg(
        gozlem=("deger", "size"), ilk=("tarih", "min"), son=("tarih", "max"), son_deger=("deger", "last")
    )
    print(f"\n{OUTPUT} yazıldı: {len(df)} satır, {df['seri_kodu'].nunique()} seri\n")
    print(summary.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
