"""Faiz Karar Destek paneli (Streamlit).

Çalıştırma (önce API açık olmalı):
    .venv/bin/uvicorn src.api:app --reload
    .venv/bin/streamlit run panel/app.py

Panel veritabanına bağlanmaz; her veriyi API'den alır (panel/api_client.py).
"""

from __future__ import annotations

from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

import api_client  # Streamlit, betiğin klasörünü (panel/) yola ekler.
from api_client import APIHatasi

# Renkler: kategorik palet slot 1 (mavi) ve 2 (turuncu); işaret için mavi/kırmızı.
# Turuncunun beyaz zemindeki kontrastı düşük (2.9:1); bu yüzden her grafikte
# lejant var ve altında tablo görünümü sunuluyor.
MAVI, TURUNCU, KIRMIZI = "#257de0", "#f47230", "#ec4647"
MEVDUAT = "1 yıllık mevduat faizi"
ENFLASYON = "Yıllık enflasyon (TÜFE)"

st.set_page_config(page_title="Faiz Karar Destek", page_icon="📈", layout="wide")


# --- Veri (API'den, 10 dakika önbellekli) ---------------------------------------
# Önbellek: aynı veri her etkileşimde yeniden istenmesin. Veri günde bir değişiyor.


@st.cache_data(ttl=600)
def veri_seriler() -> pd.DataFrame:
    return api_client.seriler()


@st.cache_data(ttl=600)
def veri_gozlemler(kod: str, baslangic: str | None = None, bitis: str | None = None) -> pd.DataFrame:
    return api_client.gozlemler(kod, baslangic, bitis)


@st.cache_data(ttl=600)
def veri_reel_faiz() -> pd.DataFrame:
    return api_client.reel_faiz_gecmis()


def son_iki(df: pd.DataFrame, kolon: str) -> tuple[float, float | None]:
    """Son değer ve bir öncekine göre fark (yüzde puan)."""
    son = float(df[kolon].iloc[-1])
    fark = son - float(df[kolon].iloc[-2]) if len(df) >= 2 else None
    return son, fark


def tarih_tr(t) -> str:
    return pd.Timestamp(t).strftime("%d.%m.%Y")


AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
         "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def ay_tr(t) -> str:
    t = pd.Timestamp(t)
    return f"{AYLAR[t.month - 1]} {t.year}"


# --- Sayfa ------------------------------------------------------------------------

st.title("Faiz Karar Destek Paneli")
st.caption(
    "Kaynak: TCMB EVDS. Eğitim amaçlı kişisel bir projedir; yatırım tavsiyesi değildir."
)

try:
    seriler = veri_seriler()
    reel = veri_reel_faiz()
    ay_basi = (date.today() - timedelta(days=60)).isoformat()
    mevduat_son = veri_gozlemler("TP.TRY.MT04", ay_basi)
    fonlama_son = veri_gozlemler("TP.APIFON4", ay_basi)
except APIHatasi as exc:
    st.error(str(exc))
    st.stop()

if reel.empty or mevduat_son.empty or fonlama_son.empty:
    st.warning("API boş veri döndürdü. Veri hattını çalıştır: .venv/bin/python -m src.pipeline")
    st.stop()

# 1) Özet kutuları ----------------------------------------------------------------
k1, k2, k3, k4 = st.columns(4)

deger, fark = son_iki(mevduat_son, "deger")
k1.metric(
    "1 yıllık mevduat faizi",
    f"%{deger:.2f}",
    f"{fark:+.2f} puan" if fark is not None else None,
    delta_color="off",
    help=f"Haftalık, son veri {tarih_tr(mevduat_son['tarih'].iloc[-1])}. Önceki haftaya göre fark.",
)

deger, fark = son_iki(fonlama_son, "deger")
k2.metric(
    "TCMB fonlama maliyeti",
    f"%{deger:.2f}",
    f"{fark:+.2f} puan" if fark is not None else None,
    delta_color="off",
    help=f"İş günü, son veri {tarih_tr(fonlama_son['tarih'].iloc[-1])}. Önceki iş gününe göre fark.",
)

son_ay = ay_tr(reel["ay"].iloc[-1])
deger, fark = son_iki(reel, "yillik_enflasyon")
k3.metric(
    f"Yıllık enflasyon ({son_ay})",
    f"%{deger:.2f}",
    f"{fark:+.2f} puan",
    delta_color="inverse",  # enflasyonun düşmesi iyi: düşüş yeşil
    help="TÜFE'nin 12 ay önceki değere göre değişimi. Önceki aya göre fark.",
)

deger, fark = son_iki(reel, "reel_faiz")
k4.metric(
    f"Reel faiz ({son_ay})",
    f"%{deger:.2f}",
    f"{fark:+.2f} puan",
    delta_color="off",
    help="Fisher: ((1 + faiz) / (1 + enflasyon) − 1). Faiz: o ayın 1 yıllık mevduat ortalaması.",
)

st.divider()

# 2) Faiz ve enflasyon --------------------------------------------------------------
st.subheader("Mevduat faizi ve enflasyon")
st.caption(
    "Faiz enflasyonun üstündeyse mevduat sahibi alım gücü kazanır (reel faiz pozitif), "
    "altındaysa kaybeder. Aylık, %."
)

uzun = reel.melt(
    id_vars="ay",
    value_vars=["mevduat_faizi", "yillik_enflasyon"],
    var_name="seri",
    value_name="yuzde",
)
uzun["seri"] = uzun["seri"].map({"mevduat_faizi": MEVDUAT, "yillik_enflasyon": ENFLASYON})

renk = alt.Color(
    "seri:N",
    scale=alt.Scale(domain=[MEVDUAT, ENFLASYON], range=[MAVI, TURUNCU]),
    legend=alt.Legend(title=None, orient="top"),
)
# Fare ile en yakın ayı seç: dikey çizgi + iki değerli ipucu.
yakin = alt.selection_point(nearest=True, on="pointerover", fields=["ay"], empty=False)
taban = alt.Chart(uzun).encode(
    x=alt.X("ay:T", title=None, axis=alt.Axis(format="%Y", grid=False, tickCount="year")),
)
cizgiler = taban.mark_line(strokeWidth=2).encode(
    y=alt.Y("yuzde:Q", title="%"),
    color=renk,
)
genis = reel.assign(
    ay_etiket=reel["ay"].map(ay_tr),
)
dikey = (
    alt.Chart(genis)
    .mark_rule(color="gray", opacity=0.6)
    .encode(
        x="ay:T",
        opacity=alt.condition(yakin, alt.value(0.6), alt.value(0)),
        tooltip=[
            alt.Tooltip("ay_etiket:N", title="Ay"),
            alt.Tooltip("mevduat_faizi:Q", title=MEVDUAT, format=".2f"),
            alt.Tooltip("yillik_enflasyon:Q", title=ENFLASYON, format=".2f"),
            alt.Tooltip("reel_faiz:Q", title="Reel faiz", format=".2f"),
        ],
    )
    .add_params(yakin)
)
noktalar = cizgiler.mark_point(filled=True, size=64).encode(
    opacity=alt.condition(yakin, alt.value(1), alt.value(0)),
).transform_filter(yakin)

st.altair_chart((cizgiler + dikey + noktalar).properties(height=340), width="stretch")

# 3) Reel faiz ----------------------------------------------------------------------
st.subheader("Reel faiz")
st.caption("Mavi: pozitif (faiz enflasyonu yeniyor). Kırmızı: negatif. Aylık, %.")

reel_cizim = reel.assign(
    isaret=reel["reel_faiz"].map(lambda v: "Pozitif" if v >= 0 else "Negatif"),
    ay_etiket=reel["ay"].map(ay_tr),
)
cubuklar = (
    alt.Chart(reel_cizim)
    .mark_bar(cornerRadiusEnd=2)
    .encode(
        x=alt.X("ay:T", title=None, axis=alt.Axis(format="%Y", grid=False, tickCount="year")),
        y=alt.Y("reel_faiz:Q", title="%"),
        color=alt.Color(
            "isaret:N",
            scale=alt.Scale(domain=["Pozitif", "Negatif"], range=[MAVI, KIRMIZI]),
            legend=alt.Legend(title=None, orient="top"),
        ),
        tooltip=[
            alt.Tooltip("ay_etiket:N", title="Ay"),
            alt.Tooltip("reel_faiz:Q", title="Reel faiz", format=".2f"),
        ],
    )
)
sifir = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="gray").encode(y="y:Q")
st.altair_chart((cubuklar + sifir).properties(height=260), width="stretch")

with st.expander("Tablo görünümü (aylık)"):
    st.dataframe(
        reel.sort_values("ay", ascending=False).assign(ay=lambda d: d["ay"].map(ay_tr)),
        column_config={
            "ay": "Ay",
            "mevduat_faizi": st.column_config.NumberColumn(MEVDUAT, format="%.2f"),
            "yillik_enflasyon": st.column_config.NumberColumn(ENFLASYON, format="%.2f"),
            "reel_faiz": st.column_config.NumberColumn("Reel faiz", format="%.2f"),
        },
        hide_index=True,
        width="stretch",
    )

st.divider()

# 4) PPK kararlarında arama ---------------------------------------------------------
st.subheader("TCMB kararlarında ara")
st.caption(
    "2017'den bu yana Para Politikası Kurulu faiz kararı metinlerinde anlamsal arama: "
    "kelimeye değil anlama bakar. Her sonuç TCMB'deki orijinal duyuruya bağlanır."
)


@st.cache_data(ttl=600, show_spinner=False)  # kendi "Aranıyor..." yazımız var
def veri_ara(soru: str, k: int) -> list[dict]:
    return api_client.ara(soru, k)


soru = st.text_input(
    "Soru",
    placeholder="Ör. Pandemi döneminde Merkez Bankası ne yaptı?",
    max_chars=300,
)
if soru.strip():
    if len(soru.strip()) < 3:
        st.info("Biraz daha uzun bir soru yaz.")
    else:
        try:
            with st.spinner("Aranıyor..."):
                sonuclar = veri_ara(soru.strip(), 5)
        except APIHatasi as exc:
            st.error(str(exc))
            sonuclar = None  # hata: "sonuç yok" mesajı da gösterilmesin
        if sonuclar == []:
            st.info("Sonuç bulunamadı.")

        # RAG cevabı: yalnızca düğmeye basınca (her istek ücretsiz kotadan yer). Cevap soruyla
        # birlikte saklanır; sayfa başka bir sebeple yenilenince kaybolmaz.
        if sonuclar:
            if st.button("Yapay zekâ ile cevapla", help="Aşağıdaki parçaları bir dil modeline (Gemini) okutup kaynaklı bir cevap yazdırır."):
                try:
                    with st.spinner("Cevap yazılıyor..."):
                        st.session_state["rag_cevap"] = (soru.strip(), api_client.cevap(soru.strip(), 5))
                except APIHatasi as exc:
                    st.session_state.pop("rag_cevap", None)
                    st.error(str(exc))
            kayitli = st.session_state.get("rag_cevap")
            if kayitli and kayitli[0] == soru.strip():
                c = kayitli[1]
                with st.container(border=True):
                    st.markdown(c["cevap"])
                    st.caption(
                        f"{c['model']} yazdı, yalnızca aşağıdaki numaralı parçalara dayanarak. "
                        "Yapay zekâ hata yapabilir; önemli bilgiyi kaynaktan doğrula."
                    )

        for i, s in enumerate(sonuclar or [], start=1):
            with st.container(border=True):
                st.markdown(
                    f"**[{i}] {tarih_tr(s['tarih'])}** · [{s['sayi']} sayılı duyuru]({s['url']}) · "
                    f"benzerlik {s['benzerlik']:.3f}"
                )
                st.write(s["metin"])
        if sonuclar:
            st.caption(
                "Arama anlamca en yakın paragrafları getirir; tarihe bakmaz. "
                "\"En son\" gibi zaman soruları için sonuçların tarihine dikkat et."
            )

st.divider()

# 5) Seri gezgini -------------------------------------------------------------------
st.subheader("Seri gezgini")

etiketler = dict(zip(seriler["kod"], seriler["ad"] + " (" + seriler["kod"] + ")"))
f1, f2 = st.columns([2, 2])
kod = f1.selectbox(
    "Seri",
    options=list(etiketler),
    index=list(etiketler).index("TP.TRY.MT04") if "TP.TRY.MT04" in etiketler else 0,
    format_func=etiketler.get,
)
bugun = date.today()
aralik = f2.date_input(
    "Tarih aralığı",
    value=(bugun.replace(year=bugun.year - 3), bugun),
    min_value=date(2015, 1, 1),
    max_value=bugun,
    format="DD.MM.YYYY",
)

# Kullanıcı aralığın sadece ilk ucunu seçmişken tek tarih gelir: o an bekle.
if not isinstance(aralik, tuple) or len(aralik) != 2:
    st.info("Bitiş tarihini de seç.")
    st.stop()

try:
    df = veri_gozlemler(kod, aralik[0].isoformat(), aralik[1].isoformat())
except APIHatasi as exc:
    st.error(str(exc))
    st.stop()

if df.empty:
    st.info("Bu aralıkta veri yok.")
else:
    siklik = seriler.set_index("kod").loc[kod, "siklik"]
    birim = "endeks (2025=100)" if siklik == "aylik" else "%"
    tek = (
        alt.Chart(df.assign(tarih_etiket=df["tarih"].map(tarih_tr)))
        .mark_line(strokeWidth=2, color=MAVI)
        .encode(
            # Ay adları Vega'da İngilizce çıkıyor; sayısal biçim dil sorununu ortadan kaldırır.
            x=alt.X("tarih:T", title=None, axis=alt.Axis(grid=False, format="%m.%Y")),
            y=alt.Y("deger:Q", title=birim, scale=alt.Scale(zero=False)),
            tooltip=[
                alt.Tooltip("tarih_etiket:N", title="Tarih"),
                alt.Tooltip("deger:Q", title="Değer", format=".2f"),
            ],
        )
        .properties(height=300)
    )
    st.altair_chart(tek, width="stretch")
    st.caption(f"{len(df)} gözlem, {tarih_tr(df['tarih'].iloc[0])} – {tarih_tr(df['tarih'].iloc[-1])}.")
