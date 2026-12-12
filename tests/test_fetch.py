"""src/fetch.py testleri. İnternete çıkmaz; EVDS yanıtları sahte nesnelerle taklit edilir.

Çalıştırma:  .venv/bin/pytest
"""

import pandas as pd
import pytest

from src import fetch
from src.fetch import drop_duplicate_dates, fetch_group, parse_tarih, to_long, year_ranges


# --- parse_tarih -------------------------------------------------------------

@pytest.mark.parametrize(
    "text, expected",
    [
        ("06-11-2026", "2026-11-06"),  # günlük/haftalık biçim: GG-AA-YYYY
        ("01-01-2015", "2015-01-01"),
        ("2026-11", "2026-11-01"),     # aylık biçim: ayın ilk gününe yazılır
        ("2026-1", "2026-01-01"),      # EVDS tek haneli ayı başına sıfır koymadan gönderir
    ],
)
def test_parse_tarih_iki_bicimi_de_okur(text, expected):
    assert parse_tarih(text) == pd.Timestamp(expected)


def test_parse_tarih_gun_ve_ayi_karistirmaz():
    # 02-03 Mart'ın 2'si olmalı, Şubat'ın 3'ü değil
    assert parse_tarih("02-03-2026") == pd.Timestamp("2026-03-02")


def test_parse_tarih_bozuk_girdide_hata_verir():
    with pytest.raises(ValueError):
        parse_tarih("2026/11/06")


# --- year_ranges -------------------------------------------------------------

def test_year_ranges_tam_yillari_boler():
    assert year_ranges("01-01-2015", "31-12-2016") == [
        ("01-01-2015", "31-12-2015"),
        ("01-01-2016", "31-12-2016"),
    ]


def test_year_ranges_yari_yillari_korur():
    assert year_ranges("15-06-2020", "10-02-2021") == [
        ("15-06-2020", "31-12-2020"),
        ("01-01-2021", "10-02-2021"),
    ]


def test_year_ranges_tek_yil():
    assert year_ranges("05-03-2026", "11-12-2026") == [("05-03-2026", "11-12-2026")]


def test_year_ranges_bosluk_ve_cakisma_birakmaz():
    ranges = year_ranges("01-01-2015", "11-12-2026")
    assert len(ranges) == 12
    for (_, prev_end), (next_start, _) in zip(ranges, ranges[1:]):
        gap = pd.to_datetime(next_start, format="%d-%m-%Y") - pd.to_datetime(prev_end, format="%d-%m-%Y")
        assert gap == pd.Timedelta(days=1)


# --- to_long -----------------------------------------------------------------

def test_to_long_satirlari_uzun_tabloya_cevirir():
    items = [
        {"Tarih": "04-12-2026", "TP_TRY_MT02": "43.73000000", "TP_KTF17": "52.89000000"},
    ]
    df = to_long(items, {"TP.TRY.MT02": "mevduat_3ay", "TP.KTF17": "kredi_ticari"}, "haftalik")

    assert list(df.columns) == ["tarih", "seri_kodu", "seri_adi", "siklik", "deger"]
    assert len(df) == 2
    row = df[df["seri_kodu"] == "TP.TRY.MT02"].iloc[0]
    assert row["tarih"] == pd.Timestamp("2026-12-04")
    assert row["seri_adi"] == "mevduat_3ay"
    assert row["siklik"] == "haftalik"
    assert row["deger"] == pytest.approx(43.73)


def test_to_long_bos_degerleri_atar():
    items = [
        {"Tarih": "01-12-2026", "TP_KTF17": None},
        {"Tarih": "02-12-2026", "TP_KTF17": ""},
        {"Tarih": "03-12-2026"},  # sütun hiç yok
        {"Tarih": "04-12-2026", "TP_KTF17": "52.89"},
    ]
    df = to_long(items, {"TP.KTF17": "kredi_ticari"}, "haftalik")
    assert len(df) == 1
    assert df.iloc[0]["tarih"] == pd.Timestamp("2026-12-04")


def test_to_long_bos_listede_dogru_sutunlarla_bos_tablo_dondurur():
    df = to_long([], {"TP.KTF17": "kredi_ticari"}, "haftalik")
    assert df.empty
    assert list(df.columns) == ["tarih", "seri_kodu", "seri_adi", "siklik", "deger"]


# --- drop_duplicate_dates ----------------------------------------------------

def _df(rows):
    return pd.DataFrame(rows, columns=["seri_kodu", "tarih", "deger"])


def test_ayni_degerli_tekrari_atar():
    t = pd.Timestamp("2016-01-01")
    df = _df([("A", t, 1.0), ("A", t, 1.0), ("B", t, 2.0)])
    result = drop_duplicate_dates(df)
    assert len(result) == 2
    assert sorted(result["seri_kodu"]) == ["A", "B"]


def test_farkli_degerli_tekrarda_hata_verir():
    t = pd.Timestamp("2016-01-01")
    df = _df([("A", t, 1.0), ("A", t, 9.0)])
    with pytest.raises(RuntimeError, match="farklı değerler"):
        drop_duplicate_dates(df)


def test_farkli_serilerde_ayni_tarih_tekrar_sayilmaz():
    t = pd.Timestamp("2016-01-01")
    df = _df([("A", t, 1.0), ("B", t, 1.0)])
    assert len(drop_duplicate_dates(df)) == 2


# --- fetch_group (EVDS yanıtı taklit edilir) ---------------------------------

class FakeResponse:
    def __init__(self, status_code=200, items=None):
        self.status_code = status_code
        self._items = items or []

    def json(self):
        return {"totalCount": len(self._items), "items": self._items}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_fetch_group_anahtari_basliga_koyar_url_ye_koymaz(monkeypatch):
    captured = {}

    def fake_get(url, headers, timeout):
        captured.update(url=url, headers=headers)
        return FakeResponse(items=[{"Tarih": "01-12-2026", "TP_KTF17": "1"}])

    monkeypatch.setattr(fetch.requests, "get", fake_get)
    items = fetch_group(["TP.KTF17", "TP.KTFTUK"], "01-01-2026", "31-12-2026", "GIZLI")

    assert len(items) == 1
    assert captured["headers"] == {"key": "GIZLI"}
    assert "GIZLI" not in captured["url"]
    assert "series=TP.KTF17-TP.KTFTUK" in captured["url"]
    assert "startDate=01-01-2026&endDate=31-12-2026" in captured["url"]


def test_fetch_group_403te_anlasilir_hata_verir(monkeypatch):
    monkeypatch.setattr(fetch.requests, "get", lambda *a, **k: FakeResponse(status_code=403))
    with pytest.raises(RuntimeError, match="403"):
        fetch_group(["TP.KTF17"], "01-01-2026", "31-12-2026", "yanlis")


def test_fetch_group_1000_satir_sinirinda_hata_verir(monkeypatch):
    # EVDS veriyi sessizce kestiğinde tam 1000 satır döner (ve totalCount da 1000 der)
    items = [{"Tarih": "01-01-2026", "TP_KTF17": "1"}] * fetch.MAX_ROWS
    monkeypatch.setattr(fetch.requests, "get", lambda *a, **k: FakeResponse(items=items))
    with pytest.raises(RuntimeError, match="sınırına takıldı"):
        fetch_group(["TP.KTF17"], "01-01-2015", "31-12-2026", "k")


def test_fetch_group_sinirin_hemen_altini_kabul_eder(monkeypatch):
    items = [{"Tarih": "01-01-2026", "TP_KTF17": "1"}] * (fetch.MAX_ROWS - 1)
    monkeypatch.setattr(fetch.requests, "get", lambda *a, **k: FakeResponse(items=items))
    assert len(fetch_group(["TP.KTF17"], "01-01-2026", "31-12-2026", "k")) == fetch.MAX_ROWS - 1


# --- get_with_retry: geçici hatalarda tekrar deneme -------------------------

def scripted_get(monkeypatch, outcomes):
    """requests.get'i sırayla verilen sonuçları döndüren sahte bir fonksiyonla değiştirir.
    Sonuç bir istisna ise fırlatılır. Kaç kez çağrıldığını döndürür."""
    calls = []

    def fake_get(*args, **kwargs):
        outcome = outcomes[len(calls)]
        calls.append(outcome)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(fetch.requests, "get", fake_get)
    return calls


def test_retry_recovers_after_transient_failures(monkeypatch):
    calls = scripted_get(monkeypatch, [fetch.requests.ConnectionError(), FakeResponse(503), FakeResponse(200)])
    waits = []
    resp = fetch.get_with_retry("u", {}, sleep=waits.append)
    assert resp.status_code == 200
    assert len(calls) == 3
    assert waits == [2.0, 4.0]  # bekleme her seferinde ikiye katlanıyor


def test_retry_gives_up_after_max_attempts(monkeypatch):
    calls = scripted_get(monkeypatch, [FakeResponse(503)] * 3)
    waits = []
    with pytest.raises(RuntimeError, match="3 denemede"):
        fetch.get_with_retry("u", {}, sleep=waits.append)
    assert len(calls) == 3
    assert waits == [2.0, 4.0]  # son denemeden sonra boşuna beklemiyor


def test_retry_does_not_retry_permanent_errors(monkeypatch):
    # 403 (anahtar yanlış) tekrar denemekle düzelmez: tek istek, hiç bekleme.
    calls = scripted_get(monkeypatch, [FakeResponse(403)])
    waits = []
    resp = fetch.get_with_retry("u", {}, sleep=waits.append)
    assert resp.status_code == 403
    assert len(calls) == 1 and waits == []


def test_retry_handles_timeout(monkeypatch):
    calls = scripted_get(monkeypatch, [fetch.requests.Timeout(), FakeResponse(200)])
    assert fetch.get_with_retry("u", {}, sleep=lambda s: None).status_code == 200
    assert len(calls) == 2
