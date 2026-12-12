-- ALIŞTIRMA 3: Vade farkı (JOIN)
--
-- Soru: Parayı bankaya 1 yıllığına yatırmak, 1 aylığına yatırmaktan daha mı çok kazandırıyor?
--
-- Seriler:
--   'TP.TRY.MT01' -> 1 aya kadar vadeli TL mevduat faizi
--   'TP.TRY.MT04' -> 1 yıla kadar vadeli TL mevduat faizi
--
-- Sorun: İki seri de AYNI tabloda, ama farklı SATIRLARDA duruyor:
--   seri_kodu   | tarih      | deger
--   TP.TRY.MT01 | 2026-12-04 | 43.16    <- 1 aylık
--   TP.TRY.MT04 | 2026-12-04 | 41.88    <- 1 yıllık
-- Farkı hesaplamak için bu iki satırı YAN YANA, tek satırda görmen lazım.
--
-- ------------------------------------------------------------------
-- BÖLÜM A
--   Her hafta için 1 aylık ve 1 yıllık faizi yan yana koy, farkını hesapla
--   (fark = 1 yıllık - 1 aylık). En yeni 5 haftayı göster.
--
--   İstenen sütunlar: tarih, faiz_1ay, faiz_1yil, fark (hepsi 2 haneye yuvarlanmış)
--
--   Doğru sonuç (5 satır):
--      tarih    | faiz_1ay | faiz_1yil | fark
--   2026-12-04 |    43.16 |     41.88 | -1.28
--   2026-11-27 |    42.28 |     38.70 | -3.58
--   2026-11-20 |    41.45 |     40.59 | -0.86
--   2026-11-13 |    41.59 |     39.51 | -2.08
--   2026-11-06 |    41.87 |     40.24 | -1.63
--
--   Yeni yapı: JOIN. Aynı tabloyu İKİ KEZ, iki farklı takma adla kullanacaksın
--   (ör. "observations AS kisa" ve "observations AS uzun"). Buna "self join" denir.
--   İki satırı neye göre eşleştireceğini düşün: hangi sütun ikisinde ortak olmalı?
--
-- ------------------------------------------------------------------
-- BÖLÜM B
--   2015'ten bugüne toplam kaç haftada 1 yıllık faiz 1 aylıktan DÜŞÜKTÜ (fark < 0)?
--   Kaç hafta karşılaştırılabildi?
--
--   Doğru sonuç:  negatif_hafta = 242, toplam_hafta = 623
--
-- ------------------------------------------------------------------
-- Takılırsan sohbette "ipucu" yaz.
-- İki bölümü de bu dosyaya yazabilirsin; her sorgunun sonuna ; koymayı unutma.
--
-- Sorgularını bu satırın altına yaz:

with obs_temp as (
  select *
  from observations
  where seri_kodu = 'TP.TRY.MT01' or seri_kodu = 'TP.TRY.MT04'
)

select o1.tarih,round(o1.deger,2) as faiz_1ay,round(o2.deger,2) as faiz_1yil,round(o2.deger-o1.deger,2) as fark from obs_temp o1
join obs_temp o2 on o1.tarih = o2.tarih
where o1.seri_kodu = 'TP.TRY.MT01' and o2.seri_kodu = 'TP.TRY.MT04'
order by o1.tarih desc
limit 5;

select count(*) as toplam_hafta,
  count(*) filter (where o2.deger<o1.deger) as negatif_hafta
from observations o1
join observations o2 on o1.tarih = o2.tarih
where o1.seri_kodu = 'TP.TRY.MT01' and o2.seri_kodu = 'TP.TRY.MT04'
 

