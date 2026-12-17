"""kur.sh ve ssd-hazirla.sh testleri.

Gerçek sisteme dokunulmaz: dış komutlar PATH başına konan sahte betiklerle
değiştirilir, dosya hedefleri KUR_KOK önekiyle geçici klasöre yazılır.
"""
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from kutu.ayarlar import yukle

KOK = Path(__file__).resolve().parent.parent
KUR = KOK / "kur.sh"
SSD = KOK / "ssd-hazirla.sh"
ADIMLAR = ["kontrol", "sorular", "paketler", "zram", "jellyfin_paketi", "kullanici",
           "dosyalar", "wifi", "servisler", "jellyfin", "usb_wifi", "son"]

# Tek sahte betik; adına göre davranır. Her çağrı "ad arg..." olarak kaydedilir.
SAHTE = r"""#!/bin/bash
ad=${0##*/}
printf '%s' "$ad" >> "$SAHTE_KAYIT"
printf ' %s' "$@" >> "$SAHTE_KAYIT"
printf '\n' >> "$SAHTE_KAYIT"
son=${*: -1}
D=$SAHTE_DURUM
case $ad in
  findmnt)
    case "$*" in
      *UUID*) [ -f "$D/bagli" ] && [ -n "${SAHTE_BAGLI_UUID:-}" ] || exit 1
              echo "$SAHTE_BAGLI_UUID" ;;
      *SOURCE*)
        case $son in
          /) echo "${SAHTE_KOK_KAYNAK:-/dev/mmcblk0p2}" ;;
          /boot/firmware) echo "${SAHTE_BOOT_KAYNAK:-/dev/mmcblk0p1}" ;;
          *) exit 1 ;;
        esac ;;
    esac ;;
  lsblk)
    n=${son##*/}
    case "$*" in
      *PKNAME*)
        case $n in
          mmcblk*p[0-9]*|nvme*p[0-9]*) echo "${n%p*}" ;;
          sd[a-z][0-9]*) echo "${n%%[0-9]*}" ;;
          *) echo "" ;;
        esac ;;
      *TYPE*NAME*|*NAME*TYPE*) echo "$son disk"; echo "${son}1 part" ;;
      *TYPE*)
        case $n in
          mmcblk[0-9]|sd[a-z]|nvme[0-9]n[0-9]) echo disk ;;
          sd*|mmcblk*|nvme*) echo part ;;
          *) echo "lsblk: $son: not a block device" >&2; exit 32 ;;
        esac ;;
      *MOUNTPOINT*) echo "" ;;
    esac ;;
  blkid)
    case "$*" in
      *TYPE*) v=${SAHTE_FS_TUR:-} ;;
      *LABEL*) v=${SAHTE_ETIKET:-} ;;
      *UUID*) v=1111-2222 ;;
    esac
    [ -n "$v" ] || exit 2
    echo "$v" ;;
  sfdisk) cat > /dev/null ;;
  mount) touch "$D/bagli" ;;
  mountpoint)
    if [ -n "${SAHTE_MOUNTPOINT:-}" ]; then exit "$SAHTE_MOUNTPOINT"; fi
    [ -f "$D/bagli" ] ;;
  ip)
    case "$*" in
      "-o addr show dev wlan0")
        if [ -n "${SAHTE_WLAN0_IP:-}" ]; then
          echo "3: wlan0    inet $SAHTE_WLAN0_IP/24 brd 192.168.1.255 scope global wlan0\\       valid_lft forever"
        fi ;;
    esac ;;
  curl)
    case "$*" in
      *jellyfin_team.gpg.key*) echo "SAHTE ANAHTAR" ;;
      *) exit "${SAHTE_INTERNET:-0}" ;;
    esac ;;
  gpg)
    cat > /dev/null
    while [ $# -gt 0 ]; do
      if [ "$1" = -o ] || [ "$1" = --output ]; then echo anahtar > "$2"; fi
      shift
    done ;;
  getent) [ -f "$D/kullanici-$2-$3" ] || exit 2 ;;
  groupadd|useradd) touch "$D/kullanici-$([ "$ad" = groupadd ] && echo group || echo passwd)-$son" ;;
  smbpasswd) echo "smbpasswd satir=$(wc -l)" >> "$SAHTE_KAYIT"; touch "$D/samba-kutu" ;;
  pdbedit) [ -f "$D/samba-kutu" ] && echo "kutu:999:" ;;
  dpkg) [ "$1" = --print-architecture ] && echo "${SAHTE_MIMARI:-arm64}" ;;
  swapon)
    # Etkin takas alanları: SAHTE_SWAPON ya da kur.sh'nin başlattığı zram.
    [ -n "${SAHTE_SWAPON:-}" ] && printf '%s\n' "$SAHTE_SWAPON"
    [ -f "$D/zram" ] && echo "/dev/zram0 partition 921.6M 0B 100"
    exit 0 ;;
  systemctl)
    if [ "$*" = "start systemd-zram-setup@zram0.service" ]; then
      [ -z "${SAHTE_ZRAM_HATA:-}" ] || exit 1
      touch "$D/zram"
    fi
    if [ "$*" = "restart jellyfin" ]; then
      if [ -f "$KUR_KOK/etc/aile-kutusu/jellyfin.env" ] \
         && [ -d "$KUR_KOK/srv/kutu/jellyfin/veri" ] \
         && [ -d "$KUR_KOK/srv/kutu/jellyfin/onbellek" ] \
         && [ -d "$KUR_KOK/srv/kutu/jellyfin/gunluk" ]; then
        echo "jellyfin-yeniden: env hazir" >> "$SAHTE_KAYIT"
      else
        echo "jellyfin-yeniden: env YOK" >> "$SAHTE_KAYIT"
      fi
    fi ;;
  nmcli)
    NM=$D/nm
    mkdir -p "$NM"
    case "$*" in
      "-t -f UUID,TYPE connection show")
        for f in "$NM"/*; do
          [ -e "$f" ] || continue
          echo "${f##*/}:$(sed -n 3p "$f")"
        done ;;
      "-g connection.id connection show "*) sed -n 1p "$NM/$son" ;;
      "-g connection.interface-name connection show "*) sed -n 2p "$NM/$son" ;;
      "-g connection.autoconnect connection show "*) sed -n 4p "$NM/$son" ;;
      "connection delete "*) rm -f "$NM/$son" ;;
      "connection up "*) [ -z "${SAHTE_WIFI_HATA:-}" ] || exit 1 ;;
      "connection modify "*)
        f=$NM/$3
        shift 3
        while [ $# -ge 2 ]; do
          case $1 in
            connection.id) sed -i "1s/.*/$2/" "$f" ;;
            connection.interface-name) sed -i "2s/.*/$2/" "$f" ;;
            connection.autoconnect) sed -i "4s/.*/$2/" "$f" ;;
          esac
          shift 2
        done ;;
      "connection add "*)
        n=$(ls "$NM" | wc -l)
        printf 'AileKutusu\nwlan0\n802-11-wireless\nyes\n' > "$NM/ak-$n" ;;
      "dev wifi connect "*)
        ad=$son
        n=$(ls "$NM" | wc -l)
        printf '%s\n\n802-11-wireless\nyes\n' "$ad" > "$NM/ev-$n"
        # Başarısız bağlanma: NetworkManager yarım profil bırakabilir.
        if [ -n "${SAHTE_EV_HATA:-}" ]; then exit 4; fi ;;
    esac ;;
  python3)
    case "$1 $2" in
      "-m kutu.jellyfin")
        echo "jellyfin-kur sifre=${JELLYFIN_SIFRE:+var}" >> "$SAHTE_KAYIT"
        mkdir -p "$KUR_KOK/etc/aile-kutusu"
        echo anahtar > "$KUR_KOK/etc/aile-kutusu/jellyfin.key"
        exit "${SAHTE_JF_CIKIS:-0}" ;;
      "-m kutu.durum") echo "Kutu durumu: iyi" ;;
      *) exec "$SAHTE_PYTHON" "$@" ;;
    esac ;;
esac
exit 0
"""

SAHTE_ADLAR = [
    "findmnt", "lsblk", "blkid", "sfdisk", "wipefs", "mkfs.ext4", "udevadm",
    "mount", "mountpoint", "systemctl", "ip", "curl", "gpg", "apt-get",
    "tune2fs", "getent", "groupadd", "useradd", "usermod", "smbpasswd", "chown",
    "systemd-tmpfiles", "raspi-config", "nmcli", "nginx", "testparm", "python3",
    "pdbedit", "swapon", "dpkg",
]
PI3 = "Raspberry Pi 3 Model B Rev 1.2"
PI3_ARTI = "Raspberry Pi 3 Model B Plus Rev 1.3"
PI5 = "Raspberry Pi 5 Model B Rev 1.0"


@pytest.fixture
def sahte(tmp_path):
    """Sahte komutlar + KUR_KOK ile çalıştırma ortamı."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    betik = bin_ / "_sahte"
    betik.write_text(SAHTE)
    betik.chmod(0o755)
    for ad in SAHTE_ADLAR:
        (bin_ / ad).symlink_to(betik)
    durum = tmp_path / "durum"
    durum.mkdir()
    kok = tmp_path / "kok"
    (kok / "etc").mkdir(parents=True)
    (kok / "etc" / "fstab").write_text("proc /proc proc defaults 0 0\n")
    kayit = tmp_path / "kayit.txt"
    kayit.write_text("")
    ortam = {
        "PATH": f"{bin_}:{os.environ['PATH']}",
        "HOME": str(tmp_path),
        "LANG": "C.UTF-8",
        "KUR_TEST_EUID": "0",
        "KUR_KOK": str(kok),
        "SAHTE_KAYIT": str(kayit),
        "SAHTE_DURUM": str(durum),
        "SAHTE_PYTHON": sys.executable,
        # Mevcut testler Pi 5 profiliyle çalışır (main ile aynı davranış).
        "KUR_MODEL": PI5,
    }

    class Ortam:
        pass

    o = Ortam()
    o.ortam, o.kok, o.kayit, o.durum = ortam, kok, kayit, durum

    def calistir(betik, *args, girdi="", **ek):
        env = dict(ortam, **ek)
        return subprocess.run(["bash", str(betik), *args], input=girdi,
                              capture_output=True, text=True, env=env,
                              timeout=60)

    o.calistir = calistir
    o.cagrilar = lambda: kayit.read_text().splitlines()
    return o


# --- kur.sh -----------------------------------------------------------------

def test_kur_fonksiyonlari_tanimli():
    assert subprocess.run(["bash", "-n", str(KUR)]).returncode == 0
    assert subprocess.run(["bash", "-n", str(SSD)]).returncode == 0
    metin = KUR.read_text()
    for ad in ADIMLAR:
        assert f"\n{ad}() {{" in metin, ad
    # Adımlar belirtilen sırayla çağrılır.
    ana = metin[metin.index("\nana() {"):]
    konumlar = [ana.index(f"  {ad}\n") for ad in ADIMLAR]
    assert konumlar == sorted(konumlar)


def test_kur_root_degilse_cikar(sahte):
    s = sahte.calistir(KUR, KUR_TEST_EUID="1000")
    assert s.returncode != 0
    assert "sudo ile çalıştırın" in s.stdout + s.stderr
    assert "HATA" in s.stderr
    assert "tmux" in s.stdout
    assert sahte.cagrilar() == []


@pytest.mark.parametrize("sunucu,reddedilir", [
    ("192.168.1.20", True),    # SSH Pi'nin wlan0 adresine bağlanmış
    ("192.168.1.21", False),   # aynı ağda ama eth0 adresine bağlanmış
])
def test_kur_wifi_uzerinden_ssh_reddedilir(sahte, sunucu, reddedilir):
    s = sahte.calistir(KUR, SSH_CONNECTION=f"192.168.1.5 5000 {sunucu} 22",
                       SAHTE_WLAN0_IP="192.168.1.20", SAHTE_MOUNTPOINT="1")
    assert s.returncode != 0
    if reddedilir:
        assert "Ethernet" in s.stderr
        assert "ssd-hazirla.sh" not in s.stderr
    else:
        assert "Ethernet" not in s.stderr
        assert "ssd-hazirla.sh" in s.stderr   # koruma geçildi, sonraki denetimde durdu
    assert not any(c.startswith(("apt-get", "nmcli")) for c in sahte.cagrilar())


def _sahte_surec(proc, pid, ppid, ortam):
    d = proc / str(pid)
    d.mkdir(parents=True)
    (d / "environ").write_bytes(b"".join(f"{k}={v}".encode() + b"\0"
                                         for k, v in ortam.items()))
    (d / "status").write_text(f"Name:\tx\nPPid:\t{ppid}\n")


@pytest.mark.parametrize("sunucu,reddedilir", [("192.168.1.20", True),
                                               ("192.168.1.21", False)])
def test_kur_ssh_baglantisi_ust_sureclerden_okunur(sahte, tmp_path, sunucu, reddedilir):
    """sudo SSH_CONNECTION'ı siler; üst süreçlerin ortamından bulunmalı."""
    proc = tmp_path / "proc"
    _sahte_surec(proc, 300, 200, {"SUDO_USER": "pi"})            # sudo'lu kur.sh
    _sahte_surec(proc, 200, 100, {"USER": "root"})               # sudo
    _sahte_surec(proc, 100, 1, {"SSH_CONNECTION": f"192.168.1.5 5000 {sunucu} 22",
                                "SSH_CLIENT": "192.168.1.5 5000 22"})  # kullanıcı kabuğu
    s = sahte.calistir(KUR, KUR_PROC=str(proc), KUR_TEST_PID="300",
                       SAHTE_WLAN0_IP="192.168.1.20", SAHTE_MOUNTPOINT="1")
    assert s.returncode != 0
    assert ("Ethernet" in s.stderr) == reddedilir
    assert ("ssd-hazirla.sh" in s.stderr) != reddedilir


@pytest.mark.parametrize("mimari", ["armhf", "arm64"])
def test_kur_64_bit_degilse_cikar(sahte, mimari):
    """Jellyfin yalnız arm64'te çalışır: 32 bit sistemde kurulum başlamaz."""
    s = sahte.calistir(KUR, SAHTE_MIMARI=mimari, SAHTE_MOUNTPOINT="1")
    assert s.returncode != 0
    assert "dpkg --print-architecture" in sahte.cagrilar()
    if mimari == "armhf":
        assert "64-bit" in s.stderr and "armhf" in s.stderr
        assert "ssd-hazirla.sh" not in s.stderr
    else:
        assert "64-bit" not in s.stderr
        assert "ssd-hazirla.sh" in s.stderr   # mimari geçti, SSD denetiminde durdu
    assert not any(c.startswith("apt-get") for c in sahte.cagrilar())


def test_kur_ssd_bagli_degilse_cikar(sahte):
    s = sahte.calistir(KUR, SAHTE_MOUNTPOINT="1")
    assert s.returncode != 0
    assert "ssd-hazirla.sh" in s.stderr
    assert not any(c.startswith("apt-get") for c in sahte.cagrilar())


def test_kur_internet_yoksa_cikar(sahte):
    s = sahte.calistir(KUR, SAHTE_MOUNTPOINT="0", SAHTE_INTERNET="6")
    assert s.returncode != 0
    assert "nternet" in s.stderr
    assert not any(c.startswith("apt-get") for c in sahte.cagrilar())


def _pi_hazirla(kok):
    """ssd-hazirla.sh sonrası Pi'nin temsili: SSD bağlı, paket dosyaları yerinde."""
    (kok / "srv" / "kutu").mkdir(parents=True)
    (kok / "etc" / "os-release").write_text(
        'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nVERSION_CODENAME=trixie\n')
    (kok / "etc" / "samba").mkdir(parents=True)
    (kok / "etc" / "samba" / "smb.conf").write_text(
        "[global]\n   workgroup = WORKGROUP\n\n[print$]\n   path = /var/lib/samba/printers\n")
    (kok / "etc" / "nginx" / "sites-enabled").mkdir(parents=True)
    (kok / "etc" / "nginx" / "sites-enabled" / "default").write_text("x")


def test_kur_sahte_ortamda_bastan_sona(sahte):
    kok = sahte.kok
    _pi_hazirla(kok)
    nm = sahte.durum / "nm"
    nm.mkdir()
    # Imager'ın ev Wi-Fi profili (bağsız) ve kablolu bağlantı.
    (nm / "pre").write_text("preconfigured\n\n802-11-wireless\nyes\n")
    (nm / "eth").write_text("Wired connection 1\neth0\n802-3-ethernet\nyes\n")
    (kok / "sys" / "class" / "net" / "wlan1").mkdir(parents=True)
    wifi_sifre = "Gizli$ifre 123"
    girdi = "\n".join([
        "Ev Ağı 'Kutu'",      # Wi-Fi adı
        "bg",                 # bant
        "kisa",               # çok kısa şifre → yeniden sorulur
        wifi_sifre, wifi_sifre,
        "sambasifre", "sambasifre",
        "yonetici",           # Jellyfin yönetici adı
        "jfsifre", "jfsifre",
        "Ayşe, Ali",          # aile adları
        "e",                  # ev Wi-Fi'sine bağlan
        "EvModem",
        "evsifresi1",
    ]) + "\n"
    s = sahte.calistir(KUR, girdi=girdi, SAHTE_MOUNTPOINT="0", SAHTE_JF_CIKIS="10")
    cikti = s.stdout + s.stderr
    assert s.returncode == 0, cikti
    assert wifi_sifre not in cikti and "sambasifre" not in cikti and "jfsifre" not in cikti
    basliklar = [x for x in s.stdout.splitlines() if x.startswith("==> ")]
    assert len(basliklar) == 11, basliklar
    c = sahte.cagrilar()
    tum = "\n".join(c)

    # Ayarlar Python okuyucusuyla aynı anlamda okunur.
    a = yukle(kok / "etc" / "aile-kutusu" / "ayarlar.conf")
    assert (str(a.kok), a.wifi_adi, a.wifi_bant) == ("/srv/kutu", "Ev Ağı 'Kutu'", "bg")

    # Paketler ve Jellyfin deposu
    assert "apt-get install -y nginx kiwix-tools samba ffmpeg smartmontools curl python3" in tum
    assert any(x.startswith("apt-get install -y nginx") and "tmux" in x.split() for x in c)
    liste = (kok / "etc/apt/sources.list.d/jellyfin.list").read_text()
    assert liste.strip() == ("deb [arch=arm64 signed-by=/etc/apt/keyrings/jellyfin.gpg] "
                             "https://repo.jellyfin.org/debian trixie main")
    assert (kok / "etc/apt/keyrings/jellyfin.gpg").is_file()
    assert any(x.startswith("apt-get install") and "jellyfin" in x.split() for x in c)
    # Pi 5: temel paketler, sonra Jellyfin paketi (main ile aynı sıra).
    assert c.index("apt-get install -y jellyfin") > [
        i for i, x in enumerate(c) if x.startswith("apt-get install -y nginx")][0]

    # Kullanıcılar
    assert "usermod -aG video kutu" in tum
    assert "usermod -aG kutu jellyfin" in tum
    assert "smbpasswd satir=2" in tum
    assert oct((kok / "srv/kutu").stat().st_mode & 0o7777) == "0o1775"
    assert f"chown root:kutu {kok}/srv/kutu" in c
    for d in ("filmler", "diziler", "rehberler"):
        assert oct((kok / "srv/kutu" / d).stat().st_mode & 0o7777) == "0o2775"
        assert f"chown kutu:kutu {kok}/srv/kutu/{d}" in tum
    # Harita: root yazar (harita-indir.sh), nginx (www-data) okur.
    assert oct((kok / "srv/kutu/harita").stat().st_mode & 0o7777) == "0o755"
    assert f"chown root:kutu {kok}/srv/kutu/harita" in c

    # Dosyalar
    assert (kok / "opt/aile-kutusu/kutu/ayarlar.py").is_file()
    assert (kok / "opt/aile-kutusu/www/index.html").is_file()
    assert (kok / "opt/aile-kutusu/config/icerik.conf").is_file()
    assert not list((kok / "opt/aile-kutusu").rglob("__pycache__"))
    assert (kok / "srv/kutu/zim/library.xml").read_text().strip() == \
        '<library version="20110515"></library>'
    assert (kok / "etc/tmpfiles.d/aile-kutusu.conf").is_file()
    assert any(x.startswith("systemd-tmpfiles --create") for x in c)

    # Wi-Fi: Imager profili silinmez ama kendiliğinden bağlanmaz; hotspot kurulur.
    assert "raspi-config nonint do_wifi_country TR" in tum
    assert (nm / "pre").read_text().splitlines()[3] == "no"
    assert (nm / "eth").read_text().splitlines()[3] == "yes"
    ekle = [x for x in c if x.startswith("nmcli connection add")][0]
    for parca in ["type wifi", "ifname wlan0", "con-name AileKutusu", "mode ap",
                  "802-11-wireless.band bg", "802-11-wireless.channel 6",
                  "ipv4.method shared", "ipv4.addresses 10.42.0.1/24",
                  "ipv6.method disabled", "wifi-sec.key-mgmt wpa-psk",
                  f"wifi-sec.psk {wifi_sifre}", "autoconnect yes"]:
        assert parca in ekle, parca
    assert "nmcli connection up AileKutusu" in tum
    assert (kok / "etc/NetworkManager/dnsmasq-shared.d/kutu.conf").is_file()

    # Servisler
    site = kok / "etc/nginx/sites-enabled/aile-kutusu"
    assert site.is_symlink()
    assert os.readlink(site) == "/etc/nginx/sites-available/aile-kutusu"
    assert not (kok / "etc/nginx/sites-enabled/default").exists()
    assert (kok / "etc/samba/aile-kutusu.conf").is_file()
    assert (kok / "etc/samba/smb.conf").read_text().count(
        "include = /etc/samba/aile-kutusu.conf") == 1
    for ad in ["kiwix.service", "kutu-durum.service", "kutu-durum.timer",
               "kutu-video.service", "kutu-video.timer", "jellyfin.service.d/kutu.conf"]:
        assert (kok / "etc/systemd/system" / ad).is_file(), ad
    assert (kok / "etc/systemd/journald.conf.d/kutu.conf").is_file()
    assert "systemctl enable --now nginx smbd kiwix kutu-video.timer kutu-durum.timer" in tum
    assert "systemctl restart systemd-journald" in tum
    assert c.index("nginx -t") < c.index("systemctl reload-or-restart nginx")
    assert c.index("testparm -s") < c.index("systemctl restart smbd")

    # Jellyfin: env + SSD klasörleri yeniden başlatmadan önce hazır, çıkış 10 → yeniden başlat.
    assert (kok / "etc/aile-kutusu/jellyfin.env").is_file()
    assert "jellyfin-yeniden: env YOK" not in tum
    assert "jellyfin-yeniden: env hazir" in tum
    kur = [i for i, x in enumerate(c) if x.startswith("python3 -m kutu.jellyfin kur")]
    assert len(kur) == 1
    assert "--yonetici yonetici --aile Ayşe, Ali" in c[kur[0]]
    assert c[kur[0]].endswith(" --bekleme 120")     # Pi 5
    assert "jellyfin-kur sifre=var" in tum
    yeniden = [i for i, x in enumerate(c) if x == "systemctl restart jellyfin"]
    assert len(yeniden) == 2 and yeniden[0] < kur[0] < yeniden[1]
    anahtar = kok / "etc/aile-kutusu/jellyfin.key"
    assert f"chown root:kutu {anahtar}" in tum
    assert oct(anahtar.stat().st_mode & 0o777) == "0o640"

    # USB Wi-Fi
    ev = [x for x in c if x.startswith("nmcli dev wifi connect")]
    assert ev and "EvModem" in ev[0] and "ifname wlan1" in ev[0]
    ev_profiller = [f.read_text().splitlines() for f in nm.glob("ev-*")]
    assert ev_profiller == [["EvWiFi", "wlan1", "802-11-wireless", "yes"]]

    # Son
    assert "Kutu durumu: iyi" in s.stdout
    assert "http://kutu.lan" in s.stdout and "Ev Ağı 'Kutu'" in s.stdout
    assert "\\\\10.42.0.1\\Rehberler" in s.stdout
    assert "http://kutu.lan/harita/" in s.stdout
    assert "sudo ./harita-indir.sh" in s.stdout


def test_kur_ilk_kurulumda_samba_sifresi_ve_jellyfin_yoneticisi_zorunlu(sahte):
    kok = sahte.kok
    _pi_hazirla(kok)
    girdi = "\n".join([
        "AileKutusu", "a", "sifre1234", "sifre1234",
        "",                       # Samba şifresi boş → yeniden sorulur
        "sambasifre", "sambasifre",
        "",                       # Jellyfin yönetici adı boş → yeniden sorulur
        "yonetici", "jfsifre", "jfsifre", "",
    ]) + "\n"
    s = sahte.calistir(KUR, girdi=girdi, SAHTE_MOUNTPOINT="0")
    cikti = s.stdout + s.stderr
    assert s.returncode == 0, cikti
    assert cikti.count("Boş bırakılamaz.") == 2
    tum = "\n".join(sahte.cagrilar())
    assert "smbpasswd satir=2" in tum
    assert "jellyfin-kur sifre=var" in tum


def test_kur_yeniden_calistirma_degerleri_korur(sahte):
    kok = sahte.kok
    _pi_hazirla(kok)
    ilk = "\n".join(["AileKutusu", "a", "sifre1234", "sifre1234",
                     "sambasifre", "sambasifre", "yonetici", "jfsifre", "jfsifre",
                     ""]) + "\n"
    s = sahte.calistir(KUR, girdi=ilk, SAHTE_MOUNTPOINT="0")
    assert s.returncode == 0, s.stdout + s.stderr
    ayar = kok / "etc/aile-kutusu/ayarlar.conf"
    ayar.write_text(ayar.read_text().replace("WIFI_BANT='a'", "WIFI_BANT='bg'")
                    + "ZIM_YEDEK_GB=9\n")
    sahte.kayit.write_text("")
    # İkinci çalıştırma: ad/bant ayarlardan, tüm şifreler boş → ilgili adımlar atlanır.
    s = sahte.calistir(KUR, girdi="\n\n\n", SAHTE_MOUNTPOINT="0")
    cikti = s.stdout + s.stderr
    assert s.returncode == 0, cikti
    c = sahte.cagrilar()
    tum = "\n".join(c)
    assert not any(x.startswith(("nmcli connection add", "nmcli connection delete",
                                 "smbpasswd", "python3 -m kutu.jellyfin")) for x in c)
    duzen = [x for x in c if x.startswith("nmcli connection modify ak-")]
    assert duzen and "802-11-wireless.band bg" in duzen[0] and "802-11-wireless.channel 6" in duzen[0]
    assert "wifi-sec.psk" not in tum
    assert "nmcli connection up AileKutusu" in tum
    a = yukle(ayar)
    assert (a.wifi_adi, a.wifi_bant, a.zim_yedek_gb) == ("AileKutusu", "bg", 9)
    assert ayar.read_text().count("WIFI_BANT=") == 1
    assert (kok / "etc/samba/smb.conf").read_text().count(
        "include = /etc/samba/aile-kutusu.conf") == 1


def test_kur_varsayilan_wifi_adi_vanbox(sahte):
    """Wi-Fi adı boş bırakılırsa VanBox olur; nmcli bağlantı adı içeride AileKutusu kalır."""
    kok = sahte.kok
    _pi_hazirla(kok)
    girdi = "\n".join(["", "a", "sifre1234", "sifre1234", "sambasifre", "sambasifre",
                       "yonetici", "jfsifre", "jfsifre", ""]) + "\n"
    s = sahte.calistir(KUR, girdi=girdi, SAHTE_MOUNTPOINT="0")
    cikti = s.stdout + s.stderr
    assert s.returncode == 0, cikti
    assert "VanBox hazır." in s.stdout
    assert "Aile Kutusu" not in cikti
    a = yukle(kok / "etc" / "aile-kutusu" / "ayarlar.conf")
    assert a.wifi_adi == "VanBox"
    ekle = [x for x in sahte.cagrilar() if x.startswith("nmcli connection add")][0]
    assert "con-name AileKutusu" in ekle and "ssid VanBox" in ekle


@pytest.mark.parametrize("basarili", [True, False])
def test_usb_wifi_eski_profil_yalniz_basarida_silinir(sahte, basarili):
    kok = sahte.kok
    _pi_hazirla(kok)
    nm = sahte.durum / "nm"
    nm.mkdir()
    (nm / "ak").write_text("AileKutusu\nwlan0\n802-11-wireless\nyes\n")
    (nm / "eski").write_text("EvWiFi\nwlan1\n802-11-wireless\nyes\n")
    (kok / "sys" / "class" / "net" / "wlan1").mkdir(parents=True)
    (kok / "etc/aile-kutusu").mkdir(parents=True)
    (kok / "etc/aile-kutusu/ayarlar.conf").write_text("WIFI_ADI='AileKutusu'\nWIFI_BANT='a'\n")
    # önceden kurulmuş: Samba kullanıcısı ve Jellyfin anahtarı var (şifreler boş geçilebilir)
    (sahte.durum / "samba-kutu").touch()
    (kok / "etc/aile-kutusu/jellyfin.key").write_text("anahtar\n")
    girdi = "\n".join(["", "", "", "e", "YeniModem", "yenisifre1"]) + "\n"
    ek = {} if basarili else {"SAHTE_EV_HATA": "1"}
    s = sahte.calistir(KUR, girdi=girdi, SAHTE_MOUNTPOINT="0", **ek)
    assert s.returncode == 0, s.stdout + s.stderr
    profiller = sorted(f.read_text().splitlines()[0] for f in nm.iterdir())
    assert profiller == ["AileKutusu", "EvWiFi"]   # geçici profil kalmadı
    if basarili:
        assert not (nm / "eski").exists()
    else:
        assert (nm / "eski").exists()
        assert "önceki ev Wi-Fi ayarı korundu" in s.stderr


# --- Pi 3B -------------------------------------------------------------------

def _ilk_kurulum(sahte, bant_sorusu, **ek):
    """Yeni kurulum; bant sorusu yalnız Pi 5'te sorulur (Pi 3B'de girdi satırı yok)."""
    _pi_hazirla(sahte.kok)
    cevaplar = ["AileKutusu"] + (["a"] if bant_sorusu else []) + [
        "sifre1234", "sifre1234", "sambasifre", "sambasifre",
        "yonetici", "jfsifre", "jfsifre", ""]
    s = sahte.calistir(KUR, girdi="\n".join(cevaplar) + "\n", SAHTE_MOUNTPOINT="0", **ek)
    assert s.returncode == 0, s.stdout + s.stderr
    assert "Lütfen a ya da bg yazın." not in s.stdout
    return s


def _onceden_kurulu(sahte, ayarlar):
    """Önceki kurulumun izleri: AileKutusu profili, Samba kullanıcısı, Jellyfin anahtarı."""
    kok = sahte.kok
    _pi_hazirla(kok)
    nm = sahte.durum / "nm"
    nm.mkdir()
    (nm / "ak").write_text("AileKutusu\nwlan0\n802-11-wireless\nyes\n")
    (kok / "etc/aile-kutusu").mkdir(parents=True)
    (kok / "etc/aile-kutusu/ayarlar.conf").write_text(ayarlar)
    (sahte.durum / "samba-kutu").touch()
    (kok / "etc/aile-kutusu/jellyfin.key").write_text("anahtar\n")


@pytest.mark.parametrize("model,cihaz,uyari", [
    (PI3, "pi3", None),
    (PI3_ARTI, "pi3", "3B+"),
    (PI5, "pi5", None),
    ("Raspberry Pi 4 Model B Rev 1.4", "pi3", "tanınmadı"),
    ("", "pi3", "tanınmadı"),
])
def test_kur_model_algilama(sahte, model, cihaz, uyari):
    s = _ilk_kurulum(sahte, bant_sorusu=(cihaz == "pi5"), KUR_MODEL=model)
    ayar = sahte.kok / "etc/aile-kutusu/ayarlar.conf"
    assert f"CIHAZ='{cihaz}'" in ayar.read_text().splitlines()
    a = yukle(ayar)
    assert a.cihaz == cihaz
    assert a.wifi_bant == ("a" if cihaz == "pi5" else "bg")
    assert "Pi 5 görünmüyor" not in s.stderr
    if uyari:
        assert uyari in s.stderr
    else:
        assert "UYARI" not in s.stderr, s.stderr
    if cihaz == "pi5":
        assert "main" in s.stdout       # Pi 5'in asıl sürümü main dalı
    ekle = [x for x in sahte.cagrilar() if x.startswith("nmcli connection add")][0]
    if cihaz == "pi5":
        assert "802-11-wireless.band a" in ekle and "802-11-wireless.channel 36" in ekle
    else:
        assert "802-11-wireless.band bg" in ekle and "802-11-wireless.channel 6" in ekle


def test_kur_model_dosyadan_okunur(sahte):
    """KUR_MODEL yoksa /proc/device-tree/model okunur (sonundaki NUL atılır)."""
    del sahte.ortam["KUR_MODEL"]
    dt = sahte.kok / "proc/device-tree"
    dt.mkdir(parents=True)
    (dt / "model").write_bytes(PI3.encode() + b"\0")
    s = _ilk_kurulum(sahte, bant_sorusu=False)
    assert "UYARI" not in s.stderr, s.stderr
    assert yukle(sahte.kok / "etc/aile-kutusu/ayarlar.conf").cihaz == "pi3"


@pytest.mark.parametrize("eski,model,beklenen", [
    ("", PI5, "pi5"),                    # main'den gelen ayar dosyası: CIHAZ yok
    ("CIHAZ='pi5'\n", PI3, "pi3"),       # SSD Pi 5'ten Pi 3B'ye taşındı
    ("CIHAZ='pi4'\n", PI3, "pi3"),       # geçersiz değer kurulumu durdurmaz
])
def test_kur_cihaz_yeniden_algilanir(sahte, eski, model, beklenen):
    _onceden_kurulu(sahte, "WIFI_ADI='VanBox'\nWIFI_BANT='bg'\n" + eski + "ZIM_YEDEK_GB=9\n")
    s = sahte.calistir(KUR, girdi="\n\n\n", SAHTE_MOUNTPOINT="0", KUR_MODEL=model)
    assert s.returncode == 0, s.stdout + s.stderr
    ayar = sahte.kok / "etc/aile-kutusu/ayarlar.conf"
    a = yukle(ayar)
    assert (a.cihaz, a.wifi_adi, a.wifi_bant, a.zim_yedek_gb) == (beklenen, "VanBox", "bg", 9)
    assert ayar.read_text().count("CIHAZ=") == 1


def test_kur_pi3_bant_zorlanir(sahte):
    _onceden_kurulu(sahte, "WIFI_ADI='VanBox'\nWIFI_BANT='a'\nCIHAZ='pi3'\n")
    s = sahte.calistir(KUR, girdi="\n\n\n", SAHTE_MOUNTPOINT="0", KUR_MODEL=PI3)
    assert s.returncode == 0, s.stdout + s.stderr
    assert "Pi 3B yalnız 2.4 GHz yayınlar" in s.stderr
    a = yukle(sahte.kok / "etc/aile-kutusu/ayarlar.conf")
    assert (a.wifi_bant, a.cihaz) == ("bg", "pi3")
    duzen = [x for x in sahte.cagrilar() if x.startswith("nmcli connection modify ak")]
    assert duzen and "802-11-wireless.band bg" in duzen[0]
    assert "802-11-wireless.channel 6" in duzen[0]
    assert "802-11-wireless.band a " not in "\n".join(sahte.cagrilar())


def test_kur_pi5_bant_korunur(sahte):
    _onceden_kurulu(sahte, "WIFI_ADI='VanBox'\nWIFI_BANT='a'\n")
    s = sahte.calistir(KUR, girdi="\n\n\n", SAHTE_MOUNTPOINT="0", KUR_MODEL=PI5)
    assert s.returncode == 0, s.stdout + s.stderr
    assert "2.4 GHz yayınlar" not in s.stderr
    assert yukle(sahte.kok / "etc/aile-kutusu/ayarlar.conf").wifi_bant == "a"


@pytest.mark.parametrize("model,ileti", [
    (PI3, "journalctl -u NetworkManager"),
    (PI5, "WIFI_BANT='bg' yapıp"),       # main ile aynı ileti
])
def test_kur_wifi_baslamazsa_cihaza_gore_ileti(sahte, model, ileti):
    _onceden_kurulu(sahte, "WIFI_ADI='VanBox'\nWIFI_BANT='a'\n")
    s = sahte.calistir(KUR, girdi="\n\n\n", SAHTE_MOUNTPOINT="0", KUR_MODEL=model,
                       SAHTE_WIFI_HATA="1")
    assert s.returncode != 0
    assert "Wi-Fi yayını başlatılamadı" in s.stderr and ileti in s.stderr


def _zram_cagrilari(c):
    # Geçici klasör adı test adını (…zram…) içerir; yalnız komutlara bakılır.
    return [x for x in c if x.startswith("swapon") or "systemd-zram" in x
            or "zram-generator" in x]


def test_kur_pi3_zram(sahte):
    s = _ilk_kurulum(sahte, bant_sorusu=False, KUR_MODEL=PI3)
    c = sahte.cagrilar()
    apt = [x for x in c if x.startswith("apt-get install -y nginx")][0]
    assert "systemd-zram-generator" in apt.split()
    hedef = sahte.kok / "etc/systemd/zram-generator.conf"
    assert hedef.read_text() == (KOK / "sistem/zram/zram-generator.conf").read_text()
    basla = c.index("systemctl start systemd-zram-setup@zram0.service")
    yenile = [i for i, x in enumerate(c) if x == "systemctl daemon-reload"]
    assert yenile and yenile[0] < basla
    assert c.index(apt) < basla
    # zram, Jellyfin paketi kurulmadan (ve Jellyfin başlamadan) önce açılır.
    assert basla < c.index("apt-get install -y jellyfin")
    assert "==> Bellek sıkıştırma (zram)" in s.stdout
    # Pi 3B'de Jellyfin'in ilk açılışı yavaştır: 600 s beklenir.
    kur = [x for x in c if x.startswith("python3 -m kutu.jellyfin kur")]
    assert len(kur) == 1 and kur[0].endswith(" --bekleme 600")
    assert "UYARI" not in s.stderr, s.stderr
    # Kapanış özeti
    assert "Wi-Fi: 2.4 GHz" in s.stdout
    assert "Videolar 720p'ye hazırlanır" in s.stdout


def test_kur_pi3_zram_zaten_varsa_dokunulmaz(sahte):
    _ilk_kurulum(sahte, bant_sorusu=False, KUR_MODEL=PI3,
                 SAHTE_SWAPON="/dev/zram0 partition 1.8G 0B 100")
    c = sahte.cagrilar()
    assert not any("systemd-zram-generator" in x.split() for x in c)
    assert "systemctl start systemd-zram-setup@zram0.service" not in c
    assert not (sahte.kok / "etc/systemd/zram-generator.conf").exists()


def test_kur_pi3_zram_hatasi_kurulumu_durdurmaz(sahte):
    s = _ilk_kurulum(sahte, bant_sorusu=False, KUR_MODEL=PI3, SAHTE_ZRAM_HATA="1")
    assert "zram" in s.stderr and "UYARI" in s.stderr
    assert "VanBox hazır." in s.stdout


def test_kur_pi5_zram_yok(sahte):
    s = _ilk_kurulum(sahte, bant_sorusu=True, KUR_MODEL=PI5)
    assert _zram_cagrilari(sahte.cagrilar()) == []
    assert not (sahte.kok / "etc/systemd/zram-generator.conf").exists()
    assert "zram" not in s.stdout
    assert "Videolar 720p" not in s.stdout


# --- ssd-hazirla.sh ---------------------------------------------------------

def test_ssd_root_degilse_cikar(sahte):
    s = sahte.calistir(SSD, "/dev/sda", KUR_TEST_EUID="1000")
    assert s.returncode != 0
    assert "sudo ile çalıştırın" in s.stderr


@pytest.mark.parametrize("kok_kaynak,boot_kaynak,aygit", [
    ("/dev/mmcblk0p2", "/dev/mmcblk0p1", "/dev/mmcblk0"),
    ("/dev/sda2", "/dev/sda1", "/dev/sda"),
    ("/dev/mmcblk0p2", "/dev/sdb1", "/dev/sdb"),
])
def test_ssd_kok_diski_reddeder(sahte, kok_kaynak, boot_kaynak, aygit):
    s = sahte.calistir(SSD, aygit, girdi="EVET\n", SAHTE_KOK_KAYNAK=kok_kaynak,
                       SAHTE_BOOT_KAYNAK=boot_kaynak)
    assert s.returncode != 0
    assert "sistem diski" in s.stderr
    c = sahte.cagrilar()
    assert not any(x.startswith(("mkfs.ext4", "sfdisk", "wipefs", "mount ")) for x in c)


def test_ssd_bolum_verilirse_reddeder(sahte):
    s = sahte.calistir(SSD, "/dev/sda1", girdi="EVET\n")
    assert s.returncode != 0
    assert "bölüm" in s.stderr
    assert not any(x.startswith(("mkfs.ext4", "sfdisk")) for x in sahte.cagrilar())


@pytest.mark.parametrize("cevap", ["hayır\n", "evet\n", "EVET \n", ""])
def test_ssd_evet_olmadan_bicimlendirmez(sahte, cevap):
    s = sahte.calistir(SSD, "/dev/sda", girdi=cevap)
    assert s.returncode != 0
    c = sahte.cagrilar()
    assert not any(x.startswith(("mkfs.ext4", "sfdisk", "wipefs")) for x in c)
    assert not (sahte.kok / "srv").exists()
    assert "EVET" in s.stdout + s.stderr


def test_ssd_evet_ile_bicimlendirir_ve_tekrar_calisir(sahte):
    s = sahte.calistir(SSD, "/dev/sda", girdi="EVET\n")
    assert s.returncode == 0, s.stdout + s.stderr
    c = sahte.cagrilar()
    assert any(x.startswith("sfdisk") and x.endswith("/dev/sda") for x in c)
    assert "mkfs.ext4 -F -m 0 -L KUTU /dev/sda1" in c
    satir = ("UUID=1111-2222 /srv/kutu ext4 "
             "defaults,noatime,nofail,x-systemd.device-timeout=10s 0 2")
    fstab = sahte.kok / "etc" / "fstab"
    assert fstab.read_text().splitlines() == ["proc /proc proc defaults 0 0", satir]
    for d in ("zim", "filmler", "diziler", "rehberler", "jellyfin", "harita"):
        assert (sahte.kok / "srv/kutu" / d).is_dir()

    # İkinci çalıştırma: disk zaten KUTU etiketli ext4 → onay sorulmaz, biçimlendirilmez.
    sahte.kayit.write_text("")
    s = sahte.calistir(SSD, "/dev/sda", SAHTE_FS_TUR="ext4", SAHTE_ETIKET="KUTU",
                       SAHTE_BAGLI_UUID="1111-2222")
    assert s.returncode == 0, s.stdout + s.stderr
    c = sahte.cagrilar()
    assert not any(x.startswith(("mkfs.ext4", "sfdisk")) for x in c)
    assert "tune2fs -m 0 /dev/sda1" in c
    assert fstab.read_text().count("/srv/kutu") == 1


def test_ssd_eski_fstab_kaydi_degistirilir(sahte):
    fstab = sahte.kok / "etc" / "fstab"
    fstab.write_text("proc /proc proc defaults 0 0\n"
                     "UUID=eski /srv/kutu ext4 defaults 0 2\n"
                     "# UUID=yorum /srv/kutu ext4 defaults 0 2\n")
    s = sahte.calistir(SSD, "/dev/sda", SAHTE_FS_TUR="ext4", SAHTE_ETIKET="KUTU")
    assert s.returncode == 0, s.stdout + s.stderr
    satirlar = fstab.read_text().splitlines()
    assert "UUID=eski /srv/kutu ext4 defaults 0 2" not in satirlar
    assert "# UUID=yorum /srv/kutu ext4 defaults 0 2" in satirlar
    assert sum(1 for x in satirlar if x.startswith("UUID=1111-2222 /srv/kutu ")) == 1


def test_betikler_shellcheck():
    import shutil
    if not shutil.which("shellcheck"):
        pytest.skip("shellcheck kurulu değil")
    s = subprocess.run(["shellcheck", "-S", "warning", str(KUR), str(SSD),
                        str(KOK / "icerik-indir.sh"), str(KOK / "harita-indir.sh")],
                       capture_output=True, text=True)
    assert s.returncode == 0, s.stdout


def test_tirnaklama_shlex_uyumlu(sahte):
    """kur.sh'nin ayar değeri tırnaklaması shlex ile aynı değeri verir."""
    metin = KUR.read_text()
    bas = metin.index("\ntirnakla() {")
    fonk = metin[bas:metin.index("\n}\n", bas) + 3]
    for deger in ["AileKutusu", "Ev Ağı", "a'b", "$HOME `x` \\ \"q\"", "#yorum"]:
        s = subprocess.run(["bash", "-c", fonk + '\ntirnakla "$1"', "_", deger],
                           capture_output=True, text=True)
        assert shlex.split("X=" + s.stdout, comments=True) == ["X=" + deger]


# --- icerik-indir.sh ----------------------------------------------------------

SAHTE_PYTHON3 = """#!/bin/bash
printf '%s\\n' "$*" > "$SAHTE_KAYIT"
printf '%s\\n' "$PYTHONPATH" >> "$SAHTE_KAYIT"
"""


@pytest.fixture
def indir(tmp_path):
    """Depo kopyasında icerik-indir.sh; python3 sahte, argümanlarını kaydeder."""
    depo = tmp_path / "depo"
    depo.mkdir()
    betik = depo / "icerik-indir.sh"
    betik.write_text((KOK / "icerik-indir.sh").read_text())
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "python3").write_text(SAHTE_PYTHON3)
    (bin_ / "python3").chmod(0o755)
    kayit = tmp_path / "kayit.txt"

    def calistir(*args, cwd=tmp_path):
        env = {"PATH": f"{bin_}:{os.environ['PATH']}", "SAHTE_KAYIT": str(kayit),
               "KUR_TEST_EUID": "0", "LANG": "C.UTF-8"}
        s = subprocess.run(["bash", str(betik), *args], capture_output=True, text=True,
                           env=env, cwd=cwd, timeout=30)
        assert s.returncode == 0, s.stdout + s.stderr
        return kayit.read_text().splitlines()

    calistir.depo = depo
    return calistir


def test_icerik_indir_yanindaki_listeyi_kullanir(indir):
    (indir.depo / "config").mkdir()
    (indir.depo / "config" / "icerik.conf").write_text("wikipedia wikipedia_tr_all_maxi\n")
    arg, _ = indir()
    assert arg == f"-m kutu.icerik {indir.depo}/config/icerik.conf"


def test_icerik_indir_liste_yoksa_kurulu_liste(indir):
    arg, yol = indir()
    assert arg == "-m kutu.icerik"       # kutu.icerik varsayılanı: /opt/aile-kutusu/config/icerik.conf
    assert yol == "/opt/aile-kutusu"


def test_icerik_indir_verilen_liste_oncelikli(indir, tmp_path):
    (indir.depo / "config").mkdir()
    (indir.depo / "config" / "icerik.conf").write_text("")
    arg, _ = indir("baska.conf")
    assert arg == "-m kutu.icerik baska.conf"
