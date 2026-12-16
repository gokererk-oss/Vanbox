#!/usr/bin/env bash
# VanBox SSD hazırlama: sudo ./ssd-hazirla.sh /dev/sda
#
# Verilen diski (tüm disk) GPT + tek ext4 bölüm (etiket KUTU) olarak biçimlendirir,
# /etc/fstab'a UUID ile ekler ve /srv/kutu altına bağlar. Biçimlendirme yalnızca
# kullanıcı EVET yazınca yapılır. Disk zaten KUTU etiketli ext4 ise biçimlendirilmez
# (veriler korunur); bu yüzden tekrar çalıştırmak güvenlidir.
set -Eeuo pipefail

# Test kancası: dosya hedeflerinin öneki (varsayılan: gerçek kök).
K=${KUR_KOK:-}
K=${K%/}
BAGLAMA=/srv/kutu
ETIKET=KUTU
SECENEKLER=defaults,noatime,nofail,x-systemd.device-timeout=10s
KLASORLER=(zim filmler diziler rehberler jellyfin harita)

hata() {
  printf 'HATA: %s\n' "$*" >&2
  exit 1
}
trap 'printf "HATA: beklenmeyen hata (satır %s): %s\n" "$LINENO" "$BASH_COMMAND" >&2; exit 1' ERR

kullanim() {
  echo "Kullanım: sudo $0 <disk>   (ör. sudo $0 /dev/sda)"
  echo
  echo "Takılı diskler:"
  lsblk -d -o NAME,SIZE,TYPE,TRAN,MODEL || true
}

# Bir aygıtın (bölüm, LVM vb.) üzerinde bulunduğu fiziksel diskin adını verir (ör. mmcblk0).
disk_adi() {
  local aygit=$1 ust
  for _ in 1 2 3 4 5; do
    ust=$(lsblk -dno PKNAME "$aygit" 2>/dev/null | head -n1) || ust=
    if [ -z "$ust" ]; then
      break
    fi
    aygit=/dev/$ust
  done
  printf '%s\n' "${aygit##*/}"
}

# Diskte KUTU etiketli ext4 bölüm varsa yolunu yazar.
kutu_bolumu() {
  local disk=$1 ad tur fs etiket
  while read -r ad tur; do
    [ "$tur" = part ] || continue
    fs=$(blkid -c /dev/null -o value -s TYPE "$ad" 2>/dev/null) || fs=
    etiket=$(blkid -c /dev/null -o value -s LABEL "$ad" 2>/dev/null) || etiket=
    if [ "$fs" = ext4 ] && [ "$etiket" = "$ETIKET" ]; then
      printf '%s\n' "$ad"
      return 0
    fi
  done < <(lsblk -nlpo NAME,TYPE "$disk")
}

if [ "${KUR_TEST_EUID:-$EUID}" -ne 0 ]; then
  hata "Bu betik root yetkisi ister; sudo ile çalıştırın: sudo $0 /dev/sdX"
fi
if [ $# -ne 1 ]; then
  kullanim
  exit 1
fi

aygit=$(readlink -f -- "$1")
ad=${aygit##*/}

# 1) Sistem diskine (SD kart: / ve /boot/firmware) asla dokunma.
for yol in / /boot/firmware; do
  kaynak=$(findmnt -n -o SOURCE "$yol" 2>/dev/null) || continue
  kaynak=${kaynak%%\[*}
  [ -n "$kaynak" ] || continue
  if [ "$(disk_adi "$kaynak")" = "$ad" ]; then
    hata "$1 sistem diski ($yol bu diskte). Bu disk biçimlendirilemez; SSD'nin adını 'lsblk' ile kontrol edin."
  fi
done

# 2) Bölüm değil, diskin tamamı verilmeli.
tur=$(lsblk -dno TYPE "$aygit" 2>/dev/null) || hata "Disk bulunamadı: $1 (takılı diskleri görmek için: lsblk)"
if [ "$tur" = part ]; then
  hata "$1 bir bölüm; bölüm değil diskin tamamını verin (ör. /dev/sda, /dev/sda1 değil)."
elif [ "$tur" != disk ]; then
  hata "$1 bir disk değil (tür: ${tur:-bilinmiyor}); SSD'nin adını 'lsblk' ile kontrol edin."
fi

echo "Seçilen disk:"
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,MODEL,MOUNTPOINT "$aygit"
echo

# 3) Zaten hazırsa biçimlendirme; değilse onayla biçimlendir.
bolum=$(kutu_bolumu "$aygit")
if [ -n "$bolum" ]; then
  echo "$bolum zaten '$ETIKET' etiketli ext4: biçimlendirilmeyecek, veriler korunuyor."
  # Salt veri diski: root için ayrılan %5 yer gereksiz (tekrar çalıştırmak zararsız).
  tune2fs -m 0 "$bolum" >/dev/null
else
  bagli=$(lsblk -nrpo MOUNTPOINT "$aygit" | grep -v '^$' || true)
  if [ -n "$bagli" ]; then
    hata "Bu diskin bölümleri şu an bağlı ($bagli). Önce ayırın (sudo umount ...) ve yeniden deneyin."
  fi
  echo "DİKKAT: $aygit üzerindeki TÜM VERİLER SİLİNECEK."
  cevap=
  IFS= read -r -p "Devam etmek için büyük harflerle EVET yazın: " cevap || cevap=
  if [ "$cevap" != EVET ]; then
    echo "İptal edildi (EVET yazılmadı); diske dokunulmadı."
    exit 1
  fi
  echo "Bölümleniyor (GPT, tek bölüm)..."
  printf 'label: gpt\n,,L\n' | sfdisk --wipe always --wipe-partitions always "$aygit"
  udevadm settle || true
  bolum=$(lsblk -nlpo NAME,TYPE "$aygit" | awk '$2 == "part" { print $1; exit }')
  [ -n "$bolum" ] || hata "Bölüm oluşturulamadı: $aygit"
  echo "ext4 dosya sistemi oluşturuluyor ($bolum, etiket $ETIKET)..."
  # -m 0: salt veri diski, root için %5 yer ayrılmaz.
  mkfs.ext4 -F -m 0 -L "$ETIKET" "$bolum"
  udevadm settle || true
fi

uuid=$(blkid -c /dev/null -o value -s UUID "$bolum") || uuid=
[ -n "$uuid" ] || hata "$bolum için UUID okunamadı."

# 4) /etc/fstab: /srv/kutu için tek kayıt (UUID ile, nofail: disk yoksa da açılır).
fstab=$K/etc/fstab
satir="UUID=$uuid $BAGLAMA ext4 $SECENEKLER 0 2"
[ -f "$fstab" ] || : > "$fstab"
if grep -qxF -- "$satir" "$fstab"; then
  echo "/etc/fstab kaydı zaten var."
else
  [ -e "$fstab.aile-kutusu-yedek" ] || cp -p "$fstab" "$fstab.aile-kutusu-yedek"
  gecici=$(mktemp "$fstab.XXXXXX")
  # /srv/kutu için eski (yorum olmayan) kayıtlar çıkarılır, yenisi eklenir.
  awk -v b="$BAGLAMA" '$1 ~ /^#/ || $2 != b' "$fstab" > "$gecici"
  printf '%s\n' "$satir" >> "$gecici"
  cat "$gecici" > "$fstab"
  rm -f "$gecici"
  echo "/etc/fstab güncellendi (yedek: /etc/fstab.aile-kutusu-yedek)."
fi

# 5) Bağla.
systemctl daemon-reload
mkdir -p "$K$BAGLAMA"
if mountpoint -q "$K$BAGLAMA"; then
  bagli_uuid=$(findmnt -n -o UUID --mountpoint "$K$BAGLAMA" 2>/dev/null) || bagli_uuid=
  if [ -n "$bagli_uuid" ] && [ "$bagli_uuid" != "$uuid" ]; then
    hata "$BAGLAMA altında başka bir disk bağlı (UUID $bagli_uuid). Önce ayırın: sudo umount $BAGLAMA"
  fi
else
  mount "$K$BAGLAMA"
fi
mountpoint -q "$K$BAGLAMA" || hata "$BAGLAMA bağlanamadı."

for k in "${KLASORLER[@]}"; do
  mkdir -p "$K$BAGLAMA/$k"
done

echo
echo "SSD hazır: $BAGLAMA ($bolum)."
echo "Sıradaki adım: sudo ./kur.sh"
