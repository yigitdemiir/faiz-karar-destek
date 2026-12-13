-- PPK karar metinleri ve aranabilir parçaları (RAG).
-- Çalıştırma: psql -d faiz_karar_destek -f sql/rag_schema.sql
-- Tekrar çalıştırmak güvenli (IF NOT EXISTS).

CREATE EXTENSION IF NOT EXISTS vector;

-- Her PPK faiz kararı için bir satır.
CREATE TABLE IF NOT EXISTS ppk_kararlar (
    sayi    TEXT PRIMARY KEY,          -- TCMB duyuru sayısı, ör. 2026-53
    tarih   DATE NOT NULL,             -- karar tarihi
    baslik  TEXT NOT NULL,
    url     TEXT NOT NULL
);

-- Kararların aranabilir parçaları. Bir karar birkaç parçaya bölünür.
-- embedding: metnin anlamını taşıyan 384 sayılık vektör
-- (intfloat/multilingual-e5-small modeli 384 boyutlu vektör üretir).
CREATE TABLE IF NOT EXISTS ppk_parcalar (
    sayi       TEXT NOT NULL REFERENCES ppk_kararlar(sayi) ON DELETE CASCADE,
    sira       INT  NOT NULL,          -- parçanın karardaki sırası (0'dan)
    metin      TEXT NOT NULL,
    embedding  vector(384) NOT NULL,
    PRIMARY KEY (sayi, sira)
);

-- Yaklaşık en yakın komşu indeksi (HNSW), kosinüs uzaklığı için.
-- Birkaç yüz parçada PostgreSQL tam taramayı da hızlı yapar; indeks, veri
-- büyüdüğünde aramanın hızlı kalması için. Sorguda "<=>" operatörü bunu kullanır.
CREATE INDEX IF NOT EXISTS ppk_parcalar_embedding_idx
    ON ppk_parcalar USING hnsw (embedding vector_cosine_ops);
