-- ALIŞTIRMA 2: En yüksek faizli aylar
--
-- Görev:
--   2015'ten bugüne, 3 aya kadar vadeli TL mevduat faizinin (seri kodu: 'TP.TRY.MT02')
--   aylık ortalamasının EN YÜKSEK olduğu 5 ayı bul.
--
-- İstenen sütunlar:
--   ay             -> ayın ilk günü, SAATSİZ (ör. 2024-04-01)
--   ortalama_faiz  -> o ayın ortalaması, 2 haneye yuvarlanmış
--
-- Sıralama: en yüksekten en düşüğe. Sadece ilk 5 satır.
--
-- Doğru sonuç (5 satır):
--       ay     | ortalama_faiz
--   2024-04-01 |         67.57
--   2024-05-01 |         64.54
--   2024-09-01 |         59.70
--   2024-06-01 |         59.70
--   2024-10-01 |         59.52
--
-- DİKKAT: 3. ve 4. satırlar yuvarlanınca aynı görünüyor (59.70).
--   Eylül'ün Haziran'dan önce gelmesi gerekiyor. Neden? Sorgun bu sırayı
--   HER ÇALIŞTIRMADA garanti ediyor mu? (İpucu: neye göre sıraladığına bak.)
--
-- Alıştırma 1'den farklı olarak yeni öğreneceğin şeyler:
--   - Saati atmak:   date_trunc(...)::date   (:: bir türü başka bir türe çevirir)
--   - Büyükten küçüğe sıralama:   ORDER BY ... DESC
--   - İlk N satırı almak:   LIMIT
--
-- Takılırsan sohbette "ipucu" yaz.
--
-- Sorgunu bu satırın altına yaz:

with obsrv_temp as (
  select date_trunc('month',tarih)::date as ay, deger from observations
  where observations.seri_kodu = 'TP.TRY.MT02'
)

select ay,round(avg(deger),2) as ortalama_faiz from obsrv_temp o
group by o.ay
order by avg(deger) desc
limit 5
