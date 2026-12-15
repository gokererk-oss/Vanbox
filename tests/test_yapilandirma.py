"""Sistem yapılandırma dosyaları testleri (araç yoksa atlanır)."""
import configparser
import re
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
SISTEM = KOK / "sistem"
SYSTEMD = SISTEM / "systemd"
BIRIMLER = ["kiwix.service", "kutu-video.service", "kutu-video.timer",
            "kutu-durum.service", "kutu-durum.timer"]


def _bos_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _arac(ad):
    if not shutil.which(ad):
        pytest.skip(f"{ad} kurulu değil")
    return shutil.which(ad)


def test_nginx_gecerli(tmp_path):
    nginx = _arac("nginx")
    site = (SISTEM / "nginx" / "aile-kutusu.conf").read_text()
    kopya = tmp_path / "site.conf"
    # Kök olmayan kullanıcı için :80 yerine boş yüksek port (yalnız geçici kopyada).
    kopya.write_text(site.replace("listen 80 ", f"listen {_bos_port()} "))
    (tmp_path / "nginx.conf").write_text(
        f"pid {tmp_path}/nginx.pid;\nevents {{}}\n"
        f"http {{ access_log off; include {kopya}; }}\n")
    sonuc = subprocess.run(
        [nginx, "-t", "-p", str(tmp_path), "-e", str(tmp_path / "error.log"),
         "-c", str(tmp_path / "nginx.conf")], capture_output=True, text=True)
    assert sonuc.returncode == 0, sonuc.stderr


def test_nginx_yollar():
    metin = (SISTEM / "nginx" / "aile-kutusu.conf").read_text()
    for beklenen in ["/wiki/", "/jellyfin", "/durum.json", "Upgrade",
                     "http://127.0.0.1:8080", "http://127.0.0.1:8096",
                     "no-cache", "proxy_buffering off",
                     "default_type application/manifest+json",
                     "try_files /marka/favicon.ico =404"]:
        assert beklenen in metin, beklenen
    assert "http {" not in metin
    # SD kart yıpranmasın: erişim günlüğü tutulmaz
    assert "access_log off;" in metin


def test_samba_gecerli(tmp_path):
    testparm = _arac("testparm")
    (tmp_path / "smb.conf").write_text(
        "[global]\n   workgroup = WORKGROUP\n   security = user\n"
        f"   include = {SISTEM / 'samba' / 'aile-kutusu.conf'}\n")
    sonuc = subprocess.run([testparm, "-s", str(tmp_path / "smb.conf")],
                           capture_output=True, text=True)
    assert sonuc.returncode == 0, sonuc.stderr
    assert "[Filmler]" in sonuc.stdout and "[Diziler]" in sonuc.stdout
    assert "/srv/kutu/filmler" in sonuc.stdout


def test_samba_rehberler(tmp_path):
    testparm = _arac("testparm")
    (tmp_path / "smb.conf").write_text(
        "[global]\n   workgroup = WORKGROUP\n   security = user\n"
        f"   include = {SISTEM / 'samba' / 'aile-kutusu.conf'}\n")
    sonuc = subprocess.run([testparm, "-s", str(tmp_path / "smb.conf")],
                           capture_output=True, text=True)
    assert sonuc.returncode == 0, sonuc.stderr
    assert "[Rehberler]" in sonuc.stdout
    assert "/srv/kutu/rehberler" in sonuc.stdout


def test_samba_smb_conf_sonuna_include(tmp_path):
    """kur.sh include satırını smb.conf'un sonuna (son bölümün içine) ekler."""
    testparm = _arac("testparm")
    (tmp_path / "smb.conf").write_text(
        "[global]\n   workgroup = WORKGROUP\n   security = user\n\n"
        "[print$]\n   path = /var/lib/samba/printers\n   browseable = yes\n\n"
        "# Aile Kutusu paylaşımları (kur.sh)\n"
        f"include = {SISTEM / 'samba' / 'aile-kutusu.conf'}\n")
    sonuc = subprocess.run([testparm, "-s", str(tmp_path / "smb.conf")],
                           capture_output=True, text=True)
    assert sonuc.returncode == 0, sonuc.stderr
    assert "[print$]" in sonuc.stdout
    assert "[Filmler]" in sonuc.stdout and "[Diziler]" in sonuc.stdout
    assert "/srv/kutu/diziler" in sonuc.stdout


def _oku(ad):
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    cp.optionxform = str
    cp.read_string((SYSTEMD / ad).read_text())
    return cp


@pytest.mark.parametrize("ad", BIRIMLER)
def test_systemd_birimleri(ad):
    cp = _oku(ad)
    if ad.endswith(".service"):
        assert cp.get("Service", "ExecStart")
        if ad != "kutu-durum.service":
            assert cp.get("Unit", "RequiresMountsFor") == "/srv/kutu"
    else:
        assert cp.has_section("Timer")
        assert cp.get("Install", "WantedBy") == "timers.target"
    if ad == "kiwix.service":
        assert cp.get("Install", "WantedBy") == "multi-user.target"
        assert cp.get("Service", "User") == "kutu"
        assert "--urlRootLocation /wiki" in cp.get("Service", "ExecStart")
    if ad == "kutu-video.service":
        assert cp.get("Service", "Type") == "oneshot"
        assert cp.get("Service", "SuccessExitStatus") == "2"
        assert cp.get("Service", "CPUQuota") == "300%"
        assert cp.get("Service", "Nice") == "15"
        assert cp.get("Service", "IOSchedulingClass") == "idle"
        assert not cp.has_section("Install")
    if ad == "kutu-durum.service":
        assert cp.get("Service", "Type") == "oneshot"
        assert not cp.has_section("Install")


def test_jellyfin_dropin():
    cp = _oku("jellyfin.service.d/kutu.conf")
    assert cp.get("Unit", "RequiresMountsFor") == "/srv/kutu"
    assert cp.get("Service", "SupplementaryGroups") == "kutu"
    assert cp.get("Service", "EnvironmentFile") == "-/etc/aile-kutusu/jellyfin.env"
    assert not cp.has_option("Service", "Environment")
    env = (SISTEM / "jellyfin" / "jellyfin.env").read_text().splitlines()
    assert env == ["JELLYFIN_DATA_DIR=/srv/kutu/jellyfin/veri",
                   "JELLYFIN_CACHE_DIR=/srv/kutu/jellyfin/onbellek",
                   "JELLYFIN_LOG_DIR=/srv/kutu/jellyfin/gunluk"]


def test_nginx_css_js_onbellek_tazelenir():
    metin = (SISTEM / "nginx" / "aile-kutusu.conf").read_text()
    blok = re.search(r"location ~\* \\\.\(css\|js\)\$ \{(.*?)\}", metin, re.S)
    assert blok, "css/js için location yok"
    assert 'add_header Cache-Control "no-cache";' in blok.group(1)
    # Düzenli ifade konumu vekil isteklerini (Kiwix/Jellyfin CSS/JS) yakalamasın
    assert "location ^~ /wiki/ {" in metin
    assert "location ^~ /jellyfin {" in metin


def test_nginx_yonlendirme_ve_proxy():
    metin = (SISTEM / "nginx" / "aile-kutusu.conf").read_text()
    assert "location = /jellyfin {\n        return 302 /jellyfin/;" in metin
    assert "location = /wiki {\n        return 302 /wiki/;" in metin
    proxyler = re.findall(r"proxy_pass\s+(\S+);", metin)
    assert sorted(proxyler) == ["http://127.0.0.1:8080", "http://127.0.0.1:8096"]


def test_kiwix_yeniden_deneme():
    cp = _oku("kiwix.service")
    assert cp.get("Unit", "StartLimitIntervalSec") == "0"
    assert cp.get("Service", "RestartSec") == "10"


def test_samba_fruit_ayarlari():
    metin = (SISTEM / "samba" / "aile-kutusu.conf").read_text()
    assert metin.count("vfs objects = catia fruit streams_xattr") == 3
    assert metin.count("fruit:nfs_aces = no") == 3
    assert metin.count("fruit:delete_empty_adfiles = yes") == 3


def test_diger_dosyalar():
    assert "address=/kutu.lan/10.42.0.1" in (SISTEM / "dnsmasq/kutu.conf").read_text()
    cp = configparser.ConfigParser()
    cp.read_string((SISTEM / "journald/kutu.conf").read_text())
    assert cp.get("Journal", "Storage") == "volatile"
    assert (SISTEM / "tmpfiles/aile-kutusu.conf").read_text().split()[:5] == [
        "d", "/run/aile-kutusu", "0775", "root", "kutu"]


def test_kabuk_betikleri():
    shellcheck = _arac("shellcheck")
    betikler = sorted(KOK.glob("*.sh"))
    assert betikler
    sonuc = subprocess.run([shellcheck, "-S", "warning", *map(str, betikler)],
                           capture_output=True, text=True)
    assert sonuc.returncode == 0, sonuc.stdout
