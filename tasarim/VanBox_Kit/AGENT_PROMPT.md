# Diğer ajana verilecek prompt

VanBox, Raspberry Pi üzerinde çalışan, karavanda kullanılacak internetten bağımsız yerel aile bilgi ve eğlence portalıdır. Ekli tasarım kitini mevcut kod tabanına entegre et. Yeni bir proje başlatma; önce mevcut dosya yapısını, rotaları ve backend API'lerini incele. Var olan çalışan fonksiyonları koru.

## Tasarım kaynağı ve kurallar
- Ürün adı VanBox; SSID VanBox; adres http://kutu.lan. Slogan: Yolculukta bilgi ve eğlence hep yanında.
- `brand/` içindeki gerçek SVG ve PNG dosyalarını kullan. `reference/` konsept görsellerini birebir bitmap arayüze dönüştürme. Yatay SVG logo, küçük ekranlarda sade favicon ve app-icon kullan. 1024 PNG ana ikon, 180 iOS, 192/512 Android/PWA, maskable PNG mevcut.
- `tokens.json` / `ui/tokens.css` tek renk kaynağı olsun. Açık/koyu tema, sistem teması varsayılanı, kullanıcı seçimini cihazda yerel sakla. Harici font, CDN, görsel veya API bağımlılığı ekleme. Bütün dosyalar yerel sunulsun.
- `ui/index.html` responsive prototipini ve gerçek ekran görüntülerini temel al; mevcut uygulamanın framework'üne uygun bileşenlere böl. Rotaları var olanlara eşleştir; örnek rotaları körlemesine kullanma.
- Mobil 390×844 öncelikli, tablet ve masaüstü responsive. 44×44 px veya daha büyük dokunma hedefleri; görünür klavye focus, semantik HTML, erişilebilir adlar, kontrast. Yatay kaydırma olmasın. Dikey kaydırma kabul edilebilir.
- Sıra: varsa sorun uyarısı; Filmler ve Diziler (birincil); Rehberler (eğitim videoları); Bilgi (Vikipedi Türkçe, iFixit Türkçe, Afet Rehberi, İlk Yardım, Tüm arşivler); Oyunlar (Sudoku, Üçle Patlat, Hafıza Kartları, Adam Asmaca); Kutu Durumu; Wi-Fi/adres.
- Kutu Durumu: gerçek boş disk, CPU sıcaklığı, hazırlanmakta olan video sayısı ve son güncellenme saati. 620 GB/48°C/2 video/10:20 yalnızca örnek değer. Disk uyarısı backend tarafından tanımlanmış eşik aşıldığında görünsün. Veri gelmiyorsa gerçek dışı değer yerine bilinmiyor/erişilemiyor göster. İnternet erişimi olmamasını normal durum kabul et.
- Üçle Patlat: `game/tiles.json` ile çadır, çam ağacı, kamp ateşi, fener, sırt çantası, pusula SVG'lerini eşleştir. Her taş sabit benzersiz ID'ye sahip olsun. Renk tek ayrım kriteri olmasın; siluet ve iç simge korunsun. Monokrom varyantları erişilebilirlik seçeneğine bağla; oyun mekanizmasını mevcut uygulama üzerinde güncelle. Animasyonlarda prefers-reduced-motion destekle.
- PWA manifestini mevcut sunucu köküne göre uyumla. HTTP yerel ağında service worker/kurulum desteğinin tarayıcıya göre sınırlı olabileceğini hesaba kat; bu özellik olmadan da portal çalışsın. Uygulama ikonu üretim dosyaları pakette hazır.

## Kabul kriterleri
1. İnternet kapalıyken yerel Wi-Fi üzerinden içerik ve arayüz çalışır, harici istek yoktur.
2. Açık/koyu tema ile mobil/tablet/masaüstü kontrol edilir. 390×844 genişliğinde yatay taşma yoktur.
3. Uyarı sadece gerçek sorun varsa görünür; cihaz durum verisi gerçek backend'den gelir.
4. Altı kamp taşı küçük oyun hücresinde ve monokrom modda ayırt edilebilir.
5. Mevcut işlevler korunur. Değişen dosyalar, yapılan testler, çalıştırma komutları ve varsa çözülemeyen noktalar raporlanır.
