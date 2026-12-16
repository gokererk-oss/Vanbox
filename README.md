# VanBox

*Yolculukta bilgi ve eğlence hep yanında.*

VanBox, bir Raspberry Pi 5'i karavanda ve kampta internetsiz çalışan bir "bilgi ve video kutusuna"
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

- Raspberry Pi 5, 4 GB
- **5 V / 5 A resmi 27 W adaptör** (daha zayıfı SSD'ye yetmez; Pi USB akımını kısar)
- Resmi Raspberry Pi 5 kasası (fanlı)
- **1 TB veya üzeri USB 3 SSD**, kendi güç kablosu olmayan (denenen: Hiksemi T100, 1 TB)
- 32 GB microSD kart (işletim sistemi için)
- Ethernet kablosu (kurulum sırasında modeme bağlanacak)
- İsteğe bağlı: USB Wi-Fi çubuğu (kutu yayın yaparken ev Wi-Fi'sine bağlanıp internete çıkmak için)

### SSD'de yer nasıl kullanılır?

- Bilgi ve video arşivleri (`config/icerik.conf` varsayılan listesi) yaklaşık **207 GB** tutar;
  Türkiye haritası yaklaşık **1,6 GB**.
- 1 TB SSD'de film, dizi ve rehber videoları için yaklaşık **720 GB** kalır.
- 10 GB'ı aşan dev film dosyaları yerine **2–4 GB'lık 1080p H.264 (x264)** dosyaları tercih edin;
  hem yer kazanırsınız hem de kutu bunları dönüştürmeden oynatır.
- Yer yetmezse İngilizce Vikipedi'nin resimsiz sürümüne geçin (yaklaşık 65 GB kazanılır). Listeden
  çıkarılan satırın dosyası kendiliğinden **silinmez**; bu yüzden sırayla:
  1. Eski dosyayı silin (Kiwix yeniden başlayınca dosyayı bırakır, yer boşalır):

     ```
     sudo rm /srv/kutu/zim/wikipedia_en_all_maxi_*.zim && sudo systemctl restart kiwix
     ```
  2. Depo klasöründeki `config/icerik.conf` içinde `wikipedia_en_all_maxi` satırının başına `#` koyun,
     `# wikipedia  wikipedia_en_all_nopic` satırındaki `#` işaretini kaldırın.
  3. `tmux` içinde depo klasöründen indirin (saatler sürebilir):

     ```
     sudo ./icerik-indir.sh
     ```

     Betik, yanındaki (depodaki) `config/icerik.conf` listesini kendiliğinden kullanır; bu yüzden
     düzenlediğiniz liste hemen geçerlidir. Depo klasörü yoksa kutunun kendi kopyası
     (`/opt/aile-kutusu/config/icerik.conf`) kullanılır; o kopya bir sonraki `sudo ./kur.sh` ile güncellenir.

## Kurulum

Komutları Pi'ye **Ethernet kablosuyla** bağlıyken, SSH ile yazın. Wi-Fi üzerinden SSH
kullanmayın: kurulum Wi-Fi'yi yeniden yapılandırır ve bağlantınız kopar.

1. **SD kartı hazırlayın.** Raspberry Pi Imager ile Raspberry Pi OS Lite (64 bit) yazın.
   Imager'da SSH'ı açın, kullanıcı adı ve şifre belirleyin.
2. **Donanımı bağlayın.** SSD'yi **mavi (USB 3)** porta takın, Pi'yi Ethernet ile modeme bağlayın,
   açın ve bilgisayarınızdan SSH ile bağlanın (`ssh <kullanici>@<pi-adresi>`).
3. **Depoyu Pi'ye alın.**

   ```
   sudo apt-get update && sudo apt-get install -y git tmux
   git clone https://github.com/gokererk-oss/vanbox aile-kutusu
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
   Wi-Fi adı (varsayılan `VanBox`), Wi-Fi bandı (5 GHz için `a`, eski cihazlar için `bg`),
   Wi-Fi şifresi (en az 8 karakter, Türkçe harf kullanmayın), Ağ klasörleri (Samba) şifresi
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

Tarayıcıda doğrudan oynamayan videolar (HEVC, 10 bit vb.) arka planda otomatik olarak H.264'e
dönüştürülür; bu sırada ana sayfada kuyruk görünür.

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
| Disk bulunamadı. SSD takılı mı? Takılıysa kutuyu yeniden başlatın. | SSD görünmüyor. Kabloyu ve mavi portu kontrol edin, `sudo poweroff` ile kapatıp yeniden açın. Disk yokken SD karta hiçbir şey yazılmaz. |
| Disk dolmak üzere (%N dolu). | Diskin %90'ı dolu. Gereksiz videoları silin ya da `wikipedia_en_all_nopic`'e geçin ("SSD'de yer nasıl kullanılır?" bölümüne bakın: önce eski `maxi` dosyasını silin, yalnız satırı değiştirmek yer açmaz). |
| Güç yetersiz (düşük voltaj). Resmi 27 W adaptörü kullanın. | Pi yeterli elektrik alamadı. Resmi 27 W adaptör ve iyi bir kablo kullanın. |
| Adaptör 5 A bildirmiyor; SSD'ye yeterli güç gitmeyebilir. | Adaptör 5 V / 5 A vermiyor. Resmi 27 W adaptöre geçin. |
| SSD yavaş porta takılı. Mavi (USB 3) porta takın. | SSD siyah (USB 2) porttadır. Mavi porta takın. |
| Kutu çok ısındı (N °C). Havalandırmayı kontrol edin. | Fanı ve kasanın hava deliklerini kontrol edin. |
| Vikipedi (Kiwix) / Filmler (Jellyfin) / Web sunucusu / Ağ klasörleri (Samba) çalışmıyor. | İlgili servis durmuş. `sudo systemctl restart kiwix` / `jellyfin` / `nginx` / `smbd` deneyin. Sürerse `sudo ./kur.sh`'yi yeniden çalıştırın. Kiwix, arşivler indirilmeden önce çalışmayabilir. |
| N video hazırlanamadı. | Bazı videolar hazırlanamadı (bozuk dosya olabilir). Orijinal dosya silinmez. Hangi dosyalar olduğu `sudo ./durum.sh` çıktısında uyarının altında yazar; ayrıntı için `journalctl -u kutu-video \| grep HATA`. Dosyayı değiştirin ya da silin. Aynı dosyaları yeniden denemek için: `sudo -u kutu env PYTHONPATH=/opt/aile-kutusu python3 -m kutu.video yeniden-dene` |
| SSD yıpranmış (%N). Yedeğini alıp değiştirmeyi düşünün. | SSD ömrünün sonuna yaklaşıyor. |

Wi-Fi ağı görünmüyorsa telefon 5 GHz desteklemiyor olabilir. 2.4 GHz'e geçmek için (internet gerekmez;
Ethernet ile SSH'tan yazın; `AileKutusu`, Wi-Fi adınız ne olursa olsun bağlantının iç adıdır):

```
sudo nmcli connection modify AileKutusu 802-11-wireless.band bg 802-11-wireless.channel 6 && sudo nmcli connection up AileKutusu
```

Sonraki `sudo ./kur.sh` çalıştırmaları da bunu korusun diye `/etc/aile-kutusu/ayarlar.conf` içinde
`WIFI_BANT='bg'` yapın (ör. `sudo nano /etc/aile-kutusu/ayarlar.conf`).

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
