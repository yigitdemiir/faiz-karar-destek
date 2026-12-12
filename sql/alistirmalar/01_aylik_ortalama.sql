-- ALIŞTIRMA 1: Aylık ortalama
--
-- Görev:
--   2026 yılında 3 aya kadar vadeli TL mevduat faizinin (seri kodu: 'TP.TRY.MT02')
--   HER AY için ortalamasını bul.
--
-- İstenen sütunlar:
--   ay             -> ayın ilk günü (ör. 2026-01-01)
--   ortalama_faiz  -> o ayki haftalık değerlerin ortalaması, 2 haneye yuvarlanmış
--   hafta_sayisi   -> o ayda kaç haftalık değer var
--
-- Sıralama: aya göre, eskiden yeniye.
--
-- Doğru sonucun ilk 2 ve son satırı (12 satır olmalı):
--       ay     | ortalama_faiz | hafta_sayisi
--   2026-01-01 |         45.51 |            5
--   2026-02-01 |         44.66 |            4
--   ...
--   2026-12-01 |         43.73 |            1
--
-- Tablo: observations (seri_kodu TEXT, tarih DATE, deger NUMERIC)
--
-- Kullanacağın yapılar: SELECT, WHERE, GROUP BY, ORDER BY, avg(), count(), round()
-- Takılırsan sohbette "ipucu" yaz.
--
-- Sorgunu bu satırın altına yaz:

Select
  date_trunc('month',o.tarih) as ay,
  round(avg(deger),2) as ortalama_faiz,
  count(*) as hafta_sayisi
  from observations as o
where o.tarih >= '2026-01-01' and o.seri_kodu = 'TP.TRY.MT02'
group by ay
order by ay ASC;