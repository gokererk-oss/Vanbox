# VanBox — Tasarım ve geliştirme kiti v1.0

**Slogan:** Yolculukta bilgi ve eğlence hep yanında.
**Wi-Fi:** VanBox • **Yerel adres:** http://kutu.lan

Karavan/kamp için internet gerektirmeyen aile bilgi ve eğlence merkezi. Onaylanan petrol yeşili, çam yeşili, güneş sarısı ve karavan/doğa konsepti korunmuştur. Logo vektör olarak yeniden çizilmiş; küçük boyutlu uygulama ikonu karavan ve Wi-Fi simgesine indirgenmiştir. Referans PNG'ler orijinal konseptlerdir, üretim SVG'leri birebir iz sürme değildir.

## Dosyalar
- `AGENT_PROMPT.md`: diğer ajana aktarılacak uygulama talimatı.
- `brand/`: yatay/dikey logo, siyah/beyaz logo, simge, uygulama ikonu ve maskable sürüm. 32/48 favicon, ICO; 180 iOS ana ekran, 192/512 PWA/Android, 1024 ana kaynak PNG. SVG'lerde metin vektör eğrilerine çevrilmiştir.
- `icons/`: 24 × 24 SVG arayüz ikonları; `currentColor`, 1.8 px çizgi. SVG'yi inline kullanarak tema rengini miras aldır.
- `game/`: altı kamp taşı, altı monokrom varyant, JSON eşleme, görsel önizleme. 64 × 64 SVG.
- `tokens.json`, `ui/tokens.css`: tema değişkenleri; `contrast.md`: 18 metin/zemin çifti için WCAG AA kontrast hesabı.
- `ui/index.html`: responsive HTML/CSS/JS prototipi. Sistem yazı tipi, dış bağımlılık yok. Normalde uyarı yok; `?warning=1` demo uyarısı ve düşük disk örneği; `?theme=dark` koyu tema. Ekran görüntüleri gerçek HTML'den 390 × 844 ve 1440 × 900 alınmıştır. Mobil tam sayfa görüntüsü de vardır.
- `manifest.webmanifest`: PWA ikon eşlemesi (geliştirme aşamasında mevcut sunucu yollarına uyarlanacak).
- `reference/`: önceki konsept görselleri; yalnızca tasarım referansı, uygulamada kullanılacak bitmap zorunlu değil.

## Stil
Sistem font ailesi: `system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`. Kart başlıkları 14–16 px, bölüm başlıkları 18–19 px, ana düğme 21–27 px; ikincil açıklamalar 12–16 px. Kart radius 16 px, hero 18–22 px. Boşluklar 4/8/12/16/24/32 px. Etkileşimli öğeler en az 44 × 44 px hedef. Mobilde iki sütunlu kart düzeni ve dikey kaydırma; masaüstünde yatay sıralar. Normal durum uyarısız ve sakin; kırmızı sadece sorunlarda. Sarı vurguda koyu metin.

## Çalıştırma / sınırlar
Mevcut Pi uygulamasına entegre etmeden yerelde incelemek için bu klasörden `python3 -m http.server 8080` komutuyla sun, tarayıcıda `http://localhost:8080/ui/` aç. Örnek sayfada gezinme rotaları yer tutucudur; film/oyun/rehber içerikleri ve gerçek disk/sıcaklık işlevi bu tasarım kitinde uygulanmamıştır. Gerçek Pi verileri mevcut backend'den bağlanmalıdır. Manifest tek başına servis worker veya PWA kurulum garantisi vermez; yerel HTTP adresinde tarayıcı güvenli bağlam şartları sınırlayabilir. Wi-Fi erişim noktası ve cihaz gücü bu paket dışında kalır. Elektrik kesintisi sırasında cihazın batarya/UPS ile beslenmesi gerekir.
