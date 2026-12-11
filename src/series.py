"""Projede kullanılan EVDS serileri.

Seçimler (11.12.2026):
- TL mevduat faizleri: tüm vadeler + toplam (haftalık, akım)
- Politika faizi yerine: TCMB Ağırlıklı Ortalama Fonlama Maliyeti (iş günü)
- Kredi faizleri: tüketici + ticari (haftalık, akım)
- Enflasyon: TÜFE genel endeksi, 2025=100 (aylık). Reel faiz için zorunlu.
- Başlangıç: 01-01-2015

Not: EVDS'de farklı sıklıktaki seriler tek istekte çekilirse servis hepsini
en düşük sıklığa (ör. aylığa) indirir. Bu yüzden seriler sıklığa göre
gruplanır ve her grup ayrı istekle çekilir.
"""

START_DATE = "01-01-2015"  # EVDS biçimi: GG-AA-YYYY

# Sıklık -> {EVDS seri kodu: kısa ad}
SERIES = {
    "haftalik": {
        "TP.TRY.MT01": "mevduat_1ay",
        "TP.TRY.MT02": "mevduat_3ay",
        "TP.TRY.MT03": "mevduat_6ay",
        "TP.TRY.MT04": "mevduat_1yil",
        "TP.TRY.MT05": "mevduat_1yil_ustu",
        "TP.TRY.MT06": "mevduat_toplam",
        "TP.KTFTUK": "kredi_tuketici",
        "TP.KTF17": "kredi_ticari",
    },
    "is_gunu": {
        "TP.APIFON4": "tcmb_fonlama_maliyeti",
    },
    "aylik": {
        "TP.TUKFIY2025.GENEL": "tufe_endeks",
    },
}

# Seri açıklamaları (EVDS'deki resmî adlar)
DESCRIPTIONS = {
    "TP.TRY.MT01": "1 Aya Kadar Vadeli (TL Mevduat, Akım, %)",
    "TP.TRY.MT02": "3 Aya Kadar Vadeli (TL Mevduat, Akım, %)",
    "TP.TRY.MT03": "6 Aya Kadar Vadeli (TL Mevduat, Akım, %)",
    "TP.TRY.MT04": "1 Yıla Kadar Vadeli (TL Mevduat, Akım, %)",
    "TP.TRY.MT05": "1 Yıl ve Daha Uzun Vadeli (TL Mevduat, Akım, %)",
    "TP.TRY.MT06": "Toplam (TL Mevduat, Akım, %)",
    "TP.KTFTUK": "Tüketici Kredisi (İhtiyaç+Taşıt+Konut) (TL, Akım, %)",
    "TP.KTF17": "Ticari Krediler (TL, Akım, %)",
    "TP.APIFON4": "TCMB Ağırlıklı Ortalama Fonlama Maliyeti (%)",
    "TP.TUKFIY2025.GENEL": "Tüketici Fiyat Endeksi, Genel (2025=100)",
}
