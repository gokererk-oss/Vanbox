# Aile Kutusu — Tasarım

Tarih: 2026-12-15
Durum: Onaylandı (2026-12-15)

## 1. Amaç ve neden

İnternet yokken de çalışan, Raspberry Pi 5 üzerinde bir "bilgi ve video kutusu".
Kutu kendi Wi-Fi ağını yayınlar; ağa bağlanan telefon/tablet/bilgisayar/TV tarayıcıdan
(veya Jellyfin uygulamasından):

- Vikipedi ve benzeri bilgi arşivlerini (Türkçe + İngilizce, resimli) okur,
- kutudaki film ve dizi arşivini izler (ör. IMDb ilk 100 filmi, Friends gibi klasik diziler).

Kullanım: 1–3 kişilik bir aile; Wi-Fi şifresi gerektiğinde komşu/arkadaşlarla da
paylaşılabilir. Senaryo: internet kesintisi, deprem/afet, internetsiz seyahat/kamp.
Kutu tak-çalıştır olmalı; aile üyelerinin teknik bilgisi gerekmemeli.

## 2. Hedefler

1. Pi açıldıktan ~1 dakika içinde kendi Wi-Fi ağı (WPA2 şifreli, 5 GHz) yayında olur.
2. Ağa bağlanan cihaz tarayıcıda tek bir adresle Türkçe ana sayfaya ulaşır.
3. Ana sayfadan Kiwix arşivleri (Vikipedi vb.) okunur, arama yapılır.
4. Ana sayfadan Jellyfin'e ("Filmler ve Diziler") gidilir: afişli arayüz, diziler
   sezon/bölüm düzeninde, kişi bazında "kaldığın yerden devam", Türkçe altyazı (.srt).
5. 1080p H.264 videolar dönüştürülmeden oynar; en az 5 cihaz aynı anda 1080p izleyebilir.
6. Video eklemek kolaydır: aile bilgisayarından ağdaki "Filmler" / "Diziler"
   klasörüne sürükle-bırak; kutu gerisini kendisi halleder.
7. Kurulum tek betikle, tekrar çalıştırılabilir (idempotent) şekilde yapılır.
8. İçerik (ZIM) indirme betiği: liste dosyasından seçilen arşivlerin en yeni sürümünü
   indirir, boş yer kontrol eder, SHA-256 doğrular, yarıda kalınca devam eder.

## 3. Hedef olmayanlar (v1'de yok)

- Kolibri (Khan Academy platformu).
- Çevrimdışı harita (sonraki sürüm: tek dosyalık Türkiye haritası, PMTiles + MapLibre).
- Wi-Fi'ye bağlanınca sayfanın kendiliğinden açılması (captive portal) — sonraki sürüm.
- Internet-in-a-Box altyapısı.
- Pil/powerbank ile çalışma süresi hedefi.
- İçerik edinme (film/dizi indirme) — kutu yalnızca kullanıcının koyduğu dosyaları sunar.

## 4. Kaçınılacaklar (çalışsa bile başarısızlık sayılır)

- Elektrik aniden kesilince kutunun bozulması / açılmaması.
- SD kartın birkaç ayda yıpranması (gereksiz yazma).
- Kurulum sonrası aile üyesinin komut satırına girmesini gerektiren olağan işler
  (video eklemek, kutuyu açıp kullanmak).
- Birden fazla kişi izlerken Pi'nin canlı video dönüştürmeye zorlanıp takılması.
- İngilizce/teknik arayüz: ana sayfa Türkçe, Jellyfin arayüzü Türkçe ayarlı.

## 5. Kısıtlar

- Donanım: Raspberry Pi 5 (4 GB), resmi Pi 5 kasası (dahili fanlı),
  **5 V / 5 A veren adaptör (resmi 27 W)** — 5 A olmadan Pi USB akımını 600 mA'e kısar,
  **1 TB USB 3 harici SSD** (kendi güç kablosu olmayan; kullanıcı kararı 2026-12-15), microSD (32 GB+) işletim
  sistemi için. RTC pili isteğe bağlı. İsteğe bağlı USB Wi-Fi çubuğu: hotspot
  yayındayken evdeki Wi-Fi'ye bağlanıp internete çıkmak için (bkz. §7.2).
- Pi 5'te **donanım video kodlayıcı yok**: Jellyfin'in canlı video dönüştürmesi
  CPU ile yapılır ve pahalıdır. Bu yüzden videolar önceden tarayıcıların doğrudan
  oynatabileceği hale getirilir (bkz. §7.5). Ses dönüştürme (AC3/DTS → AAC) ve
  .srt altyazı ucuzdur, canlı yapılabilir.
- Wi-Fi: Pi 5'in tek radyosu aynı anda tek bant yayınlar. Varsayılan 5 GHz
  (kanal 36–48, DFS dışı); yalnız 2.4 GHz destekleyen eski cihazlar için ayardan
  2.4 GHz'e geçilebilir.
- İşletim sistemi: Raspberry Pi OS Lite 64-bit (güncel sürüm, NetworkManager ile).
- Jellyfin afiş/özet bilgisini internetten çeker: bunun için kutu ara sıra Ethernet
  ile internete bağlanmalıdır. İnternetsizken eklenen video afişsiz görünür, sonraki
  internet bağlantısında tamamlanır.
- Sistemi tasarlayan (Claude) Pi'ye doğrudan erişemez: kurulum betikleri ve sayfalar
  Pi dışında (Linux konteynerinde) test edilir, Pi üzerindeki adımları kullanıcı çalıştırır.

## 6. Değerlendirilen yaklaşımlar

**Kurulum biçimi**

| Yaklaşım | Artı | Eksi |
|---|---|---|
| Internet-in-a-Box + eklemeler | Çok denenmiş; captive portal ve harita hazır | Uzun kurulum, varsayılan olarak çok sayıda istenmeyen servis, çok katmanlı; uzaktan hata ayıklamak zor; Jellyfin rolü yok |
| **Sade kendi kurulumumuz (seçilen)** | Hızlı kurulum, az parça, her parça bilinir, Pi dışında test edilebilir | Harita ve captive portal hazır gelmez (sonradan eklenebilir) |
| Hazır imaj (Kiwix Hotspot vb.) | En hızlı | Video ve Türkçe ana sayfa yine bizde; güncelliği belirsiz |

**Donanım ve video sunucusu**

| Seçenek | Sonuç |
|---|---|
| Pi 3B + hafif video sayfası | 1 GB RAM, 2.4 GHz ~20 Mbps, 720p'ye zorunlu dönüştürme (~3 hafta), 2–6 izleyici |
| **Pi 5 + Jellyfin (seçilen)** | 1080p doğrudan oynatma, 5 GHz, Jellyfin'in dizi düzeni/afiş/kişi bazlı devam |

Kullanıcı **sade kurulum**, **Pi 5** ve **Jellyfin**'i seçti. Gerekçe: içerik (~500 saat
film/dizi, resimli İngilizce Vikipedi) ve Wi-Fi'yi komşularla paylaşma ihtimali Pi 3B'yi
aşıyor; Jellyfin diziler için sezon/bölüm düzenini ve afişleri hazır getiriyor.

## 7. Kararlaştırılan yapı

### 7.1 Parçalar

| Parça | Görev |
|---|---|
| NetworkManager hotspot | `wlan0` üzerinde Wi-Fi yayını, DHCP/DNS (paylaşımlı mod) |
| kiwix-serve | ZIM arşivlerini sunar, nginx arkasında `/wiki/` altında |
| Jellyfin | Film/dizi kütüphanesi ve oynatma; nginx arkasında `/jellyfin/` altında (Jellyfin "Base URL" ayarı) |
| nginx | Ana sayfa, Kiwix ve Jellyfin'e ters vekil |
| Samba | Aile bilgisayarından video eklemek için ağ klasörleri |
| Video hazırlayıcı (systemd) | Tarayıcıda doğrudan oynamayacak videoları arka planda dönüştürür |
| Ana sayfa | Statik HTML/CSS/JS, Türkçe, telefona uygun, dış kaynak (CDN, font) yok |

### 7.2 Ağ

- Wi-Fi adı ve şifresi kurulumda sorulur (varsayılan ad önerisi: `AileKutusu`).
- Ülke kodu `TR`. Bant varsayılan 5 GHz; `config` dosyasındaki tek ayarla 2.4 GHz.
- Kutunun adresi: `http://10.42.0.1` (NetworkManager paylaşımlı mod varsayılanı) ve
  kısa ad `http://kutu.lan` (NetworkManager'ın dnsmasq'ına eklenen kayıt ile).
  Adresler ana sayfada ve kurulum sonunda yazılır.
- Ethernet takılıysa Pi internete çıkar (güncelleme, ZIM indirme, Jellyfin afişleri);
  hotspot çalışmaya devam eder. Wi-Fi'deki cihazlar da bu sırada internete çıkabilir
  (NetworkManager varsayılanı; ayrıca güvenlik duvarı kurulmaz). *(Kurucu kararı.)*
- USB Wi-Fi çubuğu takılıysa (isteğe bağlı) kurulumda ev Wi-Fi'sine istemci olarak
  bağlanacak şekilde ayarlanabilir; böylece kablo olmadan internet (güncelleme,
  afişler). Hotspot her zaman dahili `wlan0`'da kalır. *(Kurucu kararı.)*
- Bakım için SSH açıktır (şifreli). Samba yazma erişimi şifreli kullanıcıyladır.

### 7.3 Depolama düzeni

- USB 3 SSD ext4 olarak `/srv/kutu` altına UUID ile, `nofail` seçeneğiyle bağlanır
  (disk yoksa sistem yine açılır, ana sayfa "disk bulunamadı" uyarısı verir).
  İşletim sistemi microSD'de kalır. *(Kurucu kararı.)*
- SSD mavi (USB 3) porta takılır; `durum.sh` SSD'nin USB 3 hızında (5 Gbps) bağlı
  olduğunu ve adaptörün 5 A bildirdiğini kontrol eder.
- Klasörler:
  - `/srv/kutu/zim/` — Kiwix arşivleri (~160 GB varsayılan liste)
  - `/srv/kutu/filmler/` — Jellyfin "Filmler" kütüphanesi (Samba paylaşımı "Filmler")
  - `/srv/kutu/diziler/` — Jellyfin "Diziler" kütüphanesi (Samba paylaşımı "Diziler")
  - `/srv/kutu/jellyfin/` — Jellyfin veri ve önbelleği (SD karta yazmasın diye)
- SD kartı korumak için journald günlükleri RAM'de (`Storage=volatile`); yoğun yazan
  her şey SSD'de.
- SSD'yi biçimlendiren betik, biçimlendirmeden önce onay ister.
- Disk sağlığı: boş alan, SSD yıpranma (SMART, USB köprüsü destekliyorsa) ve düşük voltaj periyodik kontrol
  edilir, sorun varsa ana sayfada kırmızı uyarı çıkar (HAS_Disk'teki fikir).

### 7.4 Bilgi arşivleri (Kiwix)

- `config/icerik.conf` dosyasında satır başına bir ZIM (klasör + ad öneki); `#` ile
  kapatılır. HAS_Disk projesinin (https://github.com/schematrix/HAS_Disk, MIT lisanslı)
  `config/content.conf` listesi ve `scripts/download-content.sh` betiği temel alınır;
  lisans bildirimi korunur.
- Varsayılan liste HAS_Disk'inkiyle aynı kapsamda (~160 GB): Türkçe Vikipedi (maxi),
  **İngilizce Vikipedi (maxi, resimli, ~120 GB)**, Vikisözlük, Vikikitap, Vikikaynak,
  Vikisöz, iFixit (TR+EN), PhET (TR), WikiMed, MDWiki, afet/hayatta kalma arşivleri.
- İndirme betiği: Kiwix kataloğundan en yeni sürümü bulur, boş yer payı bırakır,
  yarıda kalan indirmeye devam eder, SHA-256 doğrular, bitince Kiwix kütüphanesine ekler.

### 7.5 Filmler ve diziler (Jellyfin)

**Kütüphaneler ve kullanıcılar**
- İki kütüphane: "Filmler" (`/srv/kutu/filmler`) ve "Diziler" (`/srv/kutu/diziler`).
  Arayüz dili ve meta veri dili Türkçe (yoksa İngilizce'ye düşer).
- Kullanıcılar: kurulumda yönetici (şifreli) + aile üyeleri için şifresiz profiller
  (adları kurulumda sorulur) + bir "Misafir" profili. Her profil kendi "kaldığın yerden
  devam" ve izlenenler listesini tutar. *(Kurucu kararı: aile üyelerinin şifre girmemesi
  için şifresiz; komşularla paylaşımda en kötü ihtimal birinin başkasının profiline
  girmesi.)*
- Jellyfin'in canlı video dönüştürmesi (transcoding) **kapalı veya en düşük öncelikte**:
  video akışı doğrudan oynatma/yeniden paketleme ile yapılır; yalnız ses dönüştürme ve
  altyazı dönüştürmeye izin verilir. *(Kurucu kararı: Pi 5'te donanım kodlayıcı yok.)*
- Jellyfin'in kendi Android/iOS/Android TV uygulamaları da aynı ağda çalışır (bonus).

**Ekleme**
- Aile bilgisayarı kutunun Wi-Fi'sine (veya aynı ev ağına kabloyla) bağlanır, ağda
  "Filmler" ya da "Diziler" klasörünü açar, dosyayı sürükler.
- Adlandırma kuralı Türkçe talimatta örnekle anlatılır:
  - `Filmler/Esaretin Bedeli (1994)/Esaretin Bedeli (1994).mkv`
  - `Diziler/Friends/Season 01/Friends S01E01.mkv` (+ aynı adlı `.tr.srt` altyazı)
  Jellyfin çoğu indirilmiş dosya adını kendisi tanır; kural, tanımadığı durumlar için.
- **Video hazırlayıcı** yeni dosyaları (yazım bitince) kontrol eder:
  - Video H.264 (8-bit) ise dokunmaz — Jellyfin doğrudan oynatır.
  - Video HEVC/x265, 10-bit, VP9/AV1 vb. ise arka planda H.264'e dönüştürür
    (1080p korunur, makul kalite), ses ve altyazı akışlarını korur, başarılı olunca
    orijinalin yerine koyar. Aynı anda tek iş, `nice`/`ionice` ile; Pi 5'te yaklaşık
    gerçek zamanlı hız (2 saatlik film ≈ 2 saat) beklenir.
  - Görüntü tabanlı altyazılar (PGS/VobSub) dönüştürülmez; talimatta .srt kullanılması
    önerilir. *(Kurucu kararı.)*
  - Düşük voltaj algılanırsa (`vcgencmd get_throttled`) iş duraklar, düzelince devam eder.
  - İş bitince Jellyfin kütüphanesi taratılır.
- **Kutu yedek değildir:** ağ klasörüne sürüklemek kopyalar; orijinaller bilgisayarda
  kalır. Talimatta açıkça yazılır.
- İlk toplu yükleme için Pi ve bilgisayarın aynı ev ağına kabloyla bağlanması önerilir
  (Gigabit, ~2–3 saat / TB; Wi-Fi üzerinden çok daha yavaş).
- Silme/yeniden adlandırma: Samba klasöründen (şifreli kullanıcı) yapılır.

### 7.6 Ana sayfa

- Türkçe, telefon öncelikli, büyük dokunma alanları, dış bağımlılık yok.
- Bölümler: **Bilgi** (kurulu Kiwix arşivleri, Kiwix'in kendi listesinden),
  **Filmler ve Diziler** (Jellyfin'e bağlantı), **Kutu durumu** (boş disk alanı,
  sıcaklık, düşük voltaj/disk uyarıları, video hazırlayıcı kuyruğu).
- Kutu durumu bilgisi periyodik olarak üretilen bir JSON'dan okunur (uygulama sunucusu yok).
- Görsel ve içerik fikirleri HAS_Disk ana sayfasından alınabilir (AFAD kaynaklı acil
  durum sayfası dahil, lisansına uygun şekilde).

### 7.7 Kurulum akışı (kullanıcının yapacakları)

1. Raspberry Pi Imager ile Pi OS Lite 64-bit'i SD karta yaz (SSH açık, kullanıcı adı/şifre).
2. SSD'yi mavi USB 3 portuna tak, Pi'yi Ethernet ile modeme bağla, aç, SSH ile bağlan.
3. Proje dosyalarını Pi'ye al.
4. `sudo ./kur.sh` — SSD hazırlama (onaylı), paketler, hotspot, nginx, Kiwix, Jellyfin,
   Samba, video hazırlayıcı, ana sayfa. Sorulanlar: Wi-Fi adı/şifresi, Samba şifresi,
   Jellyfin yönetici şifresi, aile üyelerinin adları.
5. `sudo ./icerik-indir.sh` — arşivleri indirir (saatler sürebilir, kaldığı yerden devam).
6. Videoları ağ klasörlerine kopyala (kablolu, internetli iken — afişler de iner).
7. `sudo ./durum.sh` — her şeyin çalıştığını özetleyen salt-okunur kontrol.

## 8. Kurucuya bırakılanlar

- Kiwix: Debian paketi mi resmi arm64 ikili dosya mı; kütüphane yönetimi
  (`library.xml` + `kiwix-manage` veya klasör izleme).
- Jellyfin kurulumu (resmi Debian deposu) ve ilk kurulum sihirbazının betikle
  otomatikleştirilmesi (Jellyfin API ile kullanıcı, kütüphane, dil, Base URL,
  dönüştürme ayarları).
- Yeni video tespiti (systemd `.path` veya zamanlayıcı), "yazım bitti" tespiti,
  ffmpeg parametreleri (Jellyfin'in kendi `jellyfin-ffmpeg`'i kullanılabilir).
- Ana sayfanın görsel tasarımı (sade, okunaklı, Türkçe).
- `kutu.lan` adının dnsmasq ile çözümlenme biçimi.
- Test stratejisi: betikler ve sayfalar Pi dışında test edilir; hotspot, SSD ve
  gerçek oynatma performansı ancak gerçek Pi'de doğrulanır.
- Depo/dizin yapısı, betik adları (Türkçe adlar tercih edilir).

## 9. Sonradan eklenenler (kullanıcı kararları, 2026-12-15)

- SSD 2 TB yerine **1 TB** (Hiksemi T100, USB 3). Bilgi/video arşivleri ~207 GB, kalan ~720 GB film/dizi/rehber.
- **Video rehberler:** içerik listesine Kiwix video arşivleri (Canadian/Urban/True Prepper, TED doğal afet/su/sağlık/gıda, Crash Course) ve düğüm/izci arşivleri eklendi.
- **"Rehberler" kütüphanesi:** Jellyfin'de üçüncü raf (`/srv/kutu/rehberler`, Samba `[Rehberler]`); kullanıcı kendi eğitim videolarını (ilk yardım, düğüm, tamir) buraya koyar.
- **Oyunlar:** ana sayfada "Oyunlar" bölümü; çevrimdışı Sudoku, Üçle Patlat (özgün eşleştirme oyunu), Hafıza Kartları, Adam Asmaca.
- **İsim/logo/arayüz:** kullanıcı ayrı bir tasarım çalışması yapacak; gelen tasarım ana sayfa, oyunlar, Jellyfin girişi ve Wi-Fi adına uygulanacak ("Aile Kutusu" çalışma adı).

## 10. Çevrimdışı Türkiye haritası (kullanıcı kararı, 2026-12-16)

- **Amaç:** ana sayfadan açılan, internetsiz, Türkçe etiketli, yakınlaştırılabilir Türkiye haritası (yer bakmak, rota planlamak). Canlı GPS/navigasyon hedef değil: tarayıcılar konum iznini yalnız https'te verir; bunun için kullanım kılavuzu telefonlara **Organic Maps** (Türkiye haritası önceden indirilmiş) önerir.
- **Veri:** Protomaps günlük OpenStreetMap yapımından (`https://build.protomaps.com/<tarih>.pmtiles`, liste `https://build-metadata.protomaps.dev/builds.json`) Türkiye kutusu (`25.6,35.8,44.9,42.2`) tam yakınlık (z15) ile çıkarılır: ~1,6 GB, tek dosya `/srv/kutu/harita/turkiye.pmtiles`.
- **İndirme:** `sudo ./harita-indir.sh` (`python3 -m kutu.harita`): go-pmtiles ikili dosyasını (sabit sürüm v1.31.2, sağlama toplamı doğrulanır) indirir, en yeni yapımı bulur, `.part`'a çıkarır, `pmtiles verify` ile doğrular, atomik yerleştirir, `bilgi.json` yazar; aynı yapım zaten varsa atlar; disk/yer kontrolü.
- **Görüntüleme:** `/harita/` sayfası; MapLibre GL + pmtiles + @protomaps/basemaps (npm'den sabit sürümler, depoya gömülü), yerel yazı tipleri ve simgeler; açık/koyu VanBox temasıyla uyumlu; "© OpenStreetMap katkıda bulunanlar" atfı; dosya yoksa Türkçe "Harita henüz indirilmedi" mesajı.
- **Ana sayfa:** harita kurulu ise "Harita" kartı (durum.json `harita` alanı).
- **Kapsam dışı:** adres arama, yol tarifi, konum.

## 11. Pi 3B sürümü (kullanıcı kararı, 2026-12-17)

- `pi3` dalı VanBox'ı Raspberry Pi 3B (1 GB, yalnız 2.4 GHz, USB 2, 5 V / 2,5 A) ve **512 GB** SSD ile çalıştırır; Pi 5 sürümü `main` dalında aynen kalır.
- Cihaz profili (`CIHAZ=pi3|pi5`): `kur.sh` modeli algılar. Pi 3B'de Wi-Fi 2.4 GHz kanal 6 (soru sorulmaz), 720p'de 2–4 eşzamanlı izleyici rahat (iyi koşulda 6); bellek için zram.
- Video: H.264 8-bit, kısa kenar ≤ 720, bit hızı ≤ 4 Mbps ise dokunulmaz; aksi hâlde 720p'ye `h264_v4l2m2m` donanım kodlayıcısıyla (hata olursa `libx264 -preset ultrafast`) dönüştürülür. HEVC/VP9/AV1 çok yavaştır; Kutu Durumu'nda "(uzun sürebilir)".
- İçerik ~140 GB (`wikipedia_en_all_nopic`) + 1,6 GB harita; videolara ~330 GB.
- Ayrıntı: [`docs/superpowers/specs/2026-12-17-pi3-surumu-design.md`](superpowers/specs/2026-12-17-pi3-surumu-design.md).
