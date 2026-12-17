# VanBox

*Yolculukta bilgi ve eğlence hep yanında.*

> **Bu dal Raspberry Pi 3B içindir (`pi3`); Pi 5 sürümü `main` dalındadır.** Pi 5 kullanıyorsanız `main` dalını alın.
> Bu dalı almak için:
>
> ```
> git clone -b pi3 https://github.com/gokererk-oss/vanbox aile-kutusu
> ```

VanBox, bir Raspberry Pi 3B'yi karavanda ve kampta internetsiz çalışan bir "bilgi ve video kutusuna"
çevirir. Kutu kendi Wi-Fi ağını yayınlar. Ağa bağlanan telefon, tablet ve bilgisayarlar:

- Vikipedi ve benzeri bilgi arşivlerini (Kiwix) okur,
- Filmleri, dizileri ve eğitim videolarını (Jellyfin) izler,
- ana sayfadaki çevrimdışı oyunları (Sudoku, Üçle Patlat, Hafıza Kartları, Adam Asmaca) oynar,
- internetsiz, Türkçe etiketli Türkiye haritasına bakar (yer bulmak, rota planlamak; konum ve yol tarifi yok).

Bu belge kutuyu **kuracak kişi** içindir. Aile üyeleri için `docs/kullanim.md` dosyasına bakın.
Tasarım kararları: `docs/2026-12-15-aile-kutusu-tasarim.md`.

Görsel kimlik (logo, renkler, simgeler, oyun taşları) `tasarim/VanBox_Kit/` klasöründeki tasarım
kitinden gelir; sayfaların kullandığı dosyalar `www/` altına kopyalanmıştır. Depo ve kurulum
klasörlerinin iç adları (`aile-kutusu`, `/opt/aile-kutusu`, `/srv/kutu`) değişmedi.

## Alışveriş listesi

- Raspberry Pi 3B (1 GB bellek)
- **Resmi 5 V / 2,5 A adaptör** (zayıf adaptör düşük voltaj uyarısına ve takılmalara yol açar)
- **512 GB USB SSD**, kendi güç kablosu olmayan, düşük tüketimli (Pi 3B'nin USB portları toplam yaklaşık 1,2 A verir ve Ethernet ile aynı veri yolunu paylaşır; bu yüzden portun gücüyle çalışan, az akım çeken bir SSD şarttır. Yine de bağlantı kopuyorsa kendi adaptörü olan bir USB hub ya da kendi güç girişi olan bir SSD kutusu kullanın; adaptörsüz hub akım artırmaz)
- 32 GB microSD kart (işletim sistemi için)
- Ethernet kablosu (kurulum sırasında modeme bağlanacak; Pi 3B'nin Ethernet'i 100 Mbps'tir)
- İsteğe bağlı: USB Wi-Fi çubuğu (kutu yayın yaparken ev Wi-Fi'sine bağlanıp internete çıkmak için)

### SSD'de yer nasıl kullanılır?

- Bilgi ve video arşivleri (`config/icerik.conf` varsayılan listesi, İngilizce Vikipedi resimsiz
  `wikipedia_en_all_nopic`) yaklaşık **140 GB** tutar; Türkiye haritası yaklaşık **1,6 GB**.
- 512 GB SSD'de film, dizi ve rehber videoları için yaklaşık **330 GB** kalır.
- Pi 3B 1080p'yi rahat dönüştüremez; **720p** videolar önerilir. 720p bir film genelde
  **1–2 GB** tutar; yani 330 GB'a yüzlerce film sığar. Dosyaları **H.264 (x264) 720p** olarak
  hazırlayın: kutu bunları dönüştürmeden oynatır.
- HEVC/x265 gibi yeni biçimler (VP9, AV1 dahil; H.264 olmayan her kaynak) Pi 3B'de çok uzun sürer: çözme işlemi yazılımla yapılır, iki
  saatlik bir film saatlerce işlenebilir. Elinizde varsa önce bilgisayarınızda H.264 720p'ye
  çevirmek daha hızlıdır. Ana sayfada bu durumda "(uzun sürebilir)" yazar.
- Yer yetmezse, varsayılan listedeki en büyük kalemler Crash Course (~25 GB) ve TED
  (`ted_mul_*`) satırlarıdır; `config/icerik.conf` içinde bunların başına `#` koyun. Listeden
  çıkarılan satırın dosyası kendiliğinden **silinmez**; indirilmiş `.zim` dosyasını
  `/srv/kutu/zim/` altından silip `sudo systemctl restart kiwix` ile Kiwix'i yeniden başlatın.
- Eski bir `main` (Pi 5) listesinden geliyorsanız `wikipedia_en_all_maxi` satırını
  `wikipedia_en_all_nopic` ile değiştirin ve eski `wikipedia_en_all_maxi_*.zim` dosyasını silin
  (`sudo rm /srv/kutu/zim/wikipedia_en_all_maxi_*.zim`); bu dalda `nopic` zaten varsayılandır.

## Kurulum

Komutları Pi'ye **Ethernet kablosuyla** bağlıyken, SSH ile yazın. Wi-Fi üzerinden SSH
kullanmayın: kurulum Wi-Fi'yi yeniden yapılandırır ve bağlantınız kopar.

1. **SD kartı hazırlayın.** Raspberry Pi Imager ile Raspberry Pi OS Lite **64 bit** yazın
   (Jellyfin yalnız 64 bit arm64 sürümde çalışır; 32 bit seçmeyin).
   Imager'da SSH'ı açın, kullanıcı adı ve şifre belirleyin.
2. **Donanımı bağlayın.** SSD'yi Pi'nin herhangi bir USB portuna takın (Pi 3B'de hepsi USB 2'dir), Pi'yi Ethernet ile modeme bağlayın,
   açın ve bilgisayarınızdan SSH ile bağlanın (`ssh <kullanici>@<pi-adresi>`).
3. **Depoyu Pi'ye alın.**

   ```
   sudo apt-get update && sudo apt-get install -y git tmux
   git clone -b pi3 https://github.com/gokererk-oss/vanbox aile-kutusu
   cd aile-kutusu
   ```

   Depo herkese açıktır, şifre gerekmez. Alternatif: klasörü
   bilgisayarınızdan USB belleğe kopyalayın, belleği Pi'ye takıp klasörü ev dizininize kopyalayın.
4. **SSD'yi hazırlayın.** Disk adını `lsblk` ile bulun (ör. `/dev/sda`; SD kart `mmcblk0`'dır, onu seçmeyin).

   ```
   lsblk
   sudo ./ssd-hazirla.sh /dev/sda
   ```

   Betik diskteki **her şeyi siler**, bu yüzden yalnızca tam olarak `EVET` yazarsanız biçimlendirir.
   SSD zaten `KUTU` etiketli ise dokunmaz; tekrar çalıştırmak güvenlidir.
5. **Kurulumu `tmux` içinde çalıştırın.** SSH bağlantısı koparsa kurulum yarıda kalmaz.

   ```
   tmux
   sudo ./kur.sh
   ```

   Bağlantı koparsa yeniden SSH ile bağlanıp `tmux attach` yazın. Kurulum şunları sorar:
   Wi-Fi adı (varsayılan `VanBox`), Wi-Fi
   şifresi (en az 8 karakter, Türkçe harf kullanmayın), Ağ klasörleri (Samba) şifresi
   (kullanıcı adı `kutu`), Jellyfin yönetici adı ve şifresi, aile üyelerinin adları
   (ör. `Ayşe, Ali`; `Misafir` profili kendiliğinden eklenir). USB Wi-Fi takılıysa ev Wi-Fi'si de sorulur.
   İlk kurulumda Samba şifresi ve Jellyfin yönetici adı zorunludur. Yeniden kurulumda boş
   bırakılabilirler: Samba şifresi değişmez, Jellyfin ayarları atlanır. VanBox giriş ekranı
   (Jellyfin'deki logo ve "VanBox — …" yazısı) da Jellyfin ayarlarıyla birlikte yapılır; yalnız
   Jellyfin yönetici adı ve şifresi girildiğinde uygulanır. Eski bir kurulumu VanBox görünümüne
   geçirirken `sudo ./kur.sh` sırasında yönetici adını ve şifresini girin.
6. **Arşivleri indirin.** Saatler sürebilir; kesilirse aynı komutla kaldığı yerden devam eder.
   Bu adımı da `tmux` içinde çalıştırın.

   ```
   sudo ./icerik-indir.sh
   ```

   Ardından çevrimdışı Türkiye haritasını indirin (yaklaşık **1,6 GB**, yine `tmux` içinde):

   ```
   sudo ./harita-indir.sh
   ```

   Betik OpenStreetMap verisinden (Protomaps'in günlük yapımı) yalnız Türkiye'yi çıkarır, dosyayı
   doğrular ve `/srv/kutu/harita/turkiye.pmtiles` olarak yerleştirir. Kesilirse baştan başlar; aynı
   harita zaten varsa bir şey indirmez. Haritayı güncellemek için ara sıra yeniden çalıştırın
   (`--zorla` aynı haritayı yeniden indirir). Harita indirilince ana sayfada **Harita – Türkiye**
   kartı görünür.
7. **Videoları ekleyin.** Aile bilgisayarından ağ klasörlerine kopyalayın (`docs/kullanim.md`).
   İlk toplu yükleme için bilgisayarı ve kutuyu aynı ev ağına **kabloyla** bağlayın; Wi-Fi çok yavaştır.
   Ev ağında `kutu.lan` adı çalışmaz (yalnız kutunun kendi Wi-Fi'sinde geçerlidir). Bunun yerine
   `\\<pi-adı>.local` (Windows) / `smb://<pi-adı>.local` (Mac) yazın; `<pi-adı>` Imager'da verdiğiniz
   addır (`hostname` komutu gösterir). Olmazsa Pi'nin ev ağı adresini `hostname -I` ile öğrenin
   (`10.42.0.1` dışındaki adres, ör. `192.168.1.40`) ve `\\192.168.1.40` / `smb://192.168.1.40` yazın.
   Pi 3B'nin Ethernet'i 100 Mbps olduğundan büyük yüklemeler zaman alır (yaklaşık 10 MB/sn).
   İnternet de bağlıysa Jellyfin afişleri indirir.
8. **Durumu kontrol edin.**

   ```
   sudo ./durum.sh
   ```

Her adım tekrar çalıştırılabilir. Gerçek Pi üzerinde neyi nasıl doğrulayacağınız için
`docs/pi-kontrol-listesi.md` dosyasına bakın.

### Adresler

- Ana sayfa: `http://kutu.lan` (olmazsa `http://10.42.0.1`)
- Vikipedi: `http://kutu.lan/wiki/`
- Türkiye haritası: `http://kutu.lan/harita/`
- Filmler ve Diziler, Rehberler: `http://kutu.lan/jellyfin` (giriş ekranında VanBox logosu ve yazısı)
- Ağ klasörleri: `\\kutu.lan` (Windows), `smb://kutu.lan` (Mac); paylaşımlar `Filmler`, `Diziler`, `Rehberler`; kullanıcı `kutu`
  (ev ağından kabloyla: `\\<pi-adı>.local` ya da Pi'nin ev ağı adresi; 7. adıma bakın)

## Kütüphaneler

| Paylaşım | Klasör | Jellyfin rafı | Ad kuralı |
|---|---|---|---|
| `Filmler` | `/srv/kutu/filmler` | Filmler | `Film Adı (Yıl)/Film Adı (Yıl).mkv` |
| `Diziler` | `/srv/kutu/diziler` | Diziler | `Dizi Adı/Season 01/Dizi Adı S01E01.mkv` |
| `Rehberler` | `/srv/kutu/rehberler` | Rehberler | Serbest (ilk yardım, düğüm, tamir gibi eğitim videoları) |

Tarayıcıda doğrudan oynamayan videolar (HEVC/x265 gibi yeni biçimler, 10 bit, 720p'den büyük ya da çok yüksek bit hızlı
dosyalar) arka planda otomatik olarak H.264 720p'ye dönüştürülür (Pi 3B'nin donanım kodlayıcısı
ile); bu sırada ana sayfada kuyruk görünür. HEVC/x265 gibi yeni biçimler (VP9, AV1 dahil) çok yavaştır (yukarıya bakın).

Wi-Fi yalnız **2.4 GHz** yayınlanır (Pi 3B 5 GHz bilmez; kurulum bandı kendisi `bg`, kanal 6 yapar).
Bu yüzden aynı anda **2–4 kişi rahat, iyi koşulda 6 kişi** 720p izleyebilir; daha fazlasında takılma olur.
İpucu: Bluetooth kullanmıyorsanız kapatmak 2.4 GHz Wi-Fi'ye yardımcı olabilir (Pi 3B'de ikisi aynı
yongayı paylaşır): `/boot/firmware/config.txt` dosyasının sonuna `dtoverlay=disable-bt` satırını
ekleyip Pi'yi yeniden başlatın.

## Güncelleme

Depo klasöründe:

```
git pull && sudo ./kur.sh
```

Yeniden kurulumda boş bıraktığınız şifreler değişmez. Wi-Fi adı ve bandı
`/etc/aile-kutusu/ayarlar.conf` dosyasından okunur.

## Sorun giderme

`sudo ./durum.sh` disk, sıcaklık, servisler ve video kuyruğunu özetler. Altında "Uyarılar" çıkarsa:

| Uyarı | Anlamı ve çözüm |
|---|---|
| Disk bulunamadı. SSD takılı mı? Takılıysa kutuyu yeniden başlatın. | SSD görünmüyor. Kabloyu ve USB portunu kontrol edin, `sudo poweroff` ile kapatıp yeniden açın. Disk yokken SD karta hiçbir şey yazılmaz. |
| Disk dolmak üzere (%N dolu). | Diskin %90'ı dolu. Gereksiz videoları silin ya da arşiv listesinden Crash Course / TED satırlarını çıkarın ("SSD'de yer nasıl kullanılır?" bölümüne bakın; yalnız satırı çıkarmak yer açmaz, indirilmiş dosyayı da silmelisiniz). |
| Güç yetersiz (düşük voltaj). Resmi 5 V / 2,5 A adaptörü kullanın. | Pi yeterli elektrik alamadı. Resmi 5 V / 2,5 A adaptör ve iyi bir kablo kullanın; SSD'nin de çok akım çekmediğinden emin olun. |
| SSD yavaş bağlantıda. Başka bir USB portu ya da kablo deneyin. | SSD beklenenden yavaş bağlanmış. Başka bir USB portu ya da başka bir kablo deneyin. (Pi 3B'de USB 2 normaldir; uyarı yalnız 480 Mbps'in altına inince çıkar.) |
| Kutu çok ısındı (N °C). Havalandırmayı kontrol edin. | Kasanın hava deliklerini kontrol edin; Pi 3B'de fan yoktur, gerekirse soğutucu takın. |
| Vikipedi (Kiwix) / Filmler (Jellyfin) / Web sunucusu / Ağ klasörleri (Samba) çalışmıyor. | İlgili servis durmuş. `sudo systemctl restart kiwix` / `jellyfin` / `nginx` / `smbd` deneyin. Sürerse `sudo ./kur.sh`'yi yeniden çalıştırın. Kiwix, arşivler indirilmeden önce çalışmayabilir. |
| N video hazırlanamadı. | Bazı videolar hazırlanamadı (bozuk dosya olabilir). Orijinal dosya silinmez. Hangi dosyalar olduğu `sudo ./durum.sh` çıktısında uyarının altında yazar; ayrıntı için `journalctl -u kutu-video \| grep HATA`. Dosyayı değiştirin ya da silin. Aynı dosyaları yeniden denemek için: `sudo -u kutu env PYTHONPATH=/opt/aile-kutusu python3 -m kutu.video yeniden-dene` |
| SSD yıpranmış (%N). Yedeğini alıp değiştirmeyi düşünün. | SSD ömrünün sonuna yaklaşıyor. |

Wi-Fi ağı görünmüyorsa telefon 2.4 GHz ağları listelemiyor olabilir (nadir) ya da kutu henüz açılışını
tamamlamamıştır; bir dakika bekleyin. Pi 3B Wi-Fi'si yalnız 2.4 GHz kanal 6'da yayın yapar;
`/etc/aile-kutusu/ayarlar.conf` içindeki `WIFI_BANT` bu cihazda her kurulumda `bg` olarak zorlanır.

## Lisans ve bildirimler

`config/icerik.conf` ve `kutu/icerik.py`, HAS_Disk projesinden (MIT, © 2026 Burak Bozkurt)
uyarlanmıştır. Harita sayfası MapLibre GL JS, PMTiles ve Protomaps basemaps (BSD-3), Noto Sans
yazı tipleri (OFL) ve Protomaps simgeleri (MIT) kullanır; sürümler `www/harita/kutuphane/README.md`
dosyasındadır. Harita verisi © OpenStreetMap katkıda bulunanlar (ODbL). Ayrıntı ve lisans metinleri:
`NOTICE`.

## Geliştirici

Testler Pi'de değil, geliştirme bilgisayarında çalışır.

```
python3 -m pytest -q                   # Python testleri
node --test "tests/web/*.test.mjs"     # web testleri (veya: npm run test:web)
```
