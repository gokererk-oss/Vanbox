# Aile Kutusu

Aile Kutusu, bir Raspberry Pi 5'i internetsiz de çalışan bir "bilgi ve video kutusuna" çevirir.
Kutu kendi Wi-Fi ağını yayınlar. Ağa bağlanan telefon, tablet ve bilgisayarlar:

- Vikipedi ve benzeri bilgi arşivlerini (Kiwix) okur,
- Filmleri, dizileri ve eğitim videolarını (Jellyfin) izler,
- ana sayfadaki çevrimdışı oyunları (Sudoku, Üçle Patlat, Hafıza Kartları, Adam Asmaca) oynar.

Bu belge kutuyu **kuracak kişi** içindir. Aile üyeleri için `docs/kullanim.md` dosyasına bakın.
Tasarım kararları: `docs/2026-12-15-aile-kutusu-tasarim.md`.

> "Aile Kutusu" şimdilik çalışma adıdır; ürün adı ve logo sonra değişecek.

## Alışveriş listesi

- Raspberry Pi 5, 4 GB
- **5 V / 5 A resmi 27 W adaptör** (daha zayıfı SSD'ye yetmez; Pi USB akımını kısar)
- Resmi Raspberry Pi 5 kasası (fanlı)
- **1 TB veya üzeri USB 3 SSD**, kendi güç kablosu olmayan (denenen: Hiksemi T100, 1 TB)
- 32 GB microSD kart (işletim sistemi için)
- Ethernet kablosu (kurulum sırasında modeme bağlanacak)
- İsteğe bağlı: USB Wi-Fi çubuğu (kutu yayın yaparken ev Wi-Fi'sine bağlanıp internete çıkmak için)

### SSD'de yer nasıl kullanılır?

- Bilgi ve video arşivleri (`config/icerik.conf` varsayılan listesi) yaklaşık **207 GB** tutar.
- 1 TB SSD'de film, dizi ve rehber videoları için yaklaşık **720 GB** kalır.
- 10 GB'ı aşan dev film dosyaları yerine **2–4 GB'lık 1080p H.264 (x264)** dosyaları tercih edin;
  hem yer kazanırsınız hem de kutu bunları dönüştürmeden oynatır.
- Yer yetmezse `config/icerik.conf` içinde `wikipedia_en_all_maxi` satırının başına `#` koyup
  `# wikipedia  wikipedia_en_all_nopic` satırındaki `#` işaretini kaldırın (yaklaşık 65 GB kazanılır),
  sonra `sudo ./icerik-indir.sh` komutunu yeniden çalıştırın.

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
   git clone <depo-adresi> aile-kutusu
   cd aile-kutusu
   ```

   (`<depo-adresi>` henüz belli değil; netleşince buraya yazılacak.) Alternatif: klasörü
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
   Wi-Fi adı (varsayılan `AileKutusu`), Wi-Fi bandı (5 GHz için `a`, eski cihazlar için `bg`),
   Wi-Fi şifresi (en az 8 karakter, Türkçe harf kullanmayın), Ağ klasörleri (Samba) şifresi
   (kullanıcı adı `kutu`), Jellyfin yönetici adı (boş bırakırsanız Jellyfin ayarları atlanır; ad yazarsanız şifre zorunludur) ve şifresi, aile üyelerinin adları
   (ör. `Ayşe, Ali`; `Misafir` profili kendiliğinden eklenir). USB Wi-Fi takılıysa ev Wi-Fi'si de sorulur.
6. **Arşivleri indirin.** Saatler sürebilir; kesilirse aynı komutla kaldığı yerden devam eder.

   ```
   sudo ./icerik-indir.sh
   ```
7. **Videoları ekleyin.** Aile bilgisayarından ağ klasörlerine kopyalayın (`docs/kullanim.md`).
   İlk toplu yükleme için bilgisayarı ve kutuyu aynı ev ağına **kabloyla** bağlayın; Wi-Fi çok yavaştır.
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
- Filmler ve Diziler: `http://kutu.lan/jellyfin`
- Ağ klasörleri: `\\kutu.lan` (Windows), `smb://kutu.lan` (Mac); paylaşımlar `Filmler`, `Diziler`, `Rehberler`; kullanıcı `kutu`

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
| Disk dolmak üzere (%N dolu). | Diskin %90'ı dolu. Gereksiz videoları silin ya da `wikipedia_en_all_nopic`'e geçin (yukarıya bakın). |
| Güç yetersiz (düşük voltaj). Resmi 27 W adaptörü kullanın. | Pi yeterli elektrik alamadı. Resmi 27 W adaptör ve iyi bir kablo kullanın. |
| Adaptör 5 A bildirmiyor; SSD'ye yeterli güç gitmeyebilir. | Adaptör 5 V / 5 A vermiyor. Resmi 27 W adaptöre geçin. |
| SSD yavaş porta takılı. Mavi (USB 3) porta takın. | SSD siyah (USB 2) porttadır. Mavi porta takın. |
| Kutu çok ısındı (N °C). Havalandırmayı kontrol edin. | Fanı ve kasanın hava deliklerini kontrol edin. |
| Vikipedi (Kiwix) / Filmler (Jellyfin) / Web sunucusu / Ağ klasörleri (Samba) çalışmıyor. | İlgili servis durmuş. `sudo systemctl restart kiwix` / `jellyfin` / `nginx` / `smbd` deneyin. Sürerse `sudo ./kur.sh`'yi yeniden çalıştırın. Kiwix, arşivler indirilmeden önce çalışmayabilir. |
| N video hazırlanamadı. | Bazı videolar dönüştürülemedi (bozuk dosya olabilir). Orijinal dosya silinmez; `journalctl -u kutu-video` günlüğüne bakın, dosyayı değiştirin ya da silin. |
| SSD yıpranmış (%N). Yedeğini alıp değiştirmeyi düşünün. | SSD ömrünün sonuna yaklaşıyor. |

Wi-Fi ağı görünmüyorsa telefon 5 GHz desteklemiyor olabilir: `/etc/aile-kutusu/ayarlar.conf`
içinde `WIFI_BANT='bg'` yapıp `sudo ./kur.sh`'yi yeniden çalıştırın.

## Lisans ve bildirimler

`config/icerik.conf` ve `kutu/icerik.py`, HAS_Disk projesinden (MIT, © 2026 Burak Bozkurt)
uyarlanmıştır. Ayrıntı ve lisans metni: `NOTICE`.

## Geliştirici

Testler Pi'de değil, geliştirme bilgisayarında çalışır.

```
python3 -m pytest -q                   # Python testleri
node --test "tests/web/*.test.mjs"     # web testleri (veya: npm run test:web)
```
