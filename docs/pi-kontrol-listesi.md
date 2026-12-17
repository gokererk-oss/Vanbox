# Gerçek Pi üzerinde kontrol listesi

Betikler ve sayfalar Pi dışında test edildi; aşağıdakiler ancak gerçek Raspberry Pi 3B
üzerinde doğrulanabilir. `sudo ./kur.sh` bittikten sonra sırayla deneyin. Her maddede
**Nasıl:** ne yapacağınızı, **İyi sonuç:** neyi görmeniz gerektiğini anlatır.
Komutlar Pi'ye SSH ile (Ethernet üzerinden) bağlıyken yazılır.

> **Kurulumu `tmux` içinde çalıştırın.** SSH bağlantısı koparsa kurulum yarıda
> kalmaz: `sudo apt-get install -y tmux`, sonra `tmux`, içinde `sudo ./kur.sh`.
> Bağlantı koparsa yeniden SSH ile bağlanıp `tmux attach` yazın; kurulum kaldığı
> yerden ekranda görünür.

## 1. Kurulum özeti

- [ ] **Durum özeti temiz**
  - Nasıl: `sudo ./durum.sh`
  - İyi sonuç: Disk boş/toplam alanı yazıyor; Vikipedi (Kiwix), Filmler (Jellyfin),
    Web sunucusu ve Ağ klasörleri (Samba) önünde ✓ var; "Her şey yolunda." yazıyor.
    (Henüz arşiv indirilmediyse Kiwix ✗ olabilir; 4. maddeden sonra ✓ olmalı.)
- [ ] **SSD hızlı porta takılı, güç yeterli**
  - Nasıl: `sudo ./durum.sh` uyarılarına bakın; ayrıca `vcgencmd get_throttled`
  - İyi sonuç: "SSD yavaş bağlantıda" ve "Güç yetersiz (düşük voltaj)" uyarıları yok;
    `throttled=0x0`. Pi 3B'de SSD USB 2'dedir; bu normaldir ve uyarı çıkarmaz
    (uyarı yalnız 480 Mbps'in altında çıkar). "Adaptör 5 A" uyarısı Pi 3B'de hiç yoktur.
    Video dönüştürürken (yük altında) tekrar bakın: `vcgencmd get_throttled` yine `0x0` olmalı.
- [ ] **Günlükler SD karta yazılmıyor**
  - Nasıl: `systemd-analyze cat-config systemd/journald.conf | grep Storage` ve
    `ls -d /run/log/journal`
  - İyi sonuç: Son `Storage=` satırı `Storage=volatile`; `/run/log/journal` klasörü
    var (günlükler RAM'de tutuluyor). `/var/log/journal` altında kurulumdan önceki
    eski dosyalar kalmış olabilir; bunlar sorun değildir, yenileri oraya yazılmaz.

## 2. Wi-Fi ağı

- [ ] **Ağ görünüyor**
  - Nasıl: Telefonun Wi-Fi listesini açın.
  - İyi sonuç: Kurulumda verdiğiniz ağ adı (varsayılan `VanBox`) listede.
    Pi 3B yalnız 2.4 GHz yayınlar: `nmcli -f 802-11-wireless.band,802-11-wireless.channel connection show AileKutusu`
    çıktısı `bg` ve `6` olmalı (telefonun Wi-Fi ayrıntılarında 2.4 GHz, kanal 6).
- [ ] **Telefon bağlanıyor**
  - Nasıl: Ağa kurulum şifresiyle bağlanın; telefonun Wi-Fi ayrıntılarında IP adresine bakın.
  - İyi sonuç: Bağlantı kuruluyor, telefon `10.42.0.x` adresi alıyor.
    Pi'de `nmcli -f GENERAL.STATE connection show AileKutusu` → `activated`
    (`AileKutusu` bağlantının iç adıdır; Wi-Fi adı ne olursa olsun aynıdır).

- [ ] **Bellek sıkıştırma (zram) ve bellek durumu**
  - Nasıl: `swapon --show` ve `free -h`
  - İyi sonuç: `swapon --show` çıktısında bir `zram0` satırı var (Raspberry Pi OS'in kendi
    `rpi-swap` düzeninden gelmiş olabilir; fark etmez). `free -h` toplam bellek ~900 MB gösteriyor
    ve Jellyfin çalışırken `available` değeri sıfıra inmiyor.
- [ ] **Donanım video kodlayıcısı çalışıyor**
  - Nasıl: Kutunun kullandığı ayarlarla 3 saniyelik deneme videosu kodlayın:
    `ffmpeg -hide_banner -f lavfi -i testsrc=d=3:s=1280x720 -c:v h264_v4l2m2m -b:v 2500k -g 60 -profile:v 100 -pix_fmt yuv420p -f null -`
  - İyi sonuç: Komut birkaç saniyede biter; çıktının sonunda `Conversion failed` yazmaz
    (Pi 3B'nin donanım H.264 kodlayıcısı çalışıyor). `Conversion failed` ya da
    `Error setting option` görürseniz kutu her dönüştürmede yazılım kodlayıcıya
    (`libx264 -preset ultrafast`) düşer; çalışır ama çok yavaştır.

## 3. Ana sayfa

- [ ] **`kutu.lan` açılıyor**
  - Nasıl: Wi-Fi'ye bağlı telefonda tarayıcıya `http://kutu.lan` yazın; sonra `http://10.42.0.1` deneyin.
  - İyi sonuç: İkisi de Türkçe VanBox ana sayfasını açıyor (üstte VanBox logosu);
    "Kutu Durumu" bölümünde boş alan, sıcaklık ve güncellenme saati görünüyor ("bilinmiyor" yok).
- [ ] **Telefona eklenince VanBox simgesi**
  - Nasıl: Telefonda `http://kutu.lan` açıkken tarayıcı menüsünden "Ana ekrana ekle".
  - İyi sonuç: Ana ekranda karavanlı VanBox simgesi ve "VanBox" adı çıkıyor; dokununca ana sayfa açılıyor.
- [ ] **Koyu tema**
  - Nasıl: Ana sayfada sağ üstteki ay düğmesine dokunun, sayfayı yenileyin; sonra bir oyunu açın.
  - İyi sonuç: Sayfa koyu renge geçiyor, yenileyince ve oyunlarda da koyu kalıyor.

## 4. Vikipedi (Kiwix)

- [ ] **Arama çalışıyor**
  - Nasıl: `sudo ./icerik-indir.sh` bittikten sonra ana sayfadan Vikipedi'yi açın,
    arama kutusuna `Ankara` yazın.
  - İyi sonuç: Sonuç listesi geliyor, makale resimleriyle açılıyor; adres `http://kutu.lan/wiki/...`.

## 5. Filmler ve diziler (Jellyfin)

- [ ] **Giriş ekranında profiller**
  - Nasıl: `http://kutu.lan/jellyfin` adresini açın.
  - İyi sonuç: Arayüz Türkçe; giriş ekranında aile üyelerinin adları ve `Misafir`
    görünüyor; Misafir şifresiz giriyor. Yönetici şifreyle giriyor.
- [ ] **VanBox giriş ekranı**
  - Nasıl: `http://kutu.lan/jellyfin` giriş ekranına bakın. Bu görünüm yalnız `sudo ./kur.sh`
    sırasında Jellyfin yönetici adı ve şifresi girildiğinde uygulanır; yeniden kurulumda yönetici
    adını boş bıraktıysanız `sudo ./kur.sh`'yi yönetici adı ve şifresiyle yeniden çalıştırın.
  - İyi sonuç: VanBox logosu (açık zemin üzerinde) ve "VanBox — Yolculukta bilgi ve eğlence hep
    yanında." yazısı var; giriş düğmesi VanBox yeşili. Diğer Jellyfin sayfalarının görünümü
    değişmemiş. Kurulum çıktısında "Jellyfin görünüm ayarı yapılamadı" uyarısı çıktıysa filmler
    yine çalışır; yalnız bu görünüm eksik kalır.
- [ ] **Jellyfin verisi SSD'de (SD kartta değil)**
  - Nasıl:
    - `systemctl show jellyfin -p Environment -p EnvironmentFiles`
    - `sudo cat /proc/$(systemctl show -p MainPID --value jellyfin)/environ | tr '\0' '\n' | grep JELLYFIN_`
    - `sudo ls /srv/kutu/jellyfin/veri`
  - İyi sonuç: `EnvironmentFiles=` satırında `/etc/aile-kutusu/jellyfin.env` var
    (`Environment=` satırı yalnızca birim dosyasındaki değerleri gösterir; ortam
    dosyasındakileri göstermez). Çalışan süreçte
    `JELLYFIN_DATA_DIR=/srv/kutu/jellyfin/veri` ve
    `JELLYFIN_CACHE_DIR=/srv/kutu/jellyfin/onbellek` ve
    `JELLYFIN_LOG_DIR=/srv/kutu/jellyfin/gunluk` yazıyor.
    `/srv/kutu/jellyfin/veri` içinde `data`, `metadata` gibi klasörler var.
- [ ] **Kütüphaneler**
  - Nasıl: Yönetici olarak Pano → Kütüphaneler.
  - İyi sonuç: `Filmler` (`/srv/kutu/filmler`), `Diziler` (`/srv/kutu/diziler`) ve
    `Rehberler` (`/srv/kutu/rehberler`) var.
- [ ] **Rehberler rafı görünüyor mu**
  - Nasıl: Bilgisayardan `\\kutu.lan\Rehberler` paylaşımına kısa bir video (ör. bir düğüm
    bağlama klibi) kopyalayın; Jellyfin ana sayfasında `Rehberler` rafına bakın.
  - İyi sonuç: Paylaşım açılıyor, video birkaç dakika içinde `Rehberler` rafında
    görünüyor ve oynuyor (H.264 değilse önce otomatik dönüştürülür).
- [ ] **H.264 film doğrudan oynuyor**
  - Nasıl: H.264 bir filmi telefonda/bilgisayarda oynatın; oynatıcıda ayarlar (⚙) →
    "Oynatma bilgisi" (*Playback Info*).
  - İyi sonuç: Oynatma yöntemi **Doğrudan oynatma** (*Direct Play*). "Kod dönüştürme"
    (*Transcoding*) yazmamalı. Pi'de `pgrep -a ffmpeg` Jellyfin'e ait bir ffmpeg göstermiyor.
- [ ] **Jellyfin ilk açılış süresi**
  - Nasıl: Telefonda `http://kutu.lan/jellyfin` adresini ilk kez açın (kutuyu yeni
    başlattıktan sonra); açılırken Pi'de `free -h` çalıştırın.
  - İyi sonuç: Giriş ekranı birkaç on saniye içinde geliyor (1 GB bellekte ilk yükleme yavaştır,
    ikinci açılış çok daha hızlıdır); bellek tükenmiyor, `dmesg | grep -i 'out of memory'` boş.
- [ ] **2–4 cihazda aynı anda 720p (iyi koşulda 6)**
  - Nasıl: İki ila dört cihazda (2.4 GHz Wi-Fi) farklı 720p H.264 filmleri aynı anda
    10 dakika oynatın; bu sırada Pi'de `top` çalıştırın. Sonra altı cihazla deneyin.
  - İyi sonuç: 2–4 cihazda takılma/bekleme yok; işlemci kullanımı düşük (canlı dönüştürme yok);
    hepsinde "Oynatma bilgisi" *Direct Play*. 6 cihazda ara sıra kısa bekleme olabilir
    (2.4 GHz Wi-Fi sınırı).
- [ ] **Gerçek dönüştürme testi (1080p H.264 → 720p)**
  - Nasıl: Bilgisayardan `\\10.42.0.1\Filmler` klasörüne (kullanıcı `kutu`) tek bir 1080p
    H.264 film kopyalayın. `journalctl -u kutu-video -f` ile izleyin; bitince
    `ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,profile,pix_fmt,height -of csv=p=0 <dosya>`
  - İyi sonuç: Günlükte `TAMAM: filmler/<dosya> (dönüştürüldü)` var (`HATA:` yok); ffprobe
    kodek `h264`, `pix_fmt` `yuv420p`, yükseklik `720` (yatay videoda) veriyor; profil
    donanım kodlayıcıda `High`, yazılım yedeğinde `Constrained Baseline` olabilir (ikisi de olur); çıktı `.mkv`; Jellyfin'de
    film *Direct Play* oynuyor. `pgrep -a ffmpeg` sırasında komutta `h264_v4l2m2m` görünmeli
    (görünmüyorsa günlükte yazılım kodlayıcıya düşüldüğü yazar). İşlem süresini not edin.
- [ ] **Takılan dönüştürme izleniyor**
  - Nasıl: Bir dönüştürme sürerken `journalctl -u kutu-video | grep -E 'UYARI|HATA|TAMAM'`
    çalıştırın. Kural: ffmpeg çıktısı 10 dakika (600 sn) büyümezse takılmış sayılıp öldürülür.
  - İyi sonuç: Çıktı sürekli büyüdüğü sürece (uzun HEVC dönüştürmeleri dahil) iş kesilmiyor; ana
    sayfada "(uzun sürebilir)" yazıyor. Takılma olursa Pi 3B'de günlükte
    `UYARI: <dosya>: donanım kodlayıcı başarısız, yazılım kodlayıcıyla deneniyor` çıkar ve iş bir
    kez yazılım kodlayıcıyla yeniden denenir; `HATA` yalnız o da başarısız olursa yazılır
    (`donanım: …; yazılım: …`). Kutu kilitlenmiyor, sıradaki videolar işlenmeye devam ediyor.
- [ ] **HEVC/x265 gibi yeni biçimli örnek dönüştürülüyor** (Pi 3B'de çok yavaştır; kısa bir klip deneyin)
  - Nasıl: Bilgisayardan `\\10.42.0.1\Filmler` klasörüne (kullanıcı `kutu`) bir HEVC
    film kopyalayın. Birkaç dakika sonra ana sayfadaki video kuyruğuna ve
    `journalctl -u kutu-video` çıktısındaki `TAMAM:` / `HATA:` satırlarına bakın.
  - İyi sonuç: Kopyalama bitince dosya kuyruğa giriyor, dönüştürülüyor; günlükte
    `TAMAM: filmler/<dosya> (dönüştürüldü)` satırı çıkıyor (`HATA:` satırı yok); sonunda aynı
    adlı `.mkv` dosyası kalıyor ve
    `ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,pix_fmt -of csv=p=0 <dosya>`
    `h264,yuv420p` veriyor. Jellyfin'de bu film de *Direct Play* oynuyor.
- [ ] **Dönüştürme sürerken film oynamaya devam ediyor (bellek)**
  - Nasıl: Bir cihazda Jellyfin'den bir film oynatırken bilgisayardan `\\10.42.0.1\Filmler`
    klasörüne kısa bir 4K HEVC klip kopyalayın; dönüştürme bitene kadar filmi izlemeye devam
    edin. Sonra Pi'de `dmesg | grep -i oom` çalıştırın.
  - İyi sonuç: Film kesilmeden oynamaya devam ediyor; `dmesg | grep -i oom` boş. Bellek yine
    de dolarsa çekirdek önce dönüştürmeyi (ffmpeg) durdurur, Jellyfin'i değil; o zaman
    dönüştürme yarıda kalabilir (günlükte `UYARI:` / `HATA:`) ama film oynamayı sürdürür.

## 6. Ağ klasörleri (Samba)

- [ ] **Bilgisayardan video eklenebiliyor**
  - Nasıl: Windows'ta Dosya Gezgini adres çubuğuna `\\10.42.0.1\Filmler`
    (Mac'te Finder → Sunucuya Bağlan → `smb://10.42.0.1/Filmler`); kullanıcı `kutu`,
    kurulumdaki Samba şifresi.
  - İyi sonuç: Klasör açılıyor, dosya kopyalanabiliyor; birkaç dakika içinde film
    Jellyfin'de görünüyor.
- [ ] **Windows'tan bağlanma**
  - Nasıl: Wi-Fi'ye bağlı bir Windows bilgisayarda Dosya Gezgini adres çubuğuna
    `\\10.42.0.1\Filmler`, sonra `\\10.42.0.1\Diziler` yazın; kullanıcı adı `kutu`,
    şifre kurulumdaki Samba şifresi ("Kimlik bilgilerimi hatırla" işaretlenebilir).
  - İyi sonuç: İki klasör de açılıyor; içine klasör oluşturulabiliyor, dosya
    kopyalanıp silinebiliyor. Kullanıcı adı/şifre penceresi tekrar tekrar gelmiyor.
- [ ] **Mac'ten bağlanma**
  - Nasıl: Finder → Git → Sunucuya Bağlan (⌘K) → `smb://10.42.0.1/Filmler`, sonra
    `smb://10.42.0.1/Diziler`; "Kayıtlı Kullanıcı" olarak `kutu` ve Samba şifresi.
  - İyi sonuç: İki klasör de açılıyor; Finder'dan dosya kopyalanıp siliniyor.
    Kopyalanan dosyaların yanında `._dosya` adlı artıklar oluşmuyor
    (`ls -A /srv/kutu/filmler`).
- [ ] **Samba günlüğünde modül hatası yok**
  - Nasıl: Windows ve Mac'ten bağlandıktan sonra
    `journalctl -u smbd -b | grep -iE 'vfs|fruit|catia|streams_xattr|error'`
  - İyi sonuç: Çıktı boş; özellikle "Failed to load vfs module", "fruit" ya da
    "streams_xattr" hatası yok.

## 7. Elektrik kesintisi ve disk

- [ ] **Fişi çekip tekrar açma**
  - Nasıl: Kutu çalışırken (tercihen bir film oynarken) fişi çekin, 10 saniye sonra takın.
  - İyi sonuç: 2 dakika içinde Wi-Fi ağı görünüyor, `http://kutu.lan` açılıyor,
    Jellyfin filmleri oynatıyor. Pi'de `findmnt /srv/kutu` SSD'yi gösteriyor;
    `sudo dmesg | grep -i 'EXT4-fs'` yalnızca olağan bağlama/kurtarma satırları
    gösteriyor ("error" yok).
- [ ] **SSD çıkarılıp açma**
  - Nasıl: `sudo poweroff`, SSD'yi çıkarın, Pi'yi açın.
  - İyi sonuç: Pi yine açılıyor (en fazla ~10 saniye ek bekleme), Wi-Fi ve ana sayfa
    çalışıyor; ana sayfada kırmızı "Disk bulunamadı" uyarısı var.
    `ls -A /srv/kutu` boş (SD karta klasör/dosya yazılmamış). Sonra kapatıp SSD'yi
    takın, açın: uyarı kalkıyor, filmler ve Vikipedi geri geliyor.

## 8. Çevrimdışı Türkiye haritası

- [ ] **Harita iniyor ve doğrulanıyor**
  - Nasıl: Pi internete bağlıyken, `tmux` içinde depo klasöründen `sudo ./harita-indir.sh`
    (yaklaşık 1,6 GB; bağlantıya göre yarım saat ile birkaç saat).
  - İyi sonuç: Çıktıda sırayla `go-pmtiles 1.31.2 indiriliyor (go-pmtiles_1.31.2_Linux_arm64.tar.gz)`,
    `SHA-256 doğru`, `Türkiye haritası indiriliyor (…pmtiles, yaklaşık 1,6 GB)`,
    `pmtiles verify ile doğrulanıyor` ve en sonda `OK Türkiye haritası hazır` satırları var.
    `ls -l /srv/kutu/harita` → `turkiye.pmtiles` (≈1,6 GB, `-rw-r--r--`) ve `bilgi.json`;
    `.part` dosyası yok. (`SHA-256 uyuşmuyor` ya da arşiv bulunamadı hatası çıkarsa go-pmtiles
    sürüm dosya adı değişmiş olabilir: `kutu/harita.py` içindeki `PMTILES_SURUM`/`PMTILES_SHA256`.)
- [ ] **Tekrar çalıştırınca indirmiyor**
  - Nasıl: `sudo ./harita-indir.sh` komutunu bir daha çalıştırın.
  - İyi sonuç: `== Harita güncel (…)` yazıp hemen bitiyor (Protomaps o gün yeni yapım
    yayımladıysa yenisini indirir; bu da doğrudur).
- [ ] **Ana sayfada Harita kartı**
  - Nasıl: Telefonda `http://kutu.lan` açın (birkaç dakika içinde durum yenilenir).
  - İyi sonuç: **Bilgi** bölümünde harita simgeli "Harita – Türkiye" kartı var; dokununca
    `http://kutu.lan/harita/` açılıyor.
- [ ] **Harita internetsiz çalışıyor**
  - Nasıl: Pi'nin Ethernet kablosunu çıkarın (USB Wi-Fi varsa ev ağından da ayırın). Kutunun
    Wi-Fi'sine bağlı telefonda `http://kutu.lan/harita/` açın; iki parmakla İstanbul'a, sonra
    bir köye kadar yakınlaştırın; ay/güneş düğmesine dokunun.
  - İyi sonuç: Türkiye haritası açılıyor; yer adları Türkçe harflerle (ç, ğ, ı, İ, ö, ş, ü)
    doğru yazıyor; sokak düzeyine kadar yakınlaşıyor; sağ altta "© OpenStreetMap katkıda
    bulunanlar · Protomaps" yazıyor; koyu temada harita da koyulaşıyor. Konum izni sorulmuyor.
    Telefon kaydırırken takılmıyor (eski telefonlarda ilk açılış birkaç saniye sürebilir).
