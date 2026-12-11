-- Faiz Karar Destek: veritabanı şeması
-- Uygulama:  psql -d faiz_karar_destek -f sql/schema.sql
-- Tekrar çalıştırılabilir: tablolar zaten varsa dokunmaz.

-- Her seri için tek satır: kimlik bilgileri.
-- Neden ayrı tablo: seri adı ve sıklığı her gözlemde tekrar yazılmasın (normalizasyon).
CREATE TABLE IF NOT EXISTS series (
    kod       TEXT PRIMARY KEY,                    -- EVDS kodu, ör. TP.TRY.MT02
    ad        TEXT NOT NULL UNIQUE,                -- kısa ad, ör. mevduat_3ay
    siklik    TEXT NOT NULL
              CHECK (siklik IN ('is_gunu', 'haftalik', 'aylik')),
    aciklama  TEXT NOT NULL                        -- EVDS'deki resmî ad
);

-- Her serinin her tarihteki tek değeri.
CREATE TABLE IF NOT EXISTS observations (
    seri_kodu  TEXT NOT NULL REFERENCES series (kod),
    tarih      DATE NOT NULL,
    -- NUMERIC: ondalıkları birebir saklar (43.73 tam 43.73 kalır).
    -- Ondalık hane sayısı EVDS'nin gönderdiğiyle aynı: 8 (ör. "8.52000000").
    -- DİKKAT: PostgreSQL fazla haneleri hata vermeden YUVARLAR. İlk sürümde 4 hane
    -- kullanılmıştı ve 2015 TÜFE değerleri (7.867797) sessizce 7.8678'e yuvarlanmıştı.
    deger      NUMERIC(18, 8) NOT NULL,
    -- Bir seri için aynı tarihte iki değer olamaz. Bu kural aynı zamanda
    -- "yeniden yüklemede güncelle" (ON CONFLICT) davranışının da dayanağı.
    PRIMARY KEY (seri_kodu, tarih)
);

-- "Şu tarih aralığındaki tüm seriler" sorguları için.
-- (seri_kodu, tarih) sorguları zaten birincil anahtarın indeksini kullanır.
CREATE INDEX IF NOT EXISTS observations_tarih_idx ON observations (tarih);
