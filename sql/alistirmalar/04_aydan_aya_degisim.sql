-- ALIŞTIRMA 4: Aydan aya değişim (pencere fonksiyonu: LAG)
--
-- Soru: 3 aylık mevduat faizi (seri kodu: 'TP.TRY.MT02') 2026'da her ay,
--       BİR ÖNCEKİ aya göre ne kadar arttı ya da azaldı?
--
-- İstenen sütunlar (hepsi 2 haneye yuvarlanmış):
--   ay             -> ayın ilk günü, saatsiz
--   ortalama_faiz  -> o ayın ortalaması (Alıştırma 1'deki gibi)
--   onceki_ay      -> bir önceki ayın ortalaması
--   degisim        -> ortalama_faiz - onceki_ay
--
-- Sıralama: aya göre, eskiden yeniye.
--
-- Doğru sonuç (12 satır):
--       ay     | ortalama_faiz | onceki_ay | degisim
--   2026-01-01 |         45.51 |     46.64 |   -1.12
--   2026-02-01 |         44.66 |     45.51 |   -0.85
--   2026-03-01 |         45.58 |     44.66 |    0.93
--   2026-04-01 |         48.89 |     45.58 |    3.31
--   ...
--   2026-12-01 |         43.73 |     42.27 |    1.46
--
-- İKİ TUZAK:
--   1) Ocak 2026'nın onceki_ay değeri BOŞ olmamalı: Aralık 2025'in ortalaması (46.64) gelmeli.
--      Sorgun Ocak'ta boş veriyorsa, 2026 filtresini nerede uyguladığına bak.
--   2) Ocak'ta 45.51 - 46.64 = -1.13 gibi görünüyor ama doğru cevap -1.12.
--      Neden? (İpucu: Alıştırma 2'deki yuvarlama dersi.)
--
-- Yeni yapı: LAG(sütun) OVER (ORDER BY sıralama_sütunu)
--   "Sıralamaya göre bir önceki satırdaki değeri getir" demek.
--   GROUP BY'dan farklı olarak satırları SIKIŞTIRMAZ: her satır yerinde kalır,
--   sadece yanına bir önceki satırın değeri eklenir.
--
-- Önerilen yol:
--   Adım 1: Alıştırma 1'deki aylık ortalamayı bir CTE'ye koy (bu sefer 2026 filtresi OLMADAN).
--   Adım 2: O CTE'den okuyup LAG ile bir önceki ayın değerini yanına ekle.
--   Adım 3: Farkı hesapla, sonra 2026'ya filtrele.
--
-- Takılırsan sohbette "ipucu" yaz.
--
-- Sorgunu bu satırın altına yaz:

with my_cte as (
  Select
  date_trunc('month',o.tarih)::date as ay,
  avg(deger) as ortalama_faiz
  from observations as o
where o.seri_kodu = 'TP.TRY.MT02'
group by ay
),
 my_cte2 as (
  select ay,o.ortalama_faiz,lag(ortalama_faiz)over (order by ay asc) as onceki_ay,o.ortalama_faiz - lag(ortalama_faiz) over (order by ay asc) as degisim from my_cte o
)

select ay,round(o.ortalama_faiz,2) as ortalama_faiz,round(onceki_ay,2)as onceki_ay,round(degisim,2)as degisim from my_cte2 as o
where ay >= '2026-01-01'
order by ay;











