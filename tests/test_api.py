"""src/api.py için testler. Veritabanına bağlanmaz: psycopg.connect sahte bir
bağlantıyla değiştirilir, sorgu sonuçları testte elle verilir."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from src import api


class FakeConn:
    """psycopg bağlantısını taklit eder: execute çağrılarını kaydeder,
    önceden verilen sonucu döndürür."""

    def __init__(self, result):
        self.result = result
        self.calls: list[tuple[str, tuple | None]] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        return self

    def fetchall(self):
        return self.result

    def fetchone(self):
        return self.result


@pytest.fixture
def fake_db(monkeypatch):
    """Kullanım: conn = fake_db(sonuç). api.py'deki her bağlantı bu conn olur."""

    def install(result):
        conn = FakeConn(result)
        monkeypatch.setattr(api.psycopg, "connect", lambda url: conn)
        return conn

    return install


client = TestClient(api.app)


def test_saglik():
    resp = client.get("/saglik")
    assert resp.status_code == 200
    assert resp.json() == {"durum": "ok"}


def test_seriler_turns_rows_into_dicts(fake_db):
    fake_db([
        ("TP.APIFON4", "tcmb_fonlama_maliyeti", "is_gunu"),
        ("TP.KTF17", "kredi_ticari", "haftalik"),
    ])
    resp = client.get("/seriler")
    assert resp.status_code == 200
    assert resp.json() == [
        {"kod": "TP.APIFON4", "ad": "tcmb_fonlama_maliyeti", "siklik": "is_gunu"},
        {"kod": "TP.KTF17", "ad": "kredi_ticari", "siklik": "haftalik"},
    ]


def test_seriler_empty_table_returns_empty_list(fake_db):
    fake_db([])
    resp = client.get("/seriler")
    assert resp.status_code == 200
    assert resp.json() == []


def test_son_deger_returns_latest(fake_db):
    conn = fake_db((date(2026, 12, 4), Decimal("41.88000000")))
    resp = client.get("/seriler/TP.TRY.MT04/son")
    assert resp.status_code == 200
    assert resp.json() == {"kod": "TP.TRY.MT04", "tarih": "2026-12-04", "deger": 41.88}
    # Kod SQL metnine gömülmemeli, ayrı parametre olarak gitmeli.
    sql, params = conn.calls[0]
    assert params == ("TP.TRY.MT04",)
    assert "TP.TRY.MT04" not in sql


def test_son_deger_unknown_code_is_404(fake_db):
    fake_db(None)
    resp = client.get("/seriler/YOK/son")
    assert resp.status_code == 404
    assert "YOK" in resp.json()["detail"]


def test_son_deger_injection_attempt_stays_a_parameter(fake_db):
    conn = fake_db(None)
    evil = "x';DROP TABLE series;--"
    resp = client.get(f"/seriler/{evil}/son")
    assert resp.status_code == 404
    sql, params = conn.calls[0]
    assert params == (evil,)
    assert "DROP" not in sql


def test_reel_faiz_returns_values(fake_db):
    conn = fake_db((Decimal("39.76"), Decimal("30.08"), Decimal("7.44")))
    resp = client.get("/reel-faiz", params={"ay": "2026-11"})
    assert resp.status_code == 200
    assert resp.json() == {
        "ay": "2026-11",
        "mevduat_faizi": 39.76,
        "yillik_enflasyon": 30.08,
        "reel_faiz": 7.44,
    }
    # "2026-11" ayın ilk günü olarak SQL'e gitmeli.
    assert conn.calls[0][1] == ("2026-11-01",)


def test_reel_faiz_missing_month_is_404(fake_db):
    fake_db(None)
    resp = client.get("/reel-faiz", params={"ay": "2026-12"})
    assert resp.status_code == 404
    assert "2026-12" in resp.json()["detail"]


@pytest.mark.parametrize("ay", ["kasim", "2026-13", "2026-00", "2026-1", "26-11", "2026-11-01", ""])
def test_reel_faiz_bad_format_is_422_and_never_hits_db(fake_db, ay):
    conn = fake_db(None)
    resp = client.get("/reel-faiz", params={"ay": ay})
    assert resp.status_code == 422
    assert conn.calls == []


def test_reel_faiz_without_param_is_422(fake_db):
    conn = fake_db(None)
    resp = client.get("/reel-faiz")
    assert resp.status_code == 422
    assert conn.calls == []
