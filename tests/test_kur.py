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
ADIMLAR = ["kontrol", "sorular", "paketler", "kullanici", "dosyalar", "wifi",
           "servisler", "jellyfin", "usb_wifi", "son"]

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
      route\ get*) echo "$son dev ${SAHTE_SSH_ARAYUZ:-eth0} src 192.168.1.9 uid 0" ;;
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
  smbpasswd) echo "smbpasswd satir=$(wc -l)" >> "$SAHTE_KAYIT" ;;
  systemctl)
    if [ "$*" = "restart jellyfin" ]; then
      if [ -f "$KUR_KOK/etc/aile-kutusu/jellyfin.env" ] \
         && [ -d "$KUR_KOK/srv/kutu/jellyfin/veri" ] \
         && [ -d "$KUR_KOK/srv/kutu/jellyfin/onbellek" ]; then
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
      "connection modify "*"connection.autoconnect no"*)
        sed -i 4s/.*/no/ "$NM/$3" ;;
      "connection add "*)
        n=$(ls "$NM" | wc -l)
        printf 'AileKutusu\nwlan0\n802-11-wireless\nyes\n' > "$NM/ak-$n" ;;
      "dev wifi connect "*)
        printf 'EvWiFi\n\n802-11-wireless\nyes\n' > "$NM/ev" ;;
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
    "getent", "groupadd", "useradd", "usermod", "smbpasswd", "chown",
    "systemd-tmpfiles", "raspi-config", "nmcli", "nginx", "testparm", "python3",
]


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
    assert sahte.cagrilar() == []


def test_kur_wifi_uzerinden_ssh_reddedilir(sahte):
    s = sahte.calistir(KUR, SSH_CLIENT="10.42.0.55 51000 22",
                       SAHTE_SSH_ARAYUZ="wlan0")
    assert s.returncode != 0
    assert "Ethernet" in s.stderr
    assert not any(c.startswith(("apt-get", "nmcli")) for c in sahte.cagrilar())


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
    assert len(basliklar) == 10, basliklar
    c = sahte.cagrilar()
    tum = "\n".join(c)

    # Ayarlar Python okuyucusuyla aynı anlamda okunur.
    a = yukle(kok / "etc" / "aile-kutusu" / "ayarlar.conf")
    assert (str(a.kok), a.wifi_adi, a.wifi_bant) == ("/srv/kutu", "Ev Ağı 'Kutu'", "bg")

    # Paketler ve Jellyfin deposu
    assert "apt-get install -y nginx kiwix-tools samba ffmpeg smartmontools curl python3" in tum
    liste = (kok / "etc/apt/sources.list.d/jellyfin.list").read_text()
    assert liste.strip() == ("deb [arch=arm64 signed-by=/etc/apt/keyrings/jellyfin.gpg] "
                             "https://repo.jellyfin.org/debian trixie main")
    assert (kok / "etc/apt/keyrings/jellyfin.gpg").is_file()
    assert any(x.startswith("apt-get install") and "jellyfin" in x.split() for x in c)

    # Kullanıcılar
    assert "usermod -aG video kutu" in tum
    assert "usermod -aG kutu jellyfin" in tum
    assert "smbpasswd satir=2" in tum
    for d in ("filmler", "diziler"):
        assert oct((kok / "srv/kutu" / d).stat().st_mode & 0o7777) == "0o2775"
        assert f"chown kutu:kutu {kok}/srv/kutu/{d}" in tum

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
    assert "jellyfin-kur sifre=var" in tum
    yeniden = [i for i, x in enumerate(c) if x == "systemctl restart jellyfin"]
    assert len(yeniden) == 2 and yeniden[0] < kur[0] < yeniden[1]
    anahtar = kok / "etc/aile-kutusu/jellyfin.key"
    assert f"chown root:kutu {anahtar}" in tum
    assert oct(anahtar.stat().st_mode & 0o777) == "0o640"

    # USB Wi-Fi
    ev = [x for x in c if x.startswith("nmcli dev wifi connect")]
    assert ev and "EvModem" in ev[0] and "ifname wlan1" in ev[0]
    assert "nmcli connection modify EvWiFi connection.interface-name wlan1" in tum

    # Son
    assert "Kutu durumu: iyi" in s.stdout
    assert "http://kutu.lan" in s.stdout and "Ev Ağı 'Kutu'" in s.stdout


def test_kur_yeniden_calistirma_degerleri_korur(sahte):
    kok = sahte.kok
    _pi_hazirla(kok)
    ilk = "\n".join(["AileKutusu", "a", "sifre1234", "sifre1234", "", "", ""]) + "\n"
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
    assert "mkfs.ext4 -F -L KUTU /dev/sda1" in c
    satir = ("UUID=1111-2222 /srv/kutu ext4 "
             "defaults,noatime,nofail,x-systemd.device-timeout=10s 0 2")
    fstab = sahte.kok / "etc" / "fstab"
    assert fstab.read_text().splitlines() == ["proc /proc proc defaults 0 0", satir]
    for d in ("zim", "filmler", "diziler", "jellyfin"):
        assert (sahte.kok / "srv/kutu" / d).is_dir()

    # İkinci çalıştırma: disk zaten KUTU etiketli ext4 → onay sorulmaz, biçimlendirilmez.
    sahte.kayit.write_text("")
    s = sahte.calistir(SSD, "/dev/sda", SAHTE_FS_TUR="ext4", SAHTE_ETIKET="KUTU",
                       SAHTE_BAGLI_UUID="1111-2222")
    assert s.returncode == 0, s.stdout + s.stderr
    c = sahte.cagrilar()
    assert not any(x.startswith(("mkfs.ext4", "sfdisk")) for x in c)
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
    s = subprocess.run(["shellcheck", "-S", "warning", str(KUR), str(SSD)],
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
