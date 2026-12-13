"""Gerçek veritabanında çalışan testler: sahte bağlantılı testler SQL'in kendisini
denetleyemez (ör. LAG'den önce filtreleme hatası), bunlar denetler.

Veritabanına ulaşılamazsa (ör. GitHub Actions'ta) atlanır."""

from __future__ import annotations

import os

import psycopg
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from src import api

load_dotenv()
URL = os.getenv("DATABASE_URL")


def _db_ready() -> bool:
    if not URL:
        return False
    try:
        with psycopg.connect(URL, connect_timeout=2) as conn:
            conn.execute("SELECT 1 FROM observations LIMIT 1")
        return True
    except psycopg.Error:
        return False


DB_READY = _db_ready()
pytestmark = pytest.mark.skipif(not DB_READY, reason="PostgreSQL'e ulaşılamıyor")

client = TestClient(api.app)


def test_reel_faiz_matches_sql_exercise_06():
    # sql/alistirmalar/06_reel_faiz.sql'in Kasım 2026 satırı.
    resp = client.get("/reel-faiz", params={"ay": "2026-11"})
    assert resp.status_code == 200
    assert resp.json() == {
        "ay": "2026-11",
        "mevduat_faizi": 39.76,
        "yillik_enflasyon": 30.08,
        "reel_faiz": 7.44,
    }


def test_reel_faiz_first_month_with_12_months_history():
    # Veri 2015-01'de başlıyor: 2015-12 için 12 ay öncesi yok, 2016-01 için var.
    assert client.get("/reel-faiz", params={"ay": "2015-12"}).status_code == 404
    assert client.get("/reel-faiz", params={"ay": "2016-01"}).status_code == 200


def test_seriler_lists_all_ten():
    kodlar = [s["kod"] for s in client.get("/seriler").json()]
    assert len(kodlar) == 10
    assert kodlar == sorted(kodlar)


def test_reel_faiz_gecmis_agrees_with_single_month():
    gecmis = client.get("/reel-faiz/gecmis").json()
    assert gecmis[0]["ay"] == "2016-01"  # 12 ay geçmişi olan ilk ay
    aylar = [r["ay"] for r in gecmis]
    assert aylar == sorted(aylar)
    kasim = next(r for r in gecmis if r["ay"] == "2026-11")
    assert kasim == client.get("/reel-faiz", params={"ay": "2026-11"}).json()


def test_gozlemler_range_is_inclusive():
    rows = client.get(
        "/seriler/TP.TRY.MT04/gozlemler",
        params={"baslangic": "2026-11-27", "bitis": "2026-12-04"},
    ).json()
    assert rows == [
        {"tarih": "2026-11-27", "deger": 38.7},
        {"tarih": "2026-12-04", "deger": 41.88},
    ]


def _model_cached() -> bool:
    """Model bu bilgisayarda indirilmiş mi? İnternete çıkmadan bakar (CI'da indirme yapılmasın)."""
    if not DB_READY:
        return False
    try:
        from sentence_transformers import SentenceTransformer

        from src import rag
        SentenceTransformer(rag.MODEL_ADI, local_files_only=True)
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _model_cached(), reason="Embedding modeli bu bilgisayarda yok")
def test_ara_finds_pandemic_decision():
    # sql/rag_arama.sql (senin sorgun) + gerçek model + gerçek veri.
    sonuc = client.get("/ara", params={"soru": "Pandemi döneminde Merkez Bankası ne yaptı?", "k": 3}).json()
    assert [r["sayi"] for r in sonuc] == ["2020-15", "2020-58", "2020-49"]
    assert sonuc[0]["benzerlik"] >= sonuc[1]["benzerlik"] >= sonuc[2]["benzerlik"]
    assert sonuc[0]["url"].startswith("https://www.tcmb.gov.tr/")
