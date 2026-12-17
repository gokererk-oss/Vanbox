#!/usr/bin/env bash
# VanBox ana kurulum betiği: sudo ./kur.sh
#
# Önce: Pi'yi Ethernet kablosuyla modeme bağlayın, SSH ile kablolu adresinden
# bağlanın ve SSD'yi hazırlayın (sudo ./ssd-hazirla.sh /dev/sdX).
# Her adım tekrar çalıştırılabilir. Yeniden kurulumda boş bırakılan şifreler
# değiştirilmez; Wi-Fi adı ve bandı /etc/aile-kutusu/ayarlar.conf dosyasından okunur.
# Cihaz modeli her çalıştırmada algılanıp CIHAZ olarak yazılır (pi3 ya da pi5).
# Pi 3B'de Wi-Fi her zaman 2.4 GHz (kanal 6) ve bellek için zram kullanılır.
set -Eeuo pipefail

DEPO=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# Test kancası: dosya hedeflerinin öneki (varsayılan: gerçek kök).
K=${KUR_KOK:-}
K=${K%/}

KOK=/srv/kutu
KURULUM=/opt/aile-kutusu
AYAR_DIZINI=/etc/aile-kutusu
AYAR_DOSYASI=$AYAR_DIZINI/ayarlar.conf
BAGLANTI=AileKutusu
EV_BAGLANTI=EvWiFi
HOTSPOT_IP=10.42.0.1
ULKE=TR
BIRIMLER=(kiwix.service kutu-durum.service kutu-durum.timer kutu-video.service kutu-video.timer)

ADIM="Başlangıç"
WIFI_ADI=VanBox
WIFI_BANT=a
CIHAZ=pi3
WIFI_SIFRE=
SAMBA_SIFRE=
JF_YONETICI=
JF_SIFRE=
AILE=

# --- yardımcılar -------------------------------------------------------------

adim() {
  ADIM=$1
  printf '\n==> %s\n' "$1"
}

bilgi() {
  printf '    %s\n' "$*"
}

uyari() {
  printf 'UYARI: %s\n' "$*" >&2
}

hata() {
  printf 'HATA: %s\n' "$*" >&2
  exit 1
}

# Beklenmeyen hata: komut metni genişletilmeden yazılır (şifreler görünmez).
hata_yakala() {
  printf 'HATA: "%s" adımında bir komut başarısız oldu (satır %s, çıkış kodu %s): %s\n' \
    "$ADIM" "$2" "$1" "$3" >&2
  printf 'Sorunu giderip "sudo ./kur.sh" ile yeniden çalıştırabilirsiniz; tamamlanan adımlar zarar görmez.\n' >&2
  exit "$1"
}
trap 'hata_yakala "$?" "$LINENO" "$BASH_COMMAND"' ERR

# Değeri shlex ile aynı anlamda okunacak biçimde tek tırnaklar.
tirnakla() {
  local s=${1//\'/\'\\\'\'}
  printf "'%s'" "$s"
}

# sor <soru> <değişken>: tek satır yanıt okur.
sor() {
  read -r -p "$1" "$2" || hata "Yanıt okunamadı (girdi kapandı)."
}

# sifre_sor <soru> <değişken> <en az uzunluk> <boş olabilir: evet|hayir> [wifi]
# Şifre ekrana yazılmaz ve iki kez sorulur.
sifre_sor() {
  local soru=$1 hedef=$2 en_az=$3 bos_olur=$4 kural=${5:-} s1 s2
  while true; do
    IFS= read -r -s -p "$soru: " s1 || hata "Yanıt okunamadı (girdi kapandı)."
    echo
    if [ -z "$s1" ]; then
      if [ "$bos_olur" = evet ]; then
        printf -v "$hedef" '%s' ""
        return 0
      fi
      echo "Boş bırakılamaz."
      continue
    fi
    if [ "${#s1}" -lt "$en_az" ]; then
      echo "En az $en_az karakter olmalı."
      continue
    fi
    if [ "$kural" = wifi ]; then
      if [ "${#s1}" -gt 63 ]; then
        echo "En fazla 63 karakter olabilir."
        continue
      fi
      if printf '%s' "$s1" | LC_ALL=C grep -q '[^ -~]'; then
        echo "Wi-Fi şifresinde Türkçe harf (ç, ğ, ı, ö, ş, ü) ve özel işaret kullanmayın; İngilizce harf, rakam ve noktalama kullanın."
        continue
      fi
    fi
    IFS= read -r -s -p "Aynı şifreyi tekrar yazın: " s2 || hata "Yanıt okunamadı (girdi kapandı)."
    echo
    if [ "$s1" != "$s2" ]; then
      echo "Şifreler aynı değil, yeniden deneyin."
      continue
    fi
    printf -v "$hedef" '%s' "$s1"
    return 0
  done
}

# dogrula <hata iletisi> <komut...>: yapılandırma denetimi; başarısızsa çıktıyı gösterip durur.
dogrula() {
  local ileti=$1 cikti
  shift
  if ! cikti=$("$@" 2>&1); then
    printf '%s\n' "$cikti" >&2
    hata "$ileti"
  fi
}

# koy <depodaki kaynak> <hedef> : dosyayı 0644 izniyle yerine koyar.
koy() {
  install -D -m 0644 "$DEPO/$1" "$K$2"
}

ssid_gecerli() {
  local bayt
  bayt=$(printf '%s' "$1" | LC_ALL=C wc -c)
  [ "$bayt" -ge 1 ] && [ "$bayt" -le 32 ]
}

bant_adi() {
  case $1 in
    bg) echo "2.4 GHz, kanal 6" ;;
    *) echo "5 GHz, kanal 36" ;;
  esac
}

wifi_uuidleri() {
  nmcli -t -f UUID,TYPE connection show | awk -F: '$2 == "802-11-wireless" { print $1 }'
}

# Adı $1 olan Wi-Fi bağlantılarının UUID'leri.
adli_uuidler() {
  local liste uuid
  liste=$(wifi_uuidleri) || liste=
  while read -r uuid; do
    [ -n "$uuid" ] || continue
    if [ "$(nmcli -g connection.id connection show "$uuid")" = "$1" ]; then
      printf '%s\n' "$uuid"
    fi
  done <<< "$liste"
}

# Bu SSH oturumunun Pi tarafındaki (sunucu) adresi: SSH_CONNECTION'ın 3. alanı.
# sudo ortamı temizlediğinden gerekirse üst süreçlerin ortamından okunur.
# Test kancaları: KUR_PROC (/proc yerine), KUR_TEST_PID (başlangıç süreci).
ssh_sunucu_ip() {
  local proc=${KUR_PROC:-/proc} pid=${KUR_TEST_PID:-$$} baglanti=${SSH_CONNECTION:-} satir
  local _istemci _iport sunucu _sport
  while [ -z "$baglanti" ] && [ "${pid:-0}" -gt 1 ]; do
    satir=$(tr '\0' '\n' 2>/dev/null < "$proc/$pid/environ" | grep -m1 '^SSH_CONNECTION=') || satir=
    baglanti=${satir#SSH_CONNECTION=}
    pid=$(awk '/^PPid:/ { print $2 }' "$proc/$pid/status" 2>/dev/null) || pid=0
  done
  [ -n "$baglanti" ] || return 0
  read -r _istemci _iport sunucu _sport <<< "$baglanti"
  sunucu=${sunucu#::ffff:}
  printf '%s\n' "${sunucu%%%*}"
}

# $1 adresi wlan0'a ait mi?
wlan0_adresi_mi() {
  local adres
  while read -r _ _ _ adres _; do
    [ "${adres%/*}" = "$1" ] && return 0
  done < <(ip -o addr show dev wlan0 2>/dev/null || true)
  return 1
}

internet_var() {
  if command -v curl >/dev/null 2>&1; then
    curl -sS -m 15 -o /dev/null https://deb.debian.org/ 2>/dev/null
  else
    getent hosts deb.debian.org >/dev/null
  fi
}

# --- adımlar -----------------------------------------------------------------

kontrol() {
  adim "Ön kontroller"
  if [ "${KUR_TEST_EUID:-$EUID}" -ne 0 ]; then
    hata "Bu betik root yetkisi ister; sudo ile çalıştırın: sudo ./kur.sh"
  fi
  if [ ! -d "$DEPO/sistem" ] || [ ! -d "$DEPO/kutu" ]; then
    hata "Proje dosyaları eksik ($DEPO). kur.sh'yi proje klasörünün içinden çalıştırın."
  fi

  # Jellyfin yalnız 64 bit (arm64) sistemde çalışır.
  local mimari
  mimari=$(dpkg --print-architecture 2>/dev/null) || mimari=
  if [ "$mimari" != arm64 ]; then
    hata "Bu sistem 64 bit değil (mimari: ${mimari:-bilinmiyor}). Jellyfin yalnız 64 bit sistemde çalışır. Raspberry Pi Imager ile SD karta Raspberry Pi OS Lite (64-bit) yazıp kurulumu baştan yapın."
  fi

  # İstemci tarafı yönlendirme yanıltabilir (Wi-Fi ve Ethernet aynı ağdaysa);
  # belirleyici olan, SSH'nin Pi'nin hangi adresine bağlandığıdır.
  local sunucu
  sunucu=$(ssh_sunucu_ip)
  if [ -n "$sunucu" ]; then
    if wlan0_adresi_mi "$sunucu"; then
      hata "Bu SSH bağlantısı Wi-Fi (wlan0) üzerinden geliyor. Kurulum Wi-Fi'yi yayın moduna geçirince bağlantınız kopar. Pi'yi Ethernet kablosuyla modeme bağlayın, SSH ile kablolu adresinden yeniden bağlanın ve kur.sh'yi tekrar çalıştırın."
    fi
  fi

  if ! mountpoint -q "$K$KOK"; then
    hata "SSD $KOK altına bağlı değil. Önce SSD'yi hazırlayın: sudo ./ssd-hazirla.sh /dev/sdX (diskin adını görmek için: lsblk). SSD hazırlandıysa ama bağlı değilse: sudo mount $KOK"
  fi
  bilgi "SSD bağlı: $KOK"

  if ! internet_var; then
    hata "İnternet bağlantısı yok. Pi'yi Ethernet kablosuyla modeme bağlayıp yeniden deneyin."
  fi
  bilgi "İnternet bağlantısı var."

  cihaz_algila
}

# Modeli okuyup CIHAZ'ı belirler (pi3 ya da pi5). Bu dal Pi 3B içindir.
# Test kancası: KUR_MODEL (tanımlıysa dosya yerine bu metin kullanılır).
cihaz_algila() {
  local model=
  if [ -n "${KUR_MODEL+x}" ]; then
    model=$KUR_MODEL
  elif [ -r "$K/proc/device-tree/model" ]; then
    # Dosya NUL baytıyla biter.
    model=$(tr -d '\0' < "$K/proc/device-tree/model")
  fi
  case $model in
    *"Raspberry Pi 3 Model B Plus"*)
      CIHAZ=pi3
      uyari "Bu cihaz Raspberry Pi 3B+ ($model). Bu sürüm Pi 3B için hazırlandı; Pi 3B ayarlarıyla kurulacak ve 5 GHz kullanılmayacak (Wi-Fi 2.4 GHz)."
      ;;
    *"Raspberry Pi 3 Model B"*)
      CIHAZ=pi3
      bilgi "Cihaz: $model (Pi 3B ayarları: Wi-Fi 2.4 GHz, videolar 720p)"
      ;;
    *"Raspberry Pi 5"*)
      CIHAZ=pi5
      bilgi "Cihaz: $model (Pi 5 ayarları)"
      bilgi "Not: Pi 5'in asıl sürümü main dalındadır; bu dal da Pi 5'te CIHAZ=pi5 ayarlarıyla çalışır."
      ;;
    *)
      CIHAZ=pi3
      uyari "Cihaz tanınmadı (${model:-bilinmiyor}). Bu sürüm Raspberry Pi 3B için; kurulum Pi 3B ayarlarıyla (CIHAZ=pi3) sürecek."
      ;;
  esac
}

# Samba'da 'kutu' kullanıcısı var mı? (İlk kurulumda samba henüz kurulu değildir.)
samba_kullanicisi_var() {
  local adlar
  command -v pdbedit >/dev/null 2>&1 || return 1
  adlar=$(pdbedit -L 2>/dev/null | cut -d: -f1) || return 1
  grep -qx kutu <<< "$adlar"
}

sorular() {
  adim "Sorular"
  local f=$K$AYAR_DOSYASI degerler cevap
  if [ -f "$f" ]; then
    # Python tarafıyla (kutu.ayarlar) aynı okuyucu kullanılır. CIHAZ okunmaz:
    # yukarıda yeniden algılandı ve üzerine yazılacak (eski ya da geçersiz değer engel olmasın).
    degerler=$(PYTHONPATH="$DEPO" python3 -c '
import sys, tempfile
from kutu.ayarlar import yukle
with open(sys.argv[1], encoding="utf-8") as g:
    satirlar = [s for s in g if s.partition("=")[0].strip() != "CIHAZ"]
with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".conf") as t:
    t.writelines(satirlar)
    t.flush()
    a = yukle(t.name)
print(a.wifi_adi)
print(a.wifi_bant)
' "$f")
    WIFI_ADI=${degerler%%$'\n'*}
    WIFI_BANT=${degerler##*$'\n'}
    if [ "$CIHAZ" = pi3 ] && [ "$WIFI_BANT" != bg ]; then
      uyari "Pi 3B yalnız 2.4 GHz yayınlar: $AYAR_DOSYASI içindeki WIFI_BANT='$WIFI_BANT' yerine 'bg' (2.4 GHz, kanal 6) kullanılacak."
      WIFI_BANT='bg'
    fi
    bilgi "Wi-Fi adı ve bandı $AYAR_DOSYASI dosyasından alındı: $WIFI_ADI ($(bant_adi "$WIFI_BANT"))"
    bilgi "(Değiştirmek için o dosyayı düzenleyip kur.sh'yi yeniden çalıştırın.)"
  else
    while true; do
      sor "Wi-Fi ağının adı [VanBox]: " cevap
      cevap=${cevap:-VanBox}
      if ssid_gecerli "$cevap"; then
        WIFI_ADI=$cevap
        break
      fi
      echo "Ad en fazla 32 bayt olabilir (Türkçe harfler 2 bayt sayılır)."
    done
    if [ "$CIHAZ" = pi3 ]; then
      WIFI_BANT='bg'
      bilgi "Wi-Fi bandı: $(bant_adi bg) (Pi 3B yalnız 2.4 GHz yayınlar)."
    else
      while true; do
        sor "Wi-Fi bandı: 5 GHz için a, yalnız eski cihazlar varsa 2.4 GHz için bg [a]: " cevap
        cevap=${cevap:-a}
        case $cevap in
          a|bg) WIFI_BANT=$cevap; break ;;
          *) echo "Lütfen a ya da bg yazın." ;;
        esac
      done
    fi
  fi
  case $WIFI_BANT in
    a|bg) ;;
    *) hata "$AYAR_DOSYASI: WIFI_BANT a ya da bg olmalı (bulunan: $WIFI_BANT)." ;;
  esac
  ssid_gecerli "$WIFI_ADI" || hata "$AYAR_DOSYASI: WIFI_ADI 1-32 bayt olmalı."

  if [ -n "$(adli_uuidler "$BAGLANTI")" ]; then
    sifre_sor "Wi-Fi şifresi (en az 8 karakter; boş bırakırsanız mevcut şifre korunur)" WIFI_SIFRE 8 evet wifi
  else
    sifre_sor "Wi-Fi şifresi (en az 8 karakter)" WIFI_SIFRE 8 hayir wifi
  fi
  if samba_kullanicisi_var; then
    sifre_sor "Ağ klasörleri (Samba) şifresi, kullanıcı adı 'kutu' (boş: değiştirme)" SAMBA_SIFRE 1 evet
  else
    sifre_sor "Ağ klasörleri (Samba) şifresi, kullanıcı adı 'kutu'" SAMBA_SIFRE 1 hayir
  fi
  if [ -f "$K$AYAR_DIZINI/jellyfin.key" ]; then
    sor "Jellyfin yönetici kullanıcı adı (boş: Jellyfin ayarlarını atla): " JF_YONETICI
  else
    # İlk kurulum: Jellyfin ayarlanmadan profiller ve kütüphaneler oluşmaz.
    while true; do
      sor "Jellyfin yönetici kullanıcı adı: " JF_YONETICI
      [ -n "$JF_YONETICI" ] && break
      echo "Boş bırakılamaz."
    done
  fi
  if [ -n "$JF_YONETICI" ]; then
    sifre_sor "Jellyfin yönetici şifresi" JF_SIFRE 1 hayir
    sor "Aile üyelerinin adları, virgülle (ör. Ayşe, Ali; boş: yalnız Misafir): " AILE
  fi
}

jellyfin_deposu() {
  local kod gecici
  # shellcheck source=/dev/null
  kod=$(. "$K/etc/os-release" && printf '%s' "${VERSION_CODENAME:-}")
  [ -n "$kod" ] || hata "/etc/os-release içinde VERSION_CODENAME bulunamadı."
  install -d -m 0755 "$K/etc/apt/keyrings" "$K/etc/apt/sources.list.d"
  gecici=$(mktemp)
  curl -fsSL https://repo.jellyfin.org/jellyfin_team.gpg.key | gpg --batch --yes --dearmor -o "$gecici"
  install -m 0644 "$gecici" "$K/etc/apt/keyrings/jellyfin.gpg"
  rm -f "$gecici"
  printf 'deb [arch=arm64 signed-by=/etc/apt/keyrings/jellyfin.gpg] https://repo.jellyfin.org/debian %s main\n' \
    "$kod" > "$K/etc/apt/sources.list.d/jellyfin.list"
}

paketler() {
  adim "Paketler kuruluyor (internet hızına göre birkaç dakika sürebilir)"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  local ek=()
  # Pi 3B (1 GB RAM): zram takası yoksa üreticisi kurulur (Raspberry Pi OS'in
  # yeni sürümleri zram'ı kendisi açar; o zaman dokunulmaz).
  if [ "$CIHAZ" = pi3 ] && ! zram_var; then
    ek=(systemd-zram-generator)
  fi
  # gpg: depo anahtarı için; dnsmasq-base: NetworkManager paylaşımlı mod (DHCP/DNS) için;
  # tmux: sonraki bakım/kurulumların SSH kopmasından etkilenmemesi için.
  apt-get install -y nginx kiwix-tools samba ffmpeg smartmontools curl python3 gpg dnsmasq-base tmux "${ek[@]}"
}

# Jellyfin paketi kurulurken servis de başlar; Pi 3B'de zram ondan önce açılır.
jellyfin_paketi() {
  adim "Jellyfin paketi kuruluyor"
  jellyfin_deposu
  apt-get update
  apt-get install -y jellyfin
}

# Etkin bir zram takası var mı? (grep -q yerine: pipefail ile SIGPIPE yanıltmasın.)
zram_var() {
  local cikti
  cikti=$(swapon --show --noheadings 2>/dev/null) || cikti=
  [[ $cikti == *zram* ]]
}

# Pi 3B: RAM kadar zstd sıkıştırmalı zram takası. Başarısızlık kurulumu durdurmaz.
zram() {
  [ "$CIHAZ" = pi3 ] || return 0
  adim "Bellek sıkıştırma (zram)"
  if zram_var; then
    bilgi "zram takası zaten etkin: atlandı."
    return 0
  fi
  if ! koy sistem/zram/zram-generator.conf /etc/systemd/zram-generator.conf \
    || ! systemctl daemon-reload \
    || ! systemctl start systemd-zram-setup@zram0.service; then
    uyari "zram başlatılamadı; kurulum sürüyor (VanBox zram olmadan da çalışır ama bellek daha çabuk dolar). Ayrıntı için: journalctl -u systemd-zram-setup@zram0"
    return 0
  fi
  if zram_var; then
    bilgi "zram etkin (RAM kadar, zstd sıkıştırmalı)."
  else
    uyari "zram ayarlandı ama henüz etkin görünmüyor; Pi yeniden başlatılınca devreye girer."
  fi
}

kullanici() {
  adim "Kullanıcılar ve klasörler"
  local d
  getent group kutu >/dev/null || groupadd --system kutu
  getent passwd kutu >/dev/null ||
    useradd --system --gid kutu --home-dir /nonexistent --no-create-home --shell /usr/sbin/nologin kutu
  usermod -aG video kutu
  usermod -aG kutu jellyfin
  if [ -n "$SAMBA_SIFRE" ]; then
    printf '%s\n%s\n' "$SAMBA_SIFRE" "$SAMBA_SIFRE" | smbpasswd -s -a kutu >/dev/null
    bilgi "Samba şifresi ayarlandı (kullanıcı: kutu)."
  else
    bilgi "Samba şifresi verilmedi: atlandı (mevcut şifre korunur; sonradan: sudo smbpasswd -a kutu)."
  fi

  # Video hazırlayıcı (kutu) /srv/kutu/.video-durum.json yazar; yapışkan bit:
  # kutu grubu kökteki başkasına ait klasörleri silemez.
  chown root:kutu "$K$KOK"
  chmod 1775 "$K$KOK"
  mkdir -p "$K$KOK/zim"
  for d in filmler diziler rehberler; do
    mkdir -p "$K$KOK/$d"
    chown kutu:kutu "$K$KOK/$d"
    chmod 2775 "$K$KOK/$d"
  done
  # Çevrimdışı harita: harita-indir.sh (root) yazar, nginx okur.
  mkdir -p "$K$KOK/harita"
  chown root:kutu "$K$KOK/harita"
  chmod 0755 "$K$KOK/harita"
  # Jellyfin verisi SD kart yerine SSD'de.
  mkdir -p "$K$KOK/jellyfin/veri" "$K$KOK/jellyfin/onbellek" "$K$KOK/jellyfin/gunluk"
  chown jellyfin:jellyfin "$K$KOK/jellyfin" "$K$KOK/jellyfin/veri" "$K$KOK/jellyfin/onbellek" \
    "$K$KOK/jellyfin/gunluk"
}

ayarlari_yaz() {
  local f=$K$AYAR_DOSYASI gecici
  install -d -m 0755 "$K$AYAR_DIZINI"
  gecici=$(mktemp "$f.XXXXXX")
  if [ -f "$f" ]; then
    # Kullanıcının eklediği diğer ayarlar korunur.
    grep -vE '^[[:space:]]*(KOK|WIFI_ADI|WIFI_BANT|CIHAZ)[[:space:]]*=' "$f" > "$gecici" || true
  else
    printf '# VanBox ayarları. Değiştirdikten sonra: sudo ./kur.sh\n' > "$gecici"
  fi
  {
    printf 'KOK=%s\n' "$(tirnakla "$KOK")"
    printf 'WIFI_ADI=%s\n' "$(tirnakla "$WIFI_ADI")"
    printf 'WIFI_BANT=%s\n' "$(tirnakla "$WIFI_BANT")"
    printf 'CIHAZ=%s\n' "$(tirnakla "$CIHAZ")"
  } >> "$gecici"
  chmod 0644 "$gecici"
  mv -f "$gecici" "$f"
}

dosyalar() {
  adim "Program dosyaları"
  local hedef=$K$KURULUM d kutuphane=$K$KOK/zim/library.xml
  install -d -m 0755 "$hedef"
  for d in kutu www config; do
    if command -v rsync >/dev/null 2>&1; then
      rsync -a --delete --exclude __pycache__ "$DEPO/$d/" "$hedef/$d/"
    else
      rm -rf "${hedef:?}/$d"
      cp -a "$DEPO/$d" "$hedef/$d"
    fi
  done
  find "$hedef" -name __pycache__ -type d -prune -exec rm -rf {} +
  chown -R root:root "$hedef"
  chmod -R u+rwX,go+rX,go-w "$hedef"
  bilgi "$KURULUM güncellendi."

  koy sistem/tmpfiles/aile-kutusu.conf /etc/tmpfiles.d/aile-kutusu.conf
  systemd-tmpfiles --create /etc/tmpfiles.d/aile-kutusu.conf

  ayarlari_yaz
  bilgi "$AYAR_DOSYASI yazıldı."

  if [ ! -s "$kutuphane" ]; then
    mkdir -p "$K$KOK/zim"
    printf '%s\n' '<library version="20110515"></library>' > "$kutuphane"
    chmod 0644 "$kutuphane"
  fi
}

wifi() {
  adim "Wi-Fi yayını: $WIFI_ADI"
  local kanal=36 liste uuid ad arayuz oto ak=()
  if [ "$WIFI_BANT" = bg ]; then
    kanal=6
  fi

  if command -v raspi-config >/dev/null 2>&1; then
    raspi-config nonint do_wifi_country "$ULKE"
  else
    uyari "raspi-config bulunamadı; Wi-Fi ülke kodu ($ULKE) ayarlanamadı."
  fi
  nmcli radio wifi on

  # wlan0'ı kapabilecek diğer Wi-Fi profilleri (ör. Imager'ın "preconfigured")
  # silinmez, yalnızca kendiliğinden bağlanmaları kapatılır.
  liste=$(wifi_uuidleri)
  while read -r uuid; do
    [ -n "$uuid" ] || continue
    ad=$(nmcli -g connection.id connection show "$uuid")
    if [ "$ad" = "$BAGLANTI" ]; then
      ak+=("$uuid")
      continue
    fi
    arayuz=$(nmcli -g connection.interface-name connection show "$uuid")
    case $arayuz in
      ""|wlan0) ;;
      *) continue ;;
    esac
    oto=$(nmcli -g connection.autoconnect connection show "$uuid")
    if [ "$oto" != no ]; then
      nmcli connection modify "$uuid" connection.autoconnect no
      bilgi "Wi-Fi profili '$ad' artık kendiliğinden bağlanmayacak (silinmedi)."
    fi
  done <<< "$liste"

  koy sistem/dnsmasq/kutu.conf /etc/NetworkManager/dnsmasq-shared.d/kutu.conf

  if [ -n "$WIFI_SIFRE" ]; then
    for uuid in "${ak[@]}"; do
      nmcli connection delete "$uuid" >/dev/null
    done
    # proto/pairwise/group: yalnız WPA2 (CCMP); pmf disable: Pi'nin Wi-Fi sürücüsüyle
    # bazı telefonların bağlanamaması sorununa karşı.
    nmcli connection add type wifi ifname wlan0 con-name "$BAGLANTI" ssid "$WIFI_ADI" mode ap \
      802-11-wireless.band "$WIFI_BANT" 802-11-wireless.channel "$kanal" \
      ipv4.method shared ipv4.addresses "$HOTSPOT_IP/24" ipv6.method disabled \
      wifi-sec.key-mgmt wpa-psk wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp \
      wifi-sec.pmf disable wifi-sec.psk "$WIFI_SIFRE" autoconnect yes >/dev/null
    bilgi "$BAGLANTI bağlantısı oluşturuldu."
  elif [ "${#ak[@]}" -gt 0 ]; then
    # Şifre verilmedi: kayıtlı şifre korunur, diğer ayarlar güncellenir.
    for uuid in "${ak[@]:1}"; do
      nmcli connection delete "$uuid" >/dev/null
    done
    nmcli connection modify "${ak[0]}" connection.interface-name wlan0 \
      802-11-wireless.ssid "$WIFI_ADI" 802-11-wireless.mode ap \
      802-11-wireless.band "$WIFI_BANT" 802-11-wireless.channel "$kanal" \
      ipv4.method shared ipv4.addresses "$HOTSPOT_IP/24" ipv6.method disabled \
      connection.autoconnect yes
    bilgi "$BAGLANTI bağlantısı güncellendi (şifre değişmedi)."
  else
    hata "Wi-Fi şifresi verilmedi ve kayıtlı bir $BAGLANTI bağlantısı yok."
  fi

  if ! nmcli connection up "$BAGLANTI" >/dev/null; then
    if [ "$CIHAZ" = pi3 ]; then
      hata "Wi-Fi yayını başlatılamadı (2.4 GHz, kanal 6). Pi'yi yeniden başlatıp kur.sh'yi tekrar çalıştırın; ayrıntı için: journalctl -u NetworkManager"
    fi
    hata "Wi-Fi yayını başlatılamadı. 2.4 GHz denemek için $AYAR_DOSYASI içinde WIFI_BANT='bg' yapıp kur.sh'yi yeniden çalıştırın."
  fi
  bilgi "Wi-Fi yayında: $WIFI_ADI ($(bant_adi "$WIFI_BANT")), adres $HOTSPOT_IP"
}

servisler() {
  adim "Servisler (web sayfası, Vikipedi, ağ klasörleri, zamanlayıcılar)"
  local b smb=$K/etc/samba/smb.conf

  koy sistem/nginx/aile-kutusu.conf /etc/nginx/sites-available/aile-kutusu
  mkdir -p "$K/etc/nginx/sites-enabled"
  ln -sfn /etc/nginx/sites-available/aile-kutusu "$K/etc/nginx/sites-enabled/aile-kutusu"
  rm -f "$K/etc/nginx/sites-enabled/default"

  koy sistem/samba/aile-kutusu.conf /etc/samba/aile-kutusu.conf
  if ! grep -qE '^[[:space:]]*include[[:space:]]*=[[:space:]]*/etc/samba/aile-kutusu\.conf[[:space:]]*$' "$smb" 2>/dev/null; then
    printf '\n# Aile Kutusu paylaşımları (kur.sh)\ninclude = /etc/samba/aile-kutusu.conf\n' >> "$smb"
  fi

  koy sistem/journald/kutu.conf /etc/systemd/journald.conf.d/kutu.conf
  for b in "${BIRIMLER[@]}"; do
    koy "sistem/systemd/$b" "/etc/systemd/system/$b"
  done
  koy sistem/systemd/jellyfin.service.d/kutu.conf /etc/systemd/system/jellyfin.service.d/kutu.conf
  koy sistem/jellyfin/jellyfin.env "$AYAR_DIZINI/jellyfin.env"

  dogrula "nginx yapılandırması geçersiz (yukarıdaki iletiye bakın)." nginx -t
  dogrula "Samba yapılandırması geçersiz (yukarıdaki iletiye bakın)." testparm -s

  systemctl daemon-reload
  systemctl enable --now nginx smbd kiwix kutu-video.timer kutu-durum.timer
  # Yeniden kurulumda değişen yapılandırmalar devreye girsin.
  systemctl reload-or-restart nginx
  systemctl restart smbd
  systemctl restart kiwix
  systemctl restart systemd-journald
  bilgi "nginx, Samba, Kiwix ve zamanlayıcılar çalışıyor."
}

jellyfin() {
  adim "Jellyfin (filmler, diziler ve rehberler)"
  local rc=0 anahtar=$K$AYAR_DIZINI/jellyfin.key bekleme=120
  # Pi 3B'de Jellyfin'in ilk açılışı birkaç dakika sürebilir.
  [ "$CIHAZ" = pi3 ] && bekleme=600
  # Ortam dosyası (veri/önbellek/günlük SSD'de) ve klasörler önceki adımlarda hazırlandı.
  systemctl daemon-reload
  systemctl enable jellyfin
  systemctl restart jellyfin
  if [ -n "$JF_YONETICI" ]; then
    JELLYFIN_SIFRE="$JF_SIFRE" PYTHONPATH="$KURULUM" \
      python3 -m kutu.jellyfin kur --yonetici "$JF_YONETICI" --aile "$AILE" --bekleme "$bekleme" || rc=$?
    case $rc in
      0) ;;
      10)
        bilgi "Jellyfin yeniden başlatılıyor (temel adres /jellyfin)..."
        systemctl restart jellyfin
        ;;
      *)
        hata "Jellyfin ayarlanamadı (çıkış kodu $rc). Daha önce kurulduysa aynı yönetici adı ve şifresini girin; ayrıntı için: journalctl -u jellyfin"
        ;;
    esac
  else
    bilgi "Jellyfin yönetici adı verilmedi: Jellyfin ayarları atlandı (mevcut ayarlar korunur)."
  fi
  # Video hazırlayıcı (kutu grubu) kütüphane yenilemek için anahtarı okuyabilsin.
  if [ -f "$anahtar" ]; then
    chown root:kutu "$anahtar"
    chmod 0640 "$anahtar"
  fi
}

usb_wifi() {
  adim "USB Wi-Fi ile ev Wi-Fi'si (isteğe bağlı)"
  local cevap ssid sifre uuid sifre_arg=()
  if [ ! -e "$K/sys/class/net/wlan1" ]; then
    bilgi "İkinci Wi-Fi aygıtı (wlan1) takılı değil: atlandı."
    return 0
  fi
  sor "USB Wi-Fi bulundu. Ev Wi-Fi'sine bağlanmak ister misiniz? (e/h) [h]: " cevap
  case $cevap in
    e|E|evet|Evet|EVET) ;;
    *) bilgi "Atlandı."; return 0 ;;
  esac
  sor "Ev Wi-Fi'sinin adı: " ssid
  if [ -z "$ssid" ]; then
    bilgi "Ad verilmedi: atlandı."
    return 0
  fi
  IFS= read -r -s -p "Ev Wi-Fi'sinin şifresi (şifresizse boş): " sifre || hata "Yanıt okunamadı (girdi kapandı)."
  echo
  if [ -n "$sifre" ]; then
    sifre_arg=(password "$sifre")
  fi
  # Önceki başarısız denemelerden kalan geçici profiller temizlenir.
  ev_profillerini_sil "$EV_BAGLANTI-yeni"
  # Yeni bağlantı geçici adla kurulur; eski çalışan profil ancak başarıdan sonra silinir.
  if nmcli dev wifi connect "$ssid" "${sifre_arg[@]}" ifname wlan1 name "$EV_BAGLANTI-yeni" >/dev/null; then
    ev_profillerini_sil "$EV_BAGLANTI"
    uuid=$(adli_uuidler "$EV_BAGLANTI-yeni" | head -n1)
    # wlan1'e bağlanır; böylece kur.sh yeniden çalışınca wlan0 için kapatılmaz.
    nmcli connection modify "$uuid" connection.id "$EV_BAGLANTI" connection.interface-name wlan1
    bilgi "wlan1 ev Wi-Fi'sine bağlandı: $ssid"
  else
    ev_profillerini_sil "$EV_BAGLANTI-yeni"
    uyari "Ev Wi-Fi'sine bağlanılamadı (ad ya da şifre yanlış olabilir); varsa önceki ev Wi-Fi ayarı korundu. Kurulum sürüyor; kur.sh'yi yeniden çalıştırıp tekrar deneyebilirsiniz."
  fi
}

ev_profillerini_sil() {
  local uuid
  while read -r uuid; do
    [ -n "$uuid" ] || continue
    nmcli connection delete "$uuid" >/dev/null
  done <<< "$(adli_uuidler "$1")"
}

son() {
  adim "Bitti"
  bash "$DEPO/durum.sh" || uyari "Durum özeti uyarı verdi ya da alınamadı; yukarıdaki iletilere bakın."
  echo
  echo "VanBox hazır."
  printf '  Wi-Fi ağı:      %s (%s)\n' "$WIFI_ADI" "$(bant_adi "$WIFI_BANT")"
  printf '  Ana sayfa:      http://kutu.lan  (ya da http://%s)\n' "$HOTSPOT_IP"
  printf '  Vikipedi:       http://kutu.lan/wiki/\n'
  printf '  Filmler/diziler/rehberler: http://kutu.lan/jellyfin/\n'
  printf '  Türkiye haritası: http://kutu.lan/harita/\n'
  printf '  Ağ klasörleri:  \\\\%s\\Filmler, \\\\%s\\Diziler ve \\\\%s\\Rehberler (Windows), smb://%s/Filmler (Mac), kullanıcı: kutu\n' \
    "$HOTSPOT_IP" "$HOTSPOT_IP" "$HOTSPOT_IP" "$HOTSPOT_IP"
  if [ "$CIHAZ" = pi3 ]; then
    echo
    echo "Raspberry Pi 3B ayarları:"
    echo "  Wi-Fi: 2.4 GHz, kanal 6 (Pi 3B 5 GHz yayınlamaz)."
    echo "  Videolar 720p'ye hazırlanır: uygun olmayan dosyalar arka planda dönüştürülür."
  fi
  echo
  echo "Sıradaki adım: Vikipedi arşivlerini indirmek için: sudo ./icerik-indir.sh"
  echo "Ardından çevrimdışı Türkiye haritası için (yaklaşık 1,6 GB): sudo ./harita-indir.sh"
}

baslangic_notu() {
  echo "VanBox kurulumu"
  case ${TERM:-} in
    tmux*|screen*) ;;
    *)
      echo "İpucu: SSH bağlantısı koparsa kurulum yarıda kalmasın diye tmux içinde çalıştırın:"
      echo "  sudo apt-get install -y tmux && tmux"
      echo "  sudo ./kur.sh        (bağlantı koparsa yeniden bağlanıp: tmux attach)"
      ;;
  esac
}

ana() {
  baslangic_notu
  kontrol
  sorular
  paketler
  zram
  jellyfin_paketi
  kullanici
  dosyalar
  wifi
  servisler
  jellyfin
  usb_wifi
  son
}

ana "$@"
