"""RAG üretme adımı testleri. Gemini API'ye istek atmaz: istemci sahte bir nesneyle değiştirilir."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest
from google.genai import errors

from src import cevap as cevap_mod
from src.cevap import CevapHatasi, kullanici_mesaji, kullanilan_kaynaklar, uret

try:  # google-genai ortama göre httpx ya da httpx2 kullanır; hangisi kuruluysa
    import httpx2 as httpx
except ImportError:
    import httpx

PARCALAR = [
    {"sayi": "2020-15", "tarih": date(2020, 3, 17), "metin": "Koronavirüs salgını...", "url": "u1"},
    {"sayi": "2020-58", "tarih": "2020-09-24", "metin": "Normalleşme adımları...", "url": "u2"},
]


def _part(text, thought=None):
    return SimpleNamespace(text=text, thought=thought)


def _yanit(*metinler, finish="STOP", dusunce=None, block_reason=None, aday_yok=False):
    parts = ([_part(dusunce, thought=True)] if dusunce else []) + [_part(m) for m in metinler]
    aday = SimpleNamespace(content=SimpleNamespace(parts=parts), finish_reason=SimpleNamespace(name=finish))
    return SimpleNamespace(
        candidates=[] if aday_yok else [aday],
        prompt_feedback=SimpleNamespace(block_reason=block_reason) if block_reason else None,
    )


class FakeClient:
    def __init__(self, yanit=None, hata=None):
        self.cagrilar = []
        self._yanit, self._hata = yanit, hata
        self.models = SimpleNamespace(generate_content=self._gen)

    def _gen(self, **kwargs):
        self.cagrilar.append(kwargs)
        if self._hata:
            raise self._hata
        return self._yanit


@pytest.fixture(autouse=True)
def _varsayilan_model(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)


def test_kullanici_mesaji_numbers_sources_and_puts_question_last():
    m = kullanici_mesaji("Pandemide ne oldu?", PARCALAR)
    assert '<kaynak no="1" tarih="17.03.2020" sayi="2020-15">\nKoronavirüs salgını...\n</kaynak>' in m
    assert '<kaynak no="2" tarih="24.09.2020" sayi="2020-58">' in m
    assert m.index('no="1"') < m.index('no="2"')
    assert m.endswith("Soru: Pandemide ne oldu?")


@pytest.mark.parametrize("metin, n, beklenen", [
    ("A [1]. B [2][1].", 2, [1, 2]),
    ("Kaynak yok.", 3, []),
    ("[0] [4] [2]", 3, [2]),  # aralık dışı numaralar sayılmaz
])
def test_kullanilan_kaynaklar(metin, n, beklenen):
    assert kullanilan_kaynaklar(metin, n) == beklenen


def test_uret_sends_grounded_request_and_returns_text():
    client = FakeClient(_yanit("Faiz indirildi [1].", " Normalleşme başladı [2].", dusunce="iç düşünce"))
    sonuc = uret("Pandemide ne oldu?", PARCALAR, client=client)

    assert sonuc == {
        "cevap": "Faiz indirildi [1]. Normalleşme başladı [2].",  # düşünce bölümü yok
        "model": cevap_mod.VARSAYILAN_MODEL,
        "kullanilan": [1, 2],
    }
    istek = client.cagrilar[0]
    assert istek["model"] == cevap_mod.VARSAYILAN_MODEL
    assert istek["contents"] == kullanici_mesaji("Pandemide ne oldu?", PARCALAR)
    assert "Yalnızca" in istek["config"].system_instruction
    assert istek["config"].max_output_tokens == cevap_mod.MAX_TOKENS


def test_model_can_be_changed_from_env(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "baska-model")
    client = FakeClient(_yanit("Cevap [1]."))
    assert uret("soru", PARCALAR, client=client)["model"] == "baska-model"
    assert client.cagrilar[0]["model"] == "baska-model"


def test_uret_without_sources_does_not_call_model():
    client = FakeClient(_yanit("x"))
    with pytest.raises(CevapHatasi, match="bulunamadı"):
        uret("soru", [], client=client)
    assert client.cagrilar == []


@pytest.mark.parametrize("yanit, mesaj", [
    (_yanit("", finish="SAFETY"), "engelledi"),
    (_yanit("kısmi", finish="PROHIBITED_CONTENT"), "engelledi"),  # metin olsa da cevap sayılmaz
    (_yanit(block_reason="SAFETY"), "engelledi"),
    (_yanit(aday_yok=True), "döndürmedi"),
    (_yanit(), "boş"),
    (_yanit(dusunce="sadece düşünce"), "boş"),
])
def test_uret_blocked_or_empty_is_an_error_not_an_answer(yanit, mesaj):
    with pytest.raises(CevapHatasi, match=mesaj):
        uret("soru", PARCALAR, client=FakeClient(yanit))


def test_uret_marks_truncated_answer():
    sonuc = uret("soru", PARCALAR, client=FakeClient(_yanit("Yarım cevap [1]", finish="MAX_TOKENS")))
    assert sonuc["cevap"].endswith("(Cevap uzunluk sınırında kesildi.)")


def _api_hata(cls, code, status, message):
    return cls(code, {"error": {"code": code, "status": status, "message": message}})


@pytest.mark.parametrize("hata, mesaj", [
    (_api_hata(errors.ClientError, 429, "RESOURCE_EXHAUSTED", "quota"), "kotası doldu"),
    (_api_hata(errors.ClientError, 400, "INVALID_ARGUMENT", "API key not valid."), "geçersiz"),
    (_api_hata(errors.ClientError, 403, "PERMISSION_DENIED", "Consumer has been suspended."), "suspended"),
    (_api_hata(errors.ServerError, 503, "UNAVAILABLE", "overloaded"), "sunucu hatası"),
    (httpx.ConnectError("yok"), "bağlanılamadı"),
])
def test_uret_api_errors_become_readable_messages(hata, mesaj):
    with pytest.raises(CevapHatasi, match=mesaj):
        uret("soru", PARCALAR, client=FakeClient(hata=hata))


def test_uret_without_key_tells_how_to_get_one(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(CevapHatasi, match="GEMINI_API_KEY"):
        uret("soru", PARCALAR)


def test_uret_unrelated_error_is_not_hidden():
    with pytest.raises(ValueError, match="beklenmeyen"):
        uret("soru", PARCALAR, client=FakeClient(hata=ValueError("beklenmeyen")))
