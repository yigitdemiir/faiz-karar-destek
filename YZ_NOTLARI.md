# Yapay Zekâ Notları

Bu projede kodun önemli bir kısmı yapay zekâ araçlarıyla yazıldı. Bu dosya, yapay zekânın yaptığı hataları ve bunları nasıl yakaladığımı kaydeder.

| Tarih | Ne istedim | YZ ne yaptı / hata | Nasıl fark ettim | Nasıl düzelttim |
|---|---|---|---|---|
| 11.12.2026 | 2015'ten bugüne tüm serileri tek istekte çekmek | YZ'nin ilk kodu EVDS'nin 1000 satır sınırını bilmiyordu. Servis günlük seriyi sessizce kesti, veri 2015 yerine 2023'te başladı. YZ kontrol için `totalCount` alanına güvenmişti ama EVDS orada da kesilmiş sayıyı bildiriyor. | Çıktı özetinde fonlama maliyetinin ilk tarihi 2023 ve satır sayısı tam 1000 çıktı. (Bu sefer YZ kendi çıktı kontrolünde yakaladı.) | Veri yıl yıl çekiliyor; bir istekte tam 1000 satır gelirse "kesilmiş olabilir" diye hata veriliyor. |
| 11.12.2026 | Yıl yıl çekme | Düzeltme yeni bir hata getirdi: her yılın ilk haftası iki komşu yılın isteğinde de geldi, 80 çift satır oluştu. | Seri + tarih çiftlerinde tekrar sayımı yapıldı. (YZ'nin kendi kontrolü.) | Çift satırlar atılıyor; aynı tarih için farklı değer gelirse hata veriliyor. Ders: her düzeltmeden sonra kontrolleri yeniden çalıştır. |
