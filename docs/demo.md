# Demo senaryosu (5 dakika)

Projeyi canlı göstermek için adım adım akış. Her adımda ne gösterileceği ve ne söyleneceği var.

## Hazırlık (demodan önce)

```bash
docker compose up -d                 # veri daha önce yüklendiyse bu kadarı yeter
docker compose ps                    # db, api, panel: "healthy" / "Up"
```

- Tarayıcıda iki sekme aç: panel (http://localhost:8502) ve API belgeleri (http://localhost:8000/docs).
- "Yapay zekâ ile cevapla" düğmesine bir kez basıp dene: Gemini kotası ve internet bağlantısı çalışıyor mu?

## 1. Problem ve veri (45 sn)

**Göster:** Panelin üstündeki özet kutuları.

**Söyle:**
- "TCMB'nin açık verilerinden mevduat faizlerini, kredi faizlerini, fonlama maliyetini ve enflasyonu çekiyorum."
- "Asıl soru şu: mevduat faizi enflasyonun üstünde mi? Yani paranı bankada tutunca alım gücün artıyor mu?"
- "Veri hattı tek komutla EVDS'den 10 seriyi çekip PostgreSQL'e yüklüyor. Geçici hatalarda tekrar deniyor, TCMB geçmişe dönük düzeltme yaparsa onu da yansıtıyor."

## 2. Grafikler ve reel faiz (1 dk)

**Göster:**
- Mevduat faizi ve enflasyon grafiği. 2022'de iki çizginin ayrıldığı yerin üzerine fareyle gel.
- Reel faiz grafiğindeki kırmızı (negatif) dönem.

**Söyle:**
- "Reel faiz Fisher denklemiyle hesaplanıyor: (1 + faiz) / (1 + enflasyon) − 1."
- "Temmuz 2021'den 2024 sonbaharına kadar reel faiz neredeyse hep negatifti; yani mevduat sahibi enflasyona karşı kaybetti. Kasım 2024'ten beri her ay pozitif."
- "Hesap SQL'de yapılıyor; 12 ay önceki TÜFE için `LAG` pencere fonksiyonunu kullanıyorum."

## 3. API (45 sn)

**Göster:** `/docs` sayfasında `/reel-faiz` endpoint'i: `ay=2026-11` ile çalıştır, sonra `ay=2026-13` ile.

**Söyle:**
- "Panel veritabanına doğrudan bağlanmıyor, her şeyi bu API'den alıyor."
- "Geçersiz bir ay 422 döner ve veritabanına hiç gidilmez. Cevap biçimleri Pydantic ile tanımlı; bu sayfa kendiliğinden oluşuyor."

## 4. RAG: kararlarda arama ve cevap (1.5 dk)

**Göster:** Panelde "TCMB kararlarında ara" bölümü.

1. Şunu sor: *Pandemi döneminde Merkez Bankası ne yaptı?* Gelen sonuçlara bak: hiçbirinde "pandemi" kelimesi geçmiyor, "Koronavirüs salgını…" diye başlıyorlar.
   - **Söyle:** "Arama kelimeye değil anlama bakıyor. Metinleri yerel bir embedding modeliyle vektöre çevirip pgvector'da saklıyorum."
2. "Yapay zekâ ile cevapla" düğmesine bas. Cevaptaki `[1]` numarasının altta 1 numaralı kaynak kutusuna karşılık geldiğini göster.
   - **Söyle:** "Model yalnızca bulunan paragraflara dayanıyor ve her cümleyi kaynaklıyor. Linke tıklayınca TCMB'deki orijinal duyuru açılıyor."
3. Şunu sor: *Merkez Bankası kripto paralar hakkında ne düşünüyor?* Model "kaynaklarda bilgi yok" diyor.
   - **Söyle:** "Bilmediği yerde uydurmuyor. Bunu talimatla istedim ve denedim."

## 5. Mühendislik ve sınırlar (1 dk)

**Söyle:**
- "Her şey Docker Compose ile tek komutla ayağa kalkıyor: veritabanı, API, panel ve veri hattı. Embedding modeli imajın içinde."
- "GitHub Actions her push'ta testleri çalıştırıyor. Testlerin hataları gerçekten yakaladığını, koda bilerek hata ekleyerek de denedim."
- **Bilinen sınır:** "'En son faiz kaç?' sorusunda arama en yeni kararı getirmeyebilir, çünkü anlamsal arama tarihe bakmıyor. Model bu durumda 'kaynaklar arasında en yenisi şu tarihli karar' diyor, uydurmuyor. Çözüm tarih filtreli hibrit arama, sıradaki işim o."

## Olası sorular

| Soru | Kısa cevap |
|---|---|
| Neden ayrı bir vektör veritabanı değil de pgvector? | Veri zaten PostgreSQL'de. 426 parça için ayrı bir sistem gereksiz karmaşıklık olurdu; tek sistem, tek yedek. |
| Parça boyutunu nasıl seçtin? | Bütün karar tek vektör olursa anlam bulanıklaşıyor, tek cümle olursa bağlam kopuyor. Paragrafları ~900 karaktere kadar birleştirdim, paragrafı hiç bölmedim. En uzun parça 364 token, modelin 512 sınırının altında. |
| Neden Gemini? | Ücretsiz katmanı var. Ücretsiz katmandaki modelleri ölçtüm, en hızlısını seçtim. Modele özgü kod tek fonksiyonda, sağlayıcı değiştirmek kolay. |
| Model uydurursa? | Talimat yalnızca kaynaklara dayanmasını ve her bilgiyi numarayla göstermesini istiyor. Cevapları kaynak metinlerle karşılaştırarak kontrol ettim. Panel de "önemli bilgiyi kaynaktan doğrula" uyarısı gösteriyor. |
| Yapay zekâ kullandın mı? | Evet, Claude Code ile. Yapay zekânın yaptığı hataları ve nasıl yakaladığımı YZ_NOTLARI.md'de tek tek yazdım. |
