"""Panel testleri. API'ye bağlanmaz: requests.get ve api_client fonksiyonları taklit edilir.

İki katman:
- api_client: API cevaplarını tabloya çevirme ve hata mesajları.
- app.py: Streamlit'in AppTest aracıyla sayfa baştan sona çalıştırılır, ekrandaki
  özet kutuları ve hata durumları kontrol edilir.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest
import requests
import streamlit as st
from streamlit.testing.v1 import AppTest

PANEL = Path(__file__).resolve().parents[1] / "panel"
sys.path.insert(0, str(PANEL))  # app.py "import api_client" diyor; aynı modülü kullanalım.
import api_client  # noqa: E402


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload
        self.text = str(payload)

    def json(self):
        return self._payload


# --- api_client --------------------------------------------------------------------


def test_connection_error_gives_actionable_message(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("refused")

    monkeypatch.setattr(api_client.requests, "get", boom)
    with pytest.raises(api_client.APIHatasi, match="uvicorn src.api:app"):
        api_client.seriler()


def test_non_200_shows_api_detail(monkeypatch):
    monkeypatch.setattr(
        api_client.requests, "get",
        lambda *a, **k: FakeResponse(404, {"detail": "'YOK' kodlu bir seri bulunamadı."}),
    )
    with pytest.raises(api_client.APIHatasi, match="404.*YOK"):
        api_client.gozlemler("YOK")


def test_gozlemler_parses_dates_and_sends_only_given_params(monkeypatch):
    seen = {}

    def fake_get(url, params=None, timeout=None):
        seen.update(url=url, params=params)
        return FakeResponse(200, [{"tarih": "2026-12-04", "deger": 41.88}])

    monkeypatch.setattr(api_client.requests, "get", fake_get)
    df = api_client.gozlemler("TP.TRY.MT04", baslangic="2026-12-01")
    assert seen["url"].endswith("/seriler/TP.TRY.MT04/gozlemler")
    assert seen["params"] == {"baslangic": "2026-12-01"}  # bitis=None gönderilmedi
    assert pd.api.types.is_datetime64_any_dtype(df["tarih"])
    assert df["deger"].tolist() == [41.88]


def test_empty_answer_keeps_columns(monkeypatch):
    monkeypatch.setattr(api_client.requests, "get", lambda *a, **k: FakeResponse(200, []))
    df = api_client.reel_faiz_gecmis()
    assert df.empty
    assert list(df.columns) == ["ay", "mevduat_faizi", "yillik_enflasyon", "reel_faiz"]


def test_reel_faiz_gecmis_parses_months(monkeypatch):
    monkeypatch.setattr(
        api_client.requests, "get",
        lambda *a, **k: FakeResponse(200, [
            {"ay": "2026-11", "mevduat_faizi": 39.76, "yillik_enflasyon": 30.08, "reel_faiz": 7.44},
        ]),
    )
    df = api_client.reel_faiz_gecmis()
    assert df["ay"].iloc[0] == pd.Timestamp("2026-11-01")


# --- app.py (Streamlit AppTest) ----------------------------------------------------

SERILER = pd.DataFrame(
    [("TP.APIFON4", "tcmb_fonlama_maliyeti", "is_gunu"), ("TP.TRY.MT04", "mevduat_1yil", "haftalik")],
    columns=["kod", "ad", "siklik"],
)
REEL = pd.DataFrame({
    "ay": pd.to_datetime(["2026-10-01", "2026-11-01"]),
    "mevduat_faizi": [40.59, 39.76],
    "yillik_enflasyon": [29.77, 30.08],
    "reel_faiz": [8.34, 7.44],
})


def _gozlem(kod, baslangic=None, bitis=None):
    son = {"TP.TRY.MT04": [38.70, 41.88], "TP.APIFON4": [39.00, 39.00]}[kod]
    return pd.DataFrame({"tarih": pd.to_datetime(["2026-11-27", "2026-12-04"]), "deger": son})


@pytest.fixture
def fake_api(monkeypatch):
    st.cache_data.clear()  # önceki testin önbelleği karışmasın
    monkeypatch.setattr(api_client, "seriler", lambda: SERILER)
    monkeypatch.setattr(api_client, "reel_faiz_gecmis", lambda baslangic=None: REEL)
    monkeypatch.setattr(api_client, "gozlemler", _gozlem)
    yield monkeypatch
    st.cache_data.clear()


def _run():
    return AppTest.from_file(str(PANEL / "app.py"), default_timeout=30).run()


def test_app_shows_latest_figures(fake_api):
    at = _run()
    assert not at.exception
    kutular = {m.label: (m.value, m.delta) for m in at.metric}
    assert kutular["1 yıllık mevduat faizi"] == ("%41.88", "+3.18 puan")
    assert kutular["TCMB fonlama maliyeti"] == ("%39.00", "+0.00 puan")
    assert kutular["Yıllık enflasyon (Kasım 2026)"] == ("%30.08", "+0.31 puan")
    assert kutular["Reel faiz (Kasım 2026)"] == ("%7.44", "-0.90 puan")
    assert not at.error


def test_app_shows_error_when_api_is_down(fake_api):
    def down():
        raise api_client.APIHatasi("API'ye ulaşılamadı (test).")

    fake_api.setattr(api_client, "seriler", down)
    at = _run()
    assert not at.exception
    assert [e.value for e in at.error] == ["API'ye ulaşılamadı (test)."]
    assert len(at.metric) == 0  # yarım sayfa çizilmedi


def test_app_warns_on_empty_data(fake_api):
    fake_api.setattr(api_client, "reel_faiz_gecmis", lambda baslangic=None: REEL.iloc[0:0])
    at = _run()
    assert not at.exception
    assert "src.pipeline" in at.warning[0].value
    assert len(at.metric) == 0


# --- Arama bölümü -------------------------------------------------------------------


def test_client_ara_sends_question_and_k(monkeypatch):
    seen = {}

    def fake_get(url, params=None, timeout=None):
        seen.update(url=url, params=params, timeout=timeout)
        return FakeResponse(200, [])

    monkeypatch.setattr(api_client.requests, "get", fake_get)
    assert api_client.ara("pandemi", k=3) == []
    assert seen["url"].endswith("/ara")
    assert seen["params"] == {"soru": "pandemi", "k": 3}
    assert seen["timeout"] >= 30  # ilk aramada model yükleniyor


SONUC = {
    "sayi": "2020-15", "tarih": "2020-03-17", "url": "https://www.tcmb.gov.tr/x",
    "metin": "Koronavirüs salgını öncesi dönemde...", "benzerlik": 0.868,
}


def _soru_kutusu(at):
    return next(t for t in at.text_input if t.label == "Soru")


def test_app_search_shows_results_with_source_link(fake_api):
    sorulan = []
    fake_api.setattr(api_client, "ara", lambda soru, k=5: sorulan.append((soru, k)) or [SONUC])
    at = _run()
    _soru_kutusu(at).input("  Pandemi döneminde ne yapıldı?  ").run()
    assert not at.exception
    assert sorulan == [("Pandemi döneminde ne yapıldı?", 5)]  # boşluklar kırpıldı
    md = " ".join(m.value for m in at.markdown)
    assert "[2020-15 sayılı duyuru](https://www.tcmb.gov.tr/x)" in md
    assert "17.03.2020" in md and "0.868" in md


def test_app_search_not_called_for_empty_or_short_question(fake_api):
    sorulan = []
    fake_api.setattr(api_client, "ara", lambda soru, k=5: sorulan.append(soru) or [])
    at = _run()
    assert sorulan == []  # sayfa açılınca arama yapılmaz
    _soru_kutusu(at).input("ab").run()
    assert sorulan == []
    assert any("daha uzun" in i.value for i in at.info)


def test_app_search_error_shows_message_once(fake_api):
    def down(soru, k=5):
        raise api_client.APIHatasi("API 500 döndü (/ara): x")

    fake_api.setattr(api_client, "ara", down)
    at = _run()
    _soru_kutusu(at).input("enflasyon hedefi").run()
    assert not at.exception
    assert [e.value for e in at.error] == ["API 500 döndü (/ara): x"]
    assert not any("bulunamadı" in i.value for i in at.info)  # hata + "sonuç yok" birlikte değil


def test_app_search_no_results(fake_api):
    fake_api.setattr(api_client, "ara", lambda soru, k=5: [])
    at = _run()
    _soru_kutusu(at).input("enflasyon hedefi").run()
    assert any("bulunamadı" in i.value for i in at.info)


# --- Yapay zekâ ile cevapla ---------------------------------------------------------------


CEVAP = {"cevap": "Merkez Bankası faizi indirdi [1].", "model": "gemini-3.5-flash-lite",
         "kaynaklar": [SONUC], "kullanilan": [1]}


def _cevap_dugmesi(at):
    return next(b for b in at.button if b.label == "Yapay zekâ ile cevapla")


def test_app_answer_only_after_button_and_survives_rerun(fake_api):
    fake_api.setattr(api_client, "ara", lambda soru, k=5: [SONUC])
    istekler = []
    fake_api.setattr(api_client, "cevap", lambda soru, k=5: istekler.append(soru) or CEVAP)
    at = _run()
    _soru_kutusu(at).input("  Pandemide ne yapıldı?  ").run()
    assert istekler == []  # düğmeye basılmadan ücretli istek yok
    _cevap_dugmesi(at).click().run()
    assert istekler == ["Pandemide ne yapıldı?"]
    md = " ".join(m.value for m in at.markdown)
    assert "Merkez Bankası faizi indirdi [1]." in md
    assert "**[1] 17.03.2020**" in md  # cevaptaki [1] kaynak kutusunda görünüyor
    at.run()  # başka bir sebeple yenilenme: cevap kalır, istek tekrarlanmaz
    assert "Merkez Bankası faizi indirdi [1]." in " ".join(m.value for m in at.markdown)
    assert istekler == ["Pandemide ne yapıldı?"]


def test_app_old_answer_hidden_for_new_question(fake_api):
    fake_api.setattr(api_client, "ara", lambda soru, k=5: [SONUC])
    fake_api.setattr(api_client, "cevap", lambda soru, k=5: CEVAP)
    at = _run()
    _soru_kutusu(at).input("Pandemide ne yapıldı?").run()
    _cevap_dugmesi(at).click().run()
    _soru_kutusu(at).input("Enflasyon hedefi kaç?").run()
    assert "Merkez Bankası faizi indirdi" not in " ".join(m.value for m in at.markdown)


def test_app_answer_error_is_shown(fake_api):
    fake_api.setattr(api_client, "ara", lambda soru, k=5: [SONUC])

    def down(soru, k=5):
        raise api_client.APIHatasi("API 503 döndü (/cevap): GEMINI_API_KEY ayarlı değil.")

    fake_api.setattr(api_client, "cevap", down)
    at = _run()
    _soru_kutusu(at).input("Pandemide ne yapıldı?").run()
    _cevap_dugmesi(at).click().run()
    assert not at.exception
    assert [e.value for e in at.error] == ["API 503 döndü (/cevap): GEMINI_API_KEY ayarlı değil."]
    assert "**[1] 17.03.2020**" in " ".join(m.value for m in at.markdown)  # kaynaklar yine görünür


def test_client_cevap_uses_long_timeout(monkeypatch):
    seen = {}

    def fake_get(url, params=None, timeout=None):
        seen.update(url=url, params=params, timeout=timeout)
        return FakeResponse(200, CEVAP)

    monkeypatch.setattr(api_client.requests, "get", fake_get)
    assert api_client.cevap("pandemi") == CEVAP
    assert seen["url"].endswith("/cevap") and seen["params"] == {"soru": "pandemi", "k": 5}
    assert seen["timeout"] >= 60
