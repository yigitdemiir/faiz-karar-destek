-- ALIŞTIRMA 5: 3 aylık hareketli ortalama (pencere fonksiyonu: AVG ... OVER)
--
-- Soru: 3 aylık mevduat faizinin (seri kodu: 'TP.TRY.MT02') aylık ortalaması
--       bir aydan diğerine zıplayabiliyor. Gidişatı daha net görmek için her ay,
--       O AY + ÖNCEKİ 2 AY'ın ortalamasını al (3 aylık hareketli ortalama).
--       2026'yı göster.
--
--   Örnek: Mart 2026'nın hareketli ortalaması = (Ocak + Şubat + Mart) / 3
--                                             = (45.51 + 44.66 + 45.58) / 3 ≈ 45.25
--
-- İstenen sütunlar (2 haneye yuvarlanmış):
--   ay                 -> ayın ilk günü, saatsiz
--   ortalama_faiz      -> o ayın ortalaması
--   hareketli_ort_3ay  -> o ay ve önceki 2 ayın ortalamalarının ortalaması
--
-- Sıralama: aya göre, eskiden yeniye.
--
-- Doğru sonuç (12 satır):
--       ay     | ortalama_faiz | hareketli_ort_3ay
--   2026-01-01 |         45.51 |             46.67
--   2026-02-01 |         44.66 |             45.60
--   2026-03-01 |         45.58 |             45.25
--   2026-04-01 |         48.89 |             46.38
--   ...
--   2026-12-01 |         43.73 |             43.05
--
-- Yeni yapı: pencereye SINIR koymak
--   AVG(sütun) OVER (ORDER BY ay ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
--     ROWS BETWEEN ... AND ...  -> pencere hangi satırlardan oluşsun
--     2 PRECEDING               -> 2 satır öncesinden başla
--     CURRENT ROW               -> bu satırda bitir
--
-- İKİ TUZAK:
--   1) Ocak'ın hareketli ortalaması Kasım 2025 + Aralık 2025 + Ocak 2026'dan oluşmalı (46.67).
--      45.51 çıkıyorsa: Alıştırma 4'teki filtre sırası dersine bak.
--   2) "ROWS BETWEEN ..." kısmını yazmazsan sorgu HATA VERMEZ ama yanlış sonuç verir.
--      Önce bilerek o kısmı silip çalıştır: Şubat için ne çıkıyor? O sayı neyin ortalaması?
--
-- Takılırsan sohbette "ipucu" yaz.
--
-- Sorgunu bu satırın altına yaz:



with my_cte as (
  select 
    date_trunc('month',tarih)::date as ay,
    avg(deger) as ortalama_faiz
  from observations
  where seri_kodu = 'TP.TRY.MT02'
  group by ay
),
my_cte2 as (
  select 
    ay,
    ortalama_faiz,
    AVG(ortalama_faiz) OVER (ORDER BY ay ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) as hareketli_ort_3ay
  from my_cte
)
select ay,round(ortalama_faiz,2) as ortalama_faiz,round(hareketli_ort_3ay,2) as hareketli_ort_3ay from my_cte2
where ay >= '2026-01-01'
order by ay;


















