"""RAG parçalarının testleri: PPK sayfalarını ayrıştırma, parçalama, indeks satırları, arama.

İnternete, embedding modeline ve veritabanına bağlanmaz: HTML örnekleri elle yazıldı,
vektörleştirme sahte bir fonksiyonla, bağlantı sahte bir nesneyle değiştirildi.
"""

from __future__ import annotations

import json
from datetime import date

import pytest

from src import ara as ara_mod
from src import ppk_fetch
from src.ppk_index import satirlari_hazirla
from src.rag import arama_sql, baglam_basligi, parcala

# --- ppk_fetch: liste sayfası -------------------------------------------------------

# PDF linki HTML linkinden SONRA da gelebilir; sıra ne olursa olsun HTML seçilmeli.
LISTE_HTML = """
<a href="/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Duyurular/Basin/2026/DUY2026-53"
   title="Faiz Oranlarına İlişkin Basın Duyurusu (2026-53)">Faiz Oranlarına İlişkin Basın Duyurusu (2026-53)</a>
<a href="/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Duyurular/Basin/2026/DUY2026-53.pdf?MOD=AJPERES"
   title="Faiz Oranlarına İlişkin Basın Duyurusu (2026-53)">PDF</a>
<a href="/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Duyurular/Basin/2026/DUY2026-01"
   title="Faiz Oranlarına İlişkin Basın Duyurusu (2026-01)">x</a>
<a href="/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Duyurular/Basin/2026/DUY2026-40"
   title="Kredi Kartı İşlemlerinde Uygulanacak Azami Faiz Oranlarına İlişkin Basın Duyurusu (2026-40)">x</a>
<a href="/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Duyurular/Basin/2017/DUY2017-36"
   title="Faiz Oranlarına İlişkin Basın Duyurusu - 14/09/2017, (2017-36)">x</a>
"""


def test_parse_liste_keeps_only_ppk_html_pages_sorted():
    liste = ppk_fetch.parse_liste(LISTE_HTML)
    assert [k["sayi"] for k in liste] == ["2017-36", "2026-01", "2026-53"]
    # PDF linki değil HTML sayfası alındı; kredi kartı duyurusu PPK kararı değil.
    assert liste[2]["url"].endswith("/Basin/2026/DUY2026-53")
    assert all(".pdf" not in k["url"] for k in liste)
    assert liste[2]["url"].startswith("https://www.tcmb.gov.tr/")


# --- ppk_fetch: karar sayfası -------------------------------------------------------

KARAR_HTML = """
<nav><p>Menü metni</p></nav>
<div class="tcmb-content type-prg">
  <p>Sayı: 2026-53</p>
  <p style="text-align: right;">10 Aralık 2026</p>
  <h2>Faiz Oranlarına İlişkin Basın Duyurusu</h2>
  <p>Kurul, politika   faizini <strong>yüzde 36</strong>’da sabit tutmuştur.</p>
  <p>   </p>
  <ul><li>a) Gecelik faiz oranları.</li></ul>
</div>
<footer><p>TCMB © 2026</p></footer>
"""


def test_parse_karar_extracts_date_and_body_only():
    karar = ppk_fetch.parse_karar(KARAR_HTML)
    assert karar["tarih"] == "2026-12-10"
    assert karar["paragraflar"] == [
        "Kurul, politika faizini yüzde 36’da sabit tutmuştur.",
        "a) Gecelik faiz oranları.",
    ]  # Sayı satırı, tarih, boş paragraf, menü ve alt bilgi yok


def test_parse_karar_without_body_fails_loudly():
    with pytest.raises(ValueError, match="tcmb-content"):
        ppk_fetch.parse_karar("<html><p>başka bir sayfa</p></html>")


def test_parse_karar_without_date_fails_loudly():
    with pytest.raises(ValueError, match="tarih"):
        ppk_fetch.parse_karar('<div class="tcmb-content"><p>Metin</p></div>')


@pytest.mark.parametrize(
    "metin, beklenen",
    [
        ("10 Aralık 2026", date(2026, 12, 10)),
        ("1 Şubat 2018", date(2018, 2, 1)),
        ("24 OCAK 2017", date(2017, 1, 24)),
        ("Sayı: 2026-53", None),
        ("10 Brumaire 2026", None),
    ],
)
def test_parse_tr_tarih(metin, beklenen):
    assert ppk_fetch.parse_tr_tarih(metin) == beklenen


def test_run_ppk_fetch_skips_already_downloaded(tmp_path, monkeypatch):
    dosya = tmp_path / "ppk.jsonl"
    dosya.write_text(json.dumps({"sayi": "2026-01"}) + "\n", encoding="utf-8")
    istenen = []

    def fake_get(url, sleep):
        istenen.append(url)
        return LISTE_HTML if "/Basin/2026" == url[-11:] else KARAR_HTML

    monkeypatch.setattr(ppk_fetch, "_get", fake_get)
    eklenen = ppk_fetch.run_ppk_fetch([2026], path=dosya, sleep=lambda s: None)

    # Listede 3 karar var; 2026-01 zaten dosyada -> 2 yeni (2017-36 ve 2026-53).
    assert eklenen == 2
    assert not any(u.endswith("DUY2026-01") for u in istenen)
    satirlar = [json.loads(s) for s in dosya.read_text(encoding="utf-8").splitlines()]
    assert [s["sayi"] for s in satirlar] == ["2026-01", "2017-36", "2026-53"]
    assert satirlar[-1]["tarih"] == "2026-12-10"

    # İkinci çalıştırma hiçbir kararı yeniden indirmez.
    assert ppk_fetch.run_ppk_fetch([2026], path=dosya, sleep=lambda s: None) == 0


# --- rag: parçalama ---------------------------------------------------------------


def test_parcala_merges_short_paragraphs_up_to_target():
    assert parcala(["aaa", "bbb", "ccc"], hedef=7) == ["aaa\nbbb", "ccc"]


def test_parcala_never_splits_a_paragraph():
    uzun = "x" * 50
    parcalar = parcala(["kısa", uzun, "son"], hedef=20)
    assert parcalar == ["kısa", uzun, "son"]


def test_parcala_keeps_all_text_in_order():
    paragraflar = [f"paragraf {i} " * (i + 1) for i in range(12)]
    parcalar = parcala(paragraflar, hedef=60)
    assert "\n".join(parcalar).split("\n") == paragraflar


def test_parcala_first_paragraph_longer_than_target_makes_no_empty_chunk():
    assert parcala(["x" * 50, "y"], hedef=20) == ["x" * 50, "y"]


def test_parcala_empty():
    assert parcala([]) == []


def test_baglam_basligi_is_turkish_date():
    assert baglam_basligi("2020-03-17") == "TCMB Para Politikası Kurulu faiz kararı, 17 Mart 2020."


# --- ppk_index: satırlar ------------------------------------------------------------


def test_satirlari_hazirla_embeds_with_context_but_stores_plain_text():
    goren = []

    def sahte_vektor(metinler):
        goren.extend(metinler)
        return [[float(i)] * 3 for i in range(len(metinler))]

    kararlar = [{"sayi": "2020-15", "tarih": "2020-03-17", "paragraflar": ["Bir.", "İki."]}]
    satirlar = satirlari_hazirla(kararlar, vektorlestir=sahte_vektor)

    assert satirlar == [("2020-15", 0, "Bir.\nİki.", [0.0, 0.0, 0.0])]
    # Vektöre çevrilen metinde tarih başlığı var, saklanan metinde yok.
    assert goren == ["TCMB Para Politikası Kurulu faiz kararı, 17 Mart 2020.\nBir.\nİki."]


# --- ara: sorgu sözleşmesi ---------------------------------------------------------


class _Kolon:
    def __init__(self, name):
        self.name = name


class FakeCursor:
    def __init__(self, kolonlar, satirlar):
        self.description = [_Kolon(k) for k in kolonlar]
        self._satirlar = satirlar

    def fetchall(self):
        return self._satirlar


class FakeConn:
    def __init__(self, kolonlar, satirlar):
        self.cursor = FakeCursor(kolonlar, satirlar)
        self.calls = []

    def execute(self, sql, params):
        self.calls.append((sql, params))
        return self.cursor


@pytest.fixture
def sahte_model(monkeypatch):
    monkeypatch.setattr(ara_mod, "soru_vektoru", lambda soru: [0.5] * 384)
    monkeypatch.setattr(ara_mod, "register_vector", lambda conn: None)


def test_ara_passes_vector_and_k_and_returns_dicts(sahte_model):
    conn = FakeConn(
        ara_mod.BEKLENEN_KOLONLAR,
        [("2020-15", date(2020, 3, 17), "https://x", "Koronavirüs...", 0.868)],
    )
    sonuc = ara_mod.ara(conn, "pandemi", k=3)
    assert sonuc == [{
        "sayi": "2020-15", "tarih": date(2020, 3, 17), "url": "https://x",
        "metin": "Koronavirüs...", "benzerlik": 0.868,
    }]
    _, params = conn.calls[0]
    assert params == {"soru_vektoru": [0.5] * 384, "k": 3}


def test_ara_rejects_wrong_columns(sahte_model):
    conn = FakeConn(["sayi", "tarih", "metin", "url"], [])
    with pytest.raises(ValueError, match="benzerlik"):
        ara_mod.ara(conn, "pandemi")


def test_arama_sql_uses_parameters_not_literals():
    """Kullanıcının yazdığı sorgu: parametreleri kullanmalı, sıralama ve limit olmalı."""
    sql = arama_sql()
    govde = "\n".join(s for s in sql.splitlines() if not s.strip().startswith("--")).lower()
    assert "%(soru_vektoru)s" in govde
    assert "%(k)s" in govde
    assert "<=>" in govde
    assert "order by" in govde and "limit" in govde
