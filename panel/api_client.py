"""Panelin API ile konuştuğu tek yer. Panel veritabanına doğrudan bağlanmaz.

Streamlit'ten bağımsız tutuldu: böylece testte Streamlit çalıştırmadan denenebilir.
"""

from __future__ import annotations

import os

import pandas as pd
import requests

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = 10


class APIHatasi(Exception):
    """API'ye ulaşılamadı ya da beklenmeyen bir cevap döndü. Mesajı kullanıcıya gösterilir."""


def _get(path: str, params: dict | None = None, timeout: float = TIMEOUT):
    url = f"{API_URL}{path}"
    try:
        resp = requests.get(url, params=params, timeout=timeout)
    except (requests.ConnectionError, requests.Timeout) as exc:
        raise APIHatasi(
            f"API'ye ulaşılamadı ({API_URL}). Önce API'yi başlat: "
            ".venv/bin/uvicorn src.api:app --reload"
        ) from exc

    if resp.status_code != 200:
        try:
            detay = resp.json().get("detail")
        except ValueError:
            detay = resp.text[:200]
        raise APIHatasi(f"API {resp.status_code} döndü ({path}): {detay}")
    return resp.json()


def seriler() -> pd.DataFrame:
    """kod, ad, siklik kolonlu tablo."""
    return pd.DataFrame(_get("/seriler"), columns=["kod", "ad", "siklik"])


def son_deger(kod: str) -> dict:
    return _get(f"/seriler/{kod}/son")


def gozlemler(kod: str, baslangic: str | None = None, bitis: str | None = None) -> pd.DataFrame:
    """tarih (datetime), deger kolonlu tablo, eskiden yeniye."""
    params = {k: v for k, v in {"baslangic": baslangic, "bitis": bitis}.items() if v}
    df = pd.DataFrame(_get(f"/seriler/{kod}/gozlemler", params), columns=["tarih", "deger"])
    df["tarih"] = pd.to_datetime(df["tarih"])
    return df


def reel_faiz_gecmis(baslangic: str | None = None) -> pd.DataFrame:
    """ay (datetime, ayın ilk günü), mevduat_faizi, yillik_enflasyon, reel_faiz."""
    params = {"baslangic": baslangic} if baslangic else None
    df = pd.DataFrame(
        _get("/reel-faiz/gecmis", params),
        columns=["ay", "mevduat_faizi", "yillik_enflasyon", "reel_faiz"],
    )
    df["ay"] = pd.to_datetime(df["ay"], format="%Y-%m")
    return df


def ara(soru: str, k: int = 5) -> list[dict]:
    """PPK karar metinlerinde anlamsal arama. Her sonuç: sayi, tarih, url, metin, benzerlik."""
    # İlk aramada API embedding modelini yüklüyor (~10 sn); süreyi geniş tut.
    return _get("/ara", {"soru": soru, "k": k}, timeout=60)


def cevap(soru: str, k: int = 5) -> dict:
    """RAG cevabı: {cevap, model, kaynaklar, kullanilan}. Gemini API'ye istek atar."""
    return _get("/cevap", {"soru": soru, "k": k}, timeout=120)
