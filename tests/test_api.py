"""src/api.py için testler. Veritabanına bağlanmaz: psycopg.connect sahte bir
bağlantıyla değiştirilir, sorgu sonuçları testte elle verilir."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from fastapi.exceptions import ResponseValidationError
from fastapi.testclient import TestClient

from src import api


class FakeConn:
    """psycopg bağlantısını taklit eder: execute çağrılarını kaydeder ve her
    execute için sıradaki sonucu döndürür (endpoint birden çok sorgu atabilir)."""

    def __init__(self, results):
        self.results = list(results)
        self.calls: list[tuple[str, tuple | dict | None]] = []
        self._current = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        self._current = self.results.pop(0)
        return self

    def fetchall(self):
        return self._current

    def fetchone(self):
        return self._current


@pytest.fixture
def fake_db(monkeypatch):
    """Kullanım: conn = fake_db(sonuç1, sonuç2, ...). Her execute sıradaki sonucu alır."""

    def install(*results):
        conn = FakeConn(results)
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
    conn = fake_db(("2026-11", Decimal("39.76"), Decimal("30.08"), Decimal("7.44")))
    resp = client.get("/reel-faiz", params={"ay": "2026-11"})
    assert resp.status_code == 200
    assert resp.json() == {
        "ay": "2026-11",
        "mevduat_faizi": 39.76,
        "yillik_enflasyon": 30.08,
        "reel_faiz": 7.44,
    }
    # "2026-11" ayın ilk günü olarak SQL'e gitmeli.
    sql, params = conn.calls[0]
    assert params == ("2026-11-01",)
    assert "f.ay = %s" in sql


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


# --- /seriler/{kod}/gozlemler ----------------------------------------------------


def test_gozlemler_returns_rows_in_order(fake_db):
    conn = fake_db(
        (1,),  # seri var
        [(date(2026, 11, 27), Decimal("38.70")), (date(2026, 12, 4), Decimal("41.88"))],
    )
    resp = client.get(
        "/seriler/TP.TRY.MT04/gozlemler",
        params={"baslangic": "2026-11-20", "bitis": "2026-12-31"},
    )
    assert resp.status_code == 200
    assert resp.json() == [
        {"tarih": "2026-11-27", "deger": 38.7},
        {"tarih": "2026-12-04", "deger": 41.88},
    ]
    _, params = conn.calls[1]
    assert params == {"kod": "TP.TRY.MT04", "bas": date(2026, 11, 20), "bit": date(2026, 12, 31)}


def test_gozlemler_without_range_sends_nulls(fake_db):
    conn = fake_db((1,), [])
    resp = client.get("/seriler/TP.TRY.MT04/gozlemler")
    assert resp.status_code == 200
    assert resp.json() == []  # seri var ama veri yok: 404 değil boş liste
    assert conn.calls[1][1] == {"kod": "TP.TRY.MT04", "bas": None, "bit": None}


def test_gozlemler_unknown_series_is_404(fake_db):
    conn = fake_db(None)
    resp = client.get("/seriler/YOK/gozlemler")
    assert resp.status_code == 404
    assert len(conn.calls) == 1  # gözlem sorgusuna hiç geçilmedi


def test_gozlemler_reversed_range_is_422(fake_db):
    conn = fake_db()
    resp = client.get(
        "/seriler/TP.TRY.MT04/gozlemler",
        params={"baslangic": "2026-12-01", "bitis": "2026-01-01"},
    )
    assert resp.status_code == 422
    assert conn.calls == []


@pytest.mark.parametrize("tarih", ["dun", "2026-13-01", "2026-02-30"])
def test_gozlemler_bad_date_is_422(fake_db, tarih):
    conn = fake_db()
    resp = client.get("/seriler/TP.TRY.MT04/gozlemler", params={"baslangic": tarih})
    assert resp.status_code == 422
    assert conn.calls == []


# --- /reel-faiz/gecmis -------------------------------------------------------------


def test_reel_faiz_gecmis_returns_all_months(fake_db):
    conn = fake_db([
        ("2026-10", Decimal("40.59"), Decimal("29.77"), Decimal("8.34")),
        ("2026-11", Decimal("39.76"), Decimal("30.08"), Decimal("7.44")),
    ])
    resp = client.get("/reel-faiz/gecmis")
    assert resp.status_code == 200
    assert [r["ay"] for r in resp.json()] == ["2026-10", "2026-11"]
    assert resp.json()[1]["reel_faiz"] == 7.44
    sql, params = conn.calls[0]
    assert params == ()
    assert sql.rstrip().endswith("ORDER BY f.ay")


def test_reel_faiz_gecmis_with_start(fake_db):
    conn = fake_db([])
    resp = client.get("/reel-faiz/gecmis", params={"baslangic": "2024-01"})
    assert resp.status_code == 200
    sql, params = conn.calls[0]
    assert params == ("2024-01-01",)
    assert "f.ay >= %s" in sql


def test_reel_faiz_gecmis_bad_start_is_422(fake_db):
    conn = fake_db()
    assert client.get("/reel-faiz/gecmis", params={"baslangic": "2024"}).status_code == 422
    assert conn.calls == []


# --- Pydantic cevap modelleri -----------------------------------------------------


def test_response_model_rejects_incomplete_answer(monkeypatch):
    """Sorgu beklenmedik biçimde eksik veri dönerse API bunu sessizce göndermemeli."""
    monkeypatch.setattr(api, "_reel_faiz_satiri", lambda row: {"ay": "2026-11"})
    conn = FakeConn([("2026-11", 1, 2, 3)])
    monkeypatch.setattr(api.psycopg, "connect", lambda url: conn)
    with pytest.raises(ResponseValidationError):
        client.get("/reel-faiz", params={"ay": "2026-11"})


def test_openapi_documents_response_shapes():
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    assert {"Seri", "SonDeger", "Gozlem", "ReelFaiz"} <= set(schemas)
    assert set(schemas["ReelFaiz"]["required"]) == {"ay", "mevduat_faizi", "yillik_enflasyon", "reel_faiz"}


# --- /ara (PPK metinlerinde anlamsal arama) ---------------------------------------


@pytest.fixture
def sahte_arama(monkeypatch):
    """Embedding modeli ve veritabanı olmadan: api.ppk_ara'yı taklit eder."""
    cagrilar = []

    def fake(conn, soru, k):
        cagrilar.append((soru, k))
        return [{
            "sayi": "2020-15", "tarih": date(2020, 3, 17),
            "url": "https://www.tcmb.gov.tr/x", "metin": "Koronavirüs salgını...",
            "benzerlik": Decimal("0.868"),
        }]

    monkeypatch.setattr(api, "ppk_ara", fake)
    monkeypatch.setattr(api.psycopg, "connect", lambda url: FakeConn([]))
    return cagrilar


def test_ara_returns_sources(sahte_arama):
    resp = client.get("/ara", params={"soru": "Pandemi döneminde ne yapıldı?", "k": 3})
    assert resp.status_code == 200
    assert resp.json() == [{
        "sayi": "2020-15", "tarih": "2020-03-17", "url": "https://www.tcmb.gov.tr/x",
        "metin": "Koronavirüs salgını...", "benzerlik": 0.868,
    }]
    assert sahte_arama == [("Pandemi döneminde ne yapıldı?", 3)]


def test_ara_default_k_is_5(sahte_arama):
    client.get("/ara", params={"soru": "enflasyon"})
    assert sahte_arama == [("enflasyon", 5)]


@pytest.mark.parametrize("params", [
    {},                               # soru yok
    {"soru": "ab"},                   # çok kısa
    {"soru": "x" * 301},              # çok uzun
    {"soru": "enflasyon", "k": 0},
    {"soru": "enflasyon", "k": 21},
    {"soru": "enflasyon", "k": "beş"},
])
def test_ara_bad_input_is_422_and_never_searches(sahte_arama, params):
    assert client.get("/ara", params=params).status_code == 422
    assert sahte_arama == []


# --- /cevap (RAG: arama + dil modeli) --------------------------------------------------


@pytest.fixture
def sahte_rag(monkeypatch):
    kayit = {"ara": [], "uret": []}
    parca = {
        "sayi": "2020-15", "tarih": date(2020, 3, 17), "url": "https://www.tcmb.gov.tr/x",
        "metin": "Koronavirüs salgını...", "benzerlik": Decimal("0.868"),
    }

    def fake_ara(conn, soru, k):
        kayit["ara"].append((soru, k))
        return [parca]

    def fake_uret(soru, parcalar):
        kayit["uret"].append((soru, parcalar))
        return {"cevap": "Faiz indirildi [1].", "model": "gemini-3.5-flash-lite", "kullanilan": [1]}

    monkeypatch.setattr(api, "ppk_ara", fake_ara)
    monkeypatch.setattr(api, "cevap_uret", fake_uret)
    monkeypatch.setattr(api.psycopg, "connect", lambda url: FakeConn([]))
    return kayit


def test_cevap_returns_answer_with_sources(sahte_rag):
    resp = client.get("/cevap", params={"soru": "Pandemide ne yapıldı?", "k": 3})
    assert resp.status_code == 200
    body = resp.json()
    assert body["cevap"] == "Faiz indirildi [1]."
    assert body["model"] == "gemini-3.5-flash-lite"
    assert body["kullanilan"] == [1]
    assert [k["sayi"] for k in body["kaynaklar"]] == ["2020-15"]
    assert body["kaynaklar"][0]["benzerlik"] == 0.868
    # Modele, aramanın bulduğu parçaların aynısı verildi.
    assert sahte_rag["ara"] == [("Pandemide ne yapıldı?", 3)]
    assert sahte_rag["uret"][0][1][0]["sayi"] == "2020-15"


def test_cevap_model_error_is_503_with_message(sahte_rag, monkeypatch):
    def down(soru, parcalar):
        raise api.CevapHatasi("GEMINI_API_KEY ayarlı değil.")

    monkeypatch.setattr(api, "cevap_uret", down)
    resp = client.get("/cevap", params={"soru": "enflasyon hedefi"})
    assert resp.status_code == 503
    assert resp.json() == {"detail": "GEMINI_API_KEY ayarlı değil."}


@pytest.mark.parametrize("params", [{"soru": "ab"}, {"soru": "enflasyon", "k": 11}, {}])
def test_cevap_bad_input_never_calls_model(sahte_rag, params):
    assert client.get("/cevap", params=params).status_code == 422
    assert sahte_rag["uret"] == [] and sahte_rag["ara"] == []
