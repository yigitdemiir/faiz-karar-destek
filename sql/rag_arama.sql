-- PPK metinlerinde anlamsal arama: soruya anlamca en yakın k parça.
-- Görev ve beklenen sonuç: docs/hafta6_arama_gorevi.md
-- Parametreler: %(soru_vektoru)s  (sorunun vektörü), %(k)s  (kaç sonuç)
-- Dönecek kolonlar: sayi, tarih, url, metin, benzerlik
-- Deneme: .venv/bin/python -m src.ara "Pandemi döneminde Merkez Bankası ne yaptı?" --k 3

select 
  k.sayi,
  k.tarih,
  k.url,
  p.metin,
  round((1 - (p.embedding <=> %(soru_vektoru)s::vector))::numeric, 3) as benzerlik
from ppk_kararlar k
join ppk_parcalar p on k.sayi = p.sayi
order by p.embedding <=> %(soru_vektoru)s::vector asc
limit %(k)s