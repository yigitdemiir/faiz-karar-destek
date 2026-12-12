-- ALIŞTIRMA 6: Reel faiz (son alıştırma: GROUP BY + LAG + JOIN + CTE bir arada)
--
-- Soru: 2026'da parayı 1 yıllık mevduata yatıran biri, enflasyona göre GERÇEKTEN kazandı mı?
--
-- Seriler:
--   'TP.TRY.MT04'          -> 1 yıla kadar vadeli TL mevduat faizi (HAFTALIK, yüzde)
--   'TP.TUKFIY2025.GENEL'  -> Tüketici fiyat endeksi, TÜFE (AYLIK, endeks; yüzde DEĞİL)
--
-- Üç adım:
--   1) Mevduat faizinin aylık ortalaması (Alıştırma 1'deki gibi, 2026 filtresi OLMADAN).
--
--   2) Yıllık enflasyon. TÜFE bir endeks: tek başına yüzde değil.
--      Yıllık enflasyon = (bu ayın TÜFE'si / 12 ay önceki TÜFE - 1) * 100
--      Örnek: Kasım 2026 TÜFE'si / Kasım 2025 TÜFE'si = 1.3008  ->  %30.08
--      12 ay önceki değer için: LAG(sütun, 12) OVER (ORDER BY ...)
--      (LAG'in ikinci parametresi: kaç satır geriye bakılacağı. Yazmazsan 1.)
--      TÜFE zaten aylık ve tarihi ayın ilk günü; GROUP BY'a gerek yok.
--
--   3) İkisini ay üzerinden JOIN et ve reel faizi hesapla:
--      reel_faiz = ((1 + faiz/100) / (1 + enflasyon/100) - 1) * 100
--      (Neden "faiz - enflasyon" değil? Bölüm sonundaki nota bak.)
--
-- İstenen sütunlar (hepsi 2 haneye yuvarlanmış):
--   ay, mevduat_faizi, yillik_enflasyon, reel_faiz
--
-- Sıralama: aya göre, eskiden yeniye. Sadece 2026.
--
-- Doğru sonuç (11 satır):
--       ay     | mevduat_faizi | yillik_enflasyon | reel_faiz
--   2026-01-01 |         41.09 |            30.65 |      7.99
--   2026-02-01 |         40.91 |            31.53 |      7.13
--   2026-03-01 |         42.55 |            30.87 |      8.92
--   ...
--   2026-11-01 |         39.76 |            30.08 |      7.44
--
-- SORULAR (cevaplarını sohbete yaz):
--   a) Neden 12 değil 11 satır? Aralık 2026'ya ne oldu?
--   b) TÜFE'yi 2026'ya, LAG'den ÖNCE filtrelersen yillik_enflasyon sütununda ne görürsün? Neden?
--
-- NOT (neden basit çıkarma değil):
--   %40 faiz, %30 enflasyon. 100 TL bir yılda 140 TL olur, ama fiyatlar da %30 arttığı için
--   140 TL'nin alım gücü 140 / 1.30 = 107.69 TL. Gerçek kazanç %7.69, %10 değil.
--   Enflasyon yüksekken basit çıkarma kazancı olduğundan büyük gösterir.
--
-- Takılırsan sohbette "ipucu" yaz.
--
-- Sorgunu bu satırın altına yaz:

with faiz_tablosu as (
  select
    date_trunc('month',tarih)::date as ay,
    avg(deger) as faiz
  from observations o
  where seri_kodu = 'TP.TRY.MT04'
  group by ay
),
tufe_tablosu as (
  select
    (deger/lag(deger,12) over (order by tarih)-1) * 100 as yillik_enflasyon,
    date_trunc('month',tarih)::date as ay
  from observations
  where seri_kodu = 'TP.TUKFIY2025.GENEL'
)

select 
  f.ay,round(f.faiz,2) as mevduat_faizi,
  round(t.yillik_enflasyon,2) as yillik_enflasyon,
  round(((1+f.faiz/100) / (1+t.yillik_enflasyon/100)-1) * 100,2) as reel_faiz
  from faiz_tablosu f
join tufe_tablosu t on f.ay = t.ay 
where f.ay >= '2026-01-01'
order by ay;











