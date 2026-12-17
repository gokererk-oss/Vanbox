# VanBox — Raspberry Pi 3B sürümü (tasarım)

Tarih: 2026-12-17 · Dal: `pi3` (ana sürüm `main` Pi 5 için değişmeden kalır) · Durum: kullanıcı onayladı

## Amaç
Aynı VanBox'ı (Kiwix, Jellyfin, Rehberler, oyunlar, harita, VanBox arayüzü) kullanıcının elindeki **Raspberry Pi 3B** (1 GB RAM, yalnız 2.4 GHz Wi-Fi, USB 2, 100 Mbps Ethernet, 5 V / 2,5 A) ve **512 GB USB SSD** ile çalıştırmak. Neden: Pi 5 almadan mevcut cihazla başlamak.

## Hedefler
1. Kurulum Pi 3B'yi tanır ve Pi 3 profiliyle kurar; yanlış "Pi 5 değil", "SSD yavaş port", "5 A adaptör" uyarıları çıkmaz.
2. Wi-Fi 2.4 GHz (bg, kanal 6); 720p'de 2–4 eşzamanlı izleyici rahat, iyi koşulda 6.
3. Videolar: H.264 8-bit 4:2:0, kısa kenar ≤ 720 ve toplam bit hızı ≤ 4 Mbps ise dokunulmaz; aksi hâlde kısa kenar 720'ye ölçeklenip Pi 3'ün donanım H.264 kodlayıcısıyla (`h264_v4l2m2m`, ~2,5 Mbps) dönüştürülür. HEVC/VP9/AV1 kaynaklar yazılımla çözüldüğü için çok yavaştır; Kutu Durumu'nda "uzun sürebilir" notu gösterilir.
4. Jellyfin korunur; 1 GB RAM için zram bellek sıkıştırması etkinleştirilir.
5. İçerik ≈140 GB: İngilizce Vikipedi resimsiz (`wikipedia_en_all_nopic`); diğer arşivler ve harita aynı. Videolara ≈330 GB kalır.
6. Belgeler Pi 3B + 512 GB'a göre: alışveriş listesi, 2.4 GHz, 720p dosya önerisi, Pi 3 kontrol listesi maddeleri.

## Hedef olmayanlar
- Pi 3B+'nın 5 GHz'i, Pi 4/Zero desteği, hafif video sayfası (Jellyfin yerine), canlı dönüştürme.

## Yaklaşımlar
| Yaklaşım | Artı | Eksi |
|---|---|---|
| **Cihaz profili (seçilen):** ayarlarda `CIHAZ=pi3|pi5`; kur.sh modeli algılayıp yazar; video/durum/kurulum eşikleri profile göre | Kod tek; ileride `main`'e birleştirilebilir; testler iki profili de kapsar | Biraz daha fazla dallanma |
| Dalda sabit değerleri doğrudan değiştirmek | En az iş | Dal kalıcı olarak ayrışır, düzeltmeler iki yerde yapılır |
| Jellyfin yerine hafif video sayfası | Pi 3'te çok hızlı | Yeni parça, arayüz farklılaşır — kullanıcı Jellyfin'i seçti |

## Kararlaştırılan yapı
- `kutu/ayarlar.py`: `CIHAZ` anahtarı (`pi3`|`pi5`), bu dalda varsayılan `pi3`; `profil(a)` eşikleri döndürür (doğrudan oynatma sınırı, bit hızı sınırı, kodlayıcı, hedef bit hızı, USB/adaptör kontrolleri).
- `kutu/video.py`: `Inceleme`'ye bit hızı; `karar`/`ffmpeg_komutu` profile göre; kodlayıcı ayarı (test ortamında yazılım kodlayıcı); kodlayıcı başarısız olursa yazılım kodlayıcıya (`libx264 -preset ultrafast`) bir kez düşme; video.json'a `uzun_suren` (yazılımla çözülen kaynak işleniyorsa).
- `kutu/durum.py`: pi3'te USB hızı uyarısı yalnız < 480 Mbps'de, adaptör 5 A kontrolü yok (düşük voltaj uyarısı aynen).
- `www/ana.js`: `uzun_suren` ise "(uzun sürebilir)".
- `kur.sh`: model algılama → `CIHAZ`; Pi 3B'de bant zorunlu `bg`/kanal 6 (soru sorulmaz); zram (yoksa `systemd-zram-generator`, zstd, RAM kadar); Pi 5 uyarı metni profile göre.
- `config/icerik.conf`: `wikipedia_en_all_maxi` → `wikipedia_en_all_nopic`.
- Belgeler: README, kullanim.md, pi-kontrol-listesi.md (v4l2m2m kodlayıcı, zram, düşük voltaj kontrolleri), tasarım belgesine §11.

## Kurucuya bırakılanlar
- `h264_v4l2m2m` parametreleri (bit hızı, `-num_capture_buffers` vb.), zram paket/ayar ayrıntısı, profil eşiklerinin kod düzeni.
