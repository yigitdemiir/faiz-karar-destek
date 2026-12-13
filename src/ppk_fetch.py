"""TCMB Para Politikası Kurulu (PPK) faiz kararı metinlerini indirir.

Çalıştırma:  .venv/bin/python -m src.ppk_fetch
Çıktı:       data/ppk_kararlar.jsonl  (her satır bir karar metni)

Kaynak: tcmb.gov.tr > Duyurular > Basın Duyuruları > {yıl}. Başlığı tam olarak
"Faiz Oranlarına İlişkin Basın Duyurusu (YYYY-NN)" olan duyurular PPK kararlarıdır.

Kararlar:
- Siteyi yormamak için her istek arasında bekleme var ve daha önce indirilen
  kararlar yeniden indirilmez (dosyada olan "sayi"lar atlanır).
- robots.txt yalnızca arama sonuçlarını yasaklıyor; duyuru sayfaları serbest.
- HTML'den yalnızca duyuru gövdesi (div.tcmb-content) alınır; menü, alt bilgi vb. alınmaz.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import time
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

from src.fetch import get_with_retry

SITE = "https://www.tcmb.gov.tr"
LISTE_URL = SITE + "/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Duyurular/Basin/{yil}"
OUTPUT = Path("data/ppk_kararlar.jsonl")
ILK_YIL = 2017
BEKLEME = 1.0  # saniye, istekler arası
HEADERS = {"User-Agent": "faiz-karar-destek (egitim amacli kisisel proje)"}

# 2017 başlıklarında tarih de var: "... Duyurusu - 14/09/2017, (2017-36)".
BASLIK = re.compile(r"^Faiz Oranlarına İlişkin Basın Duyurusu(?: - [\d/]+,)? \((\d{4}-\d{2,3})\)$")
AYLAR = {
    "ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6,
    "temmuz": 7, "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12,
}
BOSLUK_NOKTALAMA = re.compile(r"\s+([’'.,;:)])")
TARIH = re.compile(r"^(\d{1,2})\s+(\w+)\s+(\d{4})$")

log = logging.getLogger(__name__)


def parse_tr_tarih(text: str) -> date | None:
    """'10 Aralık 2026' -> date(2026, 12, 10). Tarih değilse None."""
    m = TARIH.match(text.strip())
    if not m:
        return None
    ay = AYLAR.get(m.group(2).lower().replace("i̇", "i"))
    if ay is None:
        return None
    return date(int(m.group(3)), ay, int(m.group(1)))


def parse_liste(html: str) -> list[dict]:
    """Yıl sayfasındaki PPK karar linkleri: [{"sayi", "baslik", "url"}], sayıya göre sıralı."""
    soup = BeautifulSoup(html, "html.parser")
    bulunan: dict[str, dict] = {}
    for a in soup.find_all("a", href=True):
        baslik = (a.get("title") or a.get_text()).strip()
        m = BASLIK.match(baslik)
        # Her karar iki kez linklenir (PDF ve HTML); HTML sayfasını al.
        if m and "/Duyurular/Basin/" in a["href"] and ".pdf" not in a["href"]:
            sayi = m.group(1)
            bulunan[sayi] = {"sayi": sayi, "baslik": baslik, "url": SITE + a["href"]}
    return [bulunan[k] for k in sorted(bulunan)]


def parse_karar(html: str) -> dict:
    """Karar sayfasından tarih ve paragrafları çıkarır."""
    soup = BeautifulSoup(html, "html.parser")
    govde = soup.select_one("div.tcmb-content")
    if govde is None:
        raise ValueError("Duyuru gövdesi (div.tcmb-content) bulunamadı; sayfa yapısı değişmiş olabilir.")

    tarih = None
    paragraflar = []
    for el in govde.find_all(["p", "li"]):
        metin = " ".join(el.get_text(" ", strip=True).split())
        # Satır içi etiketlerden (<strong> vb.) sonra noktalama/kesme işaretinden önce
        # kalan boşluğu sil: "yüzde 36 ’da" -> "yüzde 36’da".
        metin = BOSLUK_NOKTALAMA.sub(r"\1", metin)
        if not metin or metin.startswith("Sayı:"):
            continue
        if tarih is None and (t := parse_tr_tarih(metin)):
            tarih = t
            continue
        paragraflar.append(metin)

    if tarih is None:
        raise ValueError("Duyuru tarihi bulunamadı.")
    if not paragraflar:
        raise ValueError("Duyuruda paragraf bulunamadı.")
    return {"tarih": tarih.isoformat(), "paragraflar": paragraflar}


def mevcut_sayilar(path: Path = OUTPUT) -> set[str]:
    if not path.exists():
        return set()
    with path.open(encoding="utf-8") as f:
        return {json.loads(satir)["sayi"] for satir in f if satir.strip()}


def _get(url: str, sleep=time.sleep) -> str:
    resp = get_with_retry(url, headers=HEADERS, sleep=sleep)
    resp.raise_for_status()
    resp.encoding = "utf-8"
    return resp.text


def run_ppk_fetch(yillar: list[int], path: Path = OUTPUT, sleep=time.sleep) -> int:
    """Eksik kararları indirip dosyanın sonuna ekler. Eklenen karar sayısını döndürür."""
    path.parent.mkdir(parents=True, exist_ok=True)
    var = mevcut_sayilar(path)
    eklenen = 0
    with path.open("a", encoding="utf-8") as out:
        for yil in yillar:
            liste = parse_liste(_get(LISTE_URL.format(yil=yil), sleep))
            yeni = [k for k in liste if k["sayi"] not in var]
            log.info("%d: %d karar, %d yeni", yil, len(liste), len(yeni))
            sleep(BEKLEME)
            for k in yeni:
                karar = {**k, **parse_karar(_get(k["url"], sleep))}
                out.write(json.dumps(karar, ensure_ascii=False) + "\n")
                out.flush()  # yarıda kesilirse indirilenler kaybolmasın
                eklenen += 1
                sleep(BEKLEME)
    return eklenen


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    yillar = list(range(ILK_YIL, date.today().year + 1))
    try:
        eklenen = run_ppk_fetch(yillar)
    except Exception:
        log.exception("PPK metinleri indirilemedi.")
        return 1
    log.info("Bitti: %d yeni karar eklendi, toplam %d (%s).", eklenen, len(mevcut_sayilar()), OUTPUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
