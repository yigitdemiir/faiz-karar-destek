# Hafta 6 — Görevin: anlamsal arama sorgusu

Her şey hazır, bir tek arama sorgusu eksik: **`sql/rag_arama.sql`** dosyasını sen yazacaksın.

## Elinde ne var?

```text
ppk_kararlar                       ppk_parcalar
------------                       ------------
sayi   (PK)  ◄──────────────────── sayi    (FK)
tarih                              sira
baslik                             metin
url                                embedding   vector(384)
```

- 101 PPK kararı (2017–2026), 426 parça.
- `embedding`: parçanın anlamını taşıyan 384 sayılık vektör. Anlamca yakın metinlerin vektörleri de birbirine yakın.
- Python tarafı soruyu da aynı modelle vektöre çevirip sorguna **`%(soru_vektoru)s`** parametresi olarak verecek. Kaç sonuç istendiği de **`%(k)s`** ile gelecek.

## pgvector'dan bilmen gereken tek şey

```sql
a <=> b      -- iki vektör arasındaki KOSİNÜS UZAKLIĞI
             -- 0 = aynı anlam, büyüdükçe anlam uzaklaşır (0 ile 2 arası)
```

Parametreyi kullanırken tipini belirt: `%(soru_vektoru)s::vector`

## Görev

Soruya anlamca **en yakın `k` parçayı** döndür. Kolonlar tam olarak bu sırada ve bu isimlerle olmalı:

| kolon | nereden |
|---|---|
| `sayi` | karar |
| `tarih` | karar |
| `url` | karar |
| `metin` | parça |
| `benzerlik` | 1 − uzaklık, 3 basamağa yuvarlanmış (1'e yakın = çok benzer) |

En benzer olan en üstte olsun.

## Denemek

```bash
.venv/bin/python -m src.ara "Pandemi döneminde Merkez Bankası ne yaptı?" --k 3
```

Beklenen (ilk üç):

| tarih | sayi | benzerlik |
|---|---|---|
| 2020-03-17 | 2020-15 | 0.868 |
| 2020-09-24 | 2020-58 | 0.858 |
| 2020-08-20 | 2020-49 | 0.857 |

İlki koronavirüs salgınının başında yapılan olağanüstü toplantı. Kolonlar yanlışsa komut sana hangi kolonları beklediğini söyler.

## İpuçları (takılınca sırayla aç)

1. İki tablo lazım: hangisini hangisine, hangi kolonla bağlarsın? (Alıştırma 06'daki JOIN'i hatırla.)
2. "En yakın k tane" = uzaklığa göre sırala + `LIMIT`. Hangi yönde sıralarsın?
3. `ROUND` NUMERIC ister; `<=>` ise `double precision` döndürür. Alıştırmalarda bunu nasıl çözmüştük?
4. Benzerliği hem SELECT'te hem ORDER BY'da hesaplamak zorunda değilsin, ama dikkat: **yuvarlanmış** değere göre sıralarsan eşitlikler çıkar (alıştırma 02'deki tuzak). Uzaklığın kendisine göre sırala.

## Bonus soru (cevabı kodda değil, düşünmede)

`.venv/bin/python -m src.ara "Politika faizi en son ne kadar?"` dene. İlk sonuç gerçekten **en son** kararı mı getiriyor? Neden? Bunu nasıl düzeltirdin?
