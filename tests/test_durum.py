import json
import os
import struct
import subprocess
import sys
from dataclasses import replace

from kutu import durum
from kutu.ayarlar import Ayarlar, profil

KOK_DIZIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_throttled_coz():
    assert durum.throttled_coz(0x50005) == {
        "simdi_dusuk": True, "daha_once_dusuk": True,
        "simdi_kisildi": True, "daha_once_kisildi": True}
    assert not any(durum.throttled_coz(0).values())


def test_adaptor_5a(tmp_path):
    yol = tmp_path / "max_current"
    yol.write_bytes(struct.pack(">I", 5000))
    assert durum.adaptor_5a_mi(yol) is True
    yol.write_bytes(struct.pack(">I", 3000))
    assert durum.adaptor_5a_mi(yol) is False
    assert durum.adaptor_5a_mi(tmp_path / "yok") is None


def test_usb_hizi_sahte_sysfs(tmp_path):
    disk = tmp_path / "devices/usb2/2-1/2-1:1.0/host0/block/sda"
    disk.mkdir(parents=True)
    (tmp_path / "devices/usb2/2-1/speed").write_text("5000\n")
    (disk / "sda1").mkdir()
    (disk / "sda1" / "partition").write_text("1\n")
    sinif = tmp_path / "class/block"
    sinif.mkdir(parents=True)
    (sinif / "sda").symlink_to(disk)
    assert durum.usb_hizi("sda", sys_kok=tmp_path) == 5000
    assert durum.usb_hizi("yok", sys_kok=tmp_path) is None


def test_kitaplari_oku(tmp_path):
    xml = tmp_path / "library.xml"
    xml.write_text(
        '<library version="20110515"><book id="1" '
        'path="/srv/kutu/zim/wikipedia_tr_all_maxi_2026-10.zim" '
        'title="Vikipedi" language="tur"/></library>', encoding="utf-8")
    k = durum.kitaplari_oku(xml)
    assert k == [{"ad": "wikipedia_tr_all_maxi_2026-10", "baslik": "Vikipedi",
                  "dil": "tur",
                  "url": "/wiki/content/wikipedia_tr_all_maxi_2026-10"}]
    assert durum.kitaplari_oku(tmp_path / "yok.xml") == []

PI5 = profil(Ayarlar(cihaz="pi5"))
PI3 = profil(Ayarlar(cihaz="pi3"))


def _temel():
    return {
        "disk": {"bagli": True, "toplam": 100, "bos": 50, "yuzde_dolu": 50},
        "sicaklik": 50.0,
        "voltaj": {"simdi_dusuk": False, "daha_once_dusuk": False,
                   "simdi_kisildi": False, "daha_once_kisildi": False},
        "adaptor_5a": True, "ssd_usb_mbps": 5000, "ssd_yipranma": 10,
        "servisler": {"kiwix": True, "jellyfin": True, "nginx": True,
                      "smbd": True},
        "video": {"hatalar": []},
    }


def test_disk_yok_uyarisi():
    d = _temel()
    d["disk"] = {"bagli": False, "toplam": None, "bos": None,
                 "yuzde_dolu": None}
    assert durum.uyarilari_uret(d, PI5) == [
        "Disk bulunamadı. SSD takılı mı? Takılıysa kutuyu yeniden başlatın."]


def test_uyari_yok():
    assert durum.uyarilari_uret(_temel(), PI5) == []


def test_uyari_metinleri():
    d = _temel()
    d["disk"]["yuzde_dolu"] = 93
    d["voltaj"]["daha_once_dusuk"] = True
    d["adaptor_5a"] = False
    d["ssd_usb_mbps"] = 480
    d["sicaklik"] = 81.4
    d["servisler"] = {"kiwix": False, "jellyfin": False, "nginx": False,
                      "smbd": False}
    d["video"] = {"hatalar": ["a", "b"]}
    d["ssd_yipranma"] = 85
    assert durum.uyarilari_uret(d, PI5) == [
        "Disk dolmak üzere (%93 dolu).",
        "Güç yetersiz (düşük voltaj). Resmi 27 W adaptörü kullanın.",
        "Adaptör 5 A bildirmiyor; SSD'ye yeterli güç gitmeyebilir.",
        "SSD yavaş porta takılı. Mavi (USB 3) porta takın.",
        "Kutu çok ısındı (81 °C). Havalandırmayı kontrol edin.",
        "Vikipedi (Kiwix) çalışmıyor.",
        "Filmler (Jellyfin) çalışmıyor.",
        "Web sunucusu çalışmıyor.",
        "Ağ klasörleri (Samba) çalışmıyor.",
        "2 video hazırlanamadı.",
        "SSD yıpranmış (%85). Yedeğini alıp değiştirmeyi düşünün.",
    ]


def test_topla_komutlar_yokken(ayarlar, tmp_path, monkeypatch):
    bos = tmp_path / "bosbin"
    bos.mkdir()
    monkeypatch.setenv("PATH", str(bos))
    d = durum.topla(ayarlar, sys_kok=tmp_path / "sahte-sys")
    assert d["sicaklik"] is None
    assert d["voltaj"] is None
    assert d["ssd_usb_mbps"] is None
    assert d["ssd_yipranma"] is None
    assert d["servisler"] == {"kiwix": None, "jellyfin": None,
                              "nginx": None, "smbd": None}
    assert d["video"] is None
    assert d["kitaplar"] == []
    assert d["disk"]["bagli"] is True
    assert d["disk"]["toplam"] > 0
    assert d["wifi_adi"] == "VanBox"
    assert d["uyarilar"] == []


def _sahte_bin(tmp_path, monkeypatch):
    b = tmp_path / "sahtebin"
    b.mkdir()
    for ad, govde in {
        "vcgencmd": 'case "$1" in measure_temp) echo "temp=48.2\'C";; '
                    'get_throttled) echo "throttled=0x50005";; esac',
        "systemctl": 'case "$2" in kiwix) echo active;; *) echo inactive; '
                     'exit 3;; esac',
    }.items():
        p = b / ad
        p.write_text("#!/bin/sh\n" + govde + "\n")
        p.chmod(0o755)
    monkeypatch.setenv("PATH", str(b))


def test_topla_sahte_komutlar(ayarlar, tmp_path, monkeypatch):
    _sahte_bin(tmp_path, monkeypatch)
    d = durum.topla(ayarlar, sys_kok=tmp_path / "sahte-sys")
    assert d["sicaklik"] == 48.2
    assert d["voltaj"]["simdi_dusuk"] is True
    assert d["servisler"]["kiwix"] is True
    assert d["servisler"]["nginx"] is False
    assert "Web sunucusu çalışmıyor." in d["uyarilar"]


def test_sicaklik_sysfs_yedegi(ayarlar, tmp_path, monkeypatch):
    bos = tmp_path / "bosbin"
    bos.mkdir()
    monkeypatch.setenv("PATH", str(bos))
    t = tmp_path / "sys/class/thermal/thermal_zone0"
    t.mkdir(parents=True)
    (t / "temp").write_text("52000\n")
    d = durum.topla(ayarlar, sys_kok=tmp_path / "sys")
    assert d["sicaklik"] == 52.0


def test_video_json_okunur(ayarlar):
    v = {"bekleyen": 2, "isleniyor": None, "duraklatildi_voltaj": False,
         "hatalar": []}
    (ayarlar.calisma / "video.json").write_text(json.dumps(v))
    assert durum.topla(ayarlar)["video"] == v


def test_yaz_atomik_json_ve_gecersiz_utf8(ayarlar):
    ham = "film-\udce9.mkv"  # surrogateescape ile okunmuş bozuk bayt
    (ayarlar.calisma / "video.json").write_bytes(
        json.dumps({"bekleyen": 0, "isleniyor": None,
                    "duraklatildi_voltaj": False, "hatalar": [ham]},
                   ensure_ascii=False).encode("utf-8", "surrogateescape"))
    durum.yaz(ayarlar)
    metin = (ayarlar.calisma / "durum.json").read_bytes().decode("utf-8")
    d = json.loads(metin)
    assert d["video"]["hatalar"] == ["film-�.mkv"]
    assert "1 video hazırlanamadı." in d["uyarilar"]
    assert not [p for p in ayarlar.calisma.iterdir() if p.name.endswith(".tmp")]


def test_metin_cikis_kodu(ayarlar, capsys, monkeypatch):
    monkeypatch.setattr(durum, "yukle", lambda: ayarlar)
    monkeypatch.setattr(durum, "disk_bagli_mi", lambda a: False)
    assert durum.main(["metin"]) == 1
    cikti = capsys.readouterr().out
    assert "Disk bulunamadı" in cikti
    monkeypatch.setattr(durum, "disk_bagli_mi", lambda a: True)
    d = durum.topla(ayarlar)
    d["uyarilar"] = []
    monkeypatch.setattr(durum, "topla", lambda a: d)
    assert durum.main(["metin"]) == 0


def test_durum_sh_shellcheck():
    import shutil
    import pytest
    if not shutil.which("shellcheck"):
        pytest.skip("shellcheck kurulu değil")
    yol = os.path.join(KOK_DIZIN, "durum.sh")
    assert subprocess.run(["shellcheck", "-S", "warning", yol]).returncode == 0


def _betik(dizin, ad, govde):
    dizin.mkdir(exist_ok=True)
    p = dizin / ad
    p.write_text("#!/bin/sh\n" + govde + "\n")
    p.chmod(0o755)


def _sahte_sysfs(tmp_path, disk="sda", bolum="sda1", hiz="5000"):
    aygit = tmp_path / "sys/devices/usb2/2-1/host0/block" / disk
    aygit.mkdir(parents=True)
    (tmp_path / "sys/devices/usb2/2-1/speed").write_text(hiz + "\n")
    (aygit / bolum).mkdir()
    (aygit / bolum / "partition").write_text("1\n")
    sinif = tmp_path / "sys/class/block"
    sinif.mkdir(parents=True)
    (sinif / disk).symlink_to(aygit)
    (sinif / bolum).symlink_to(aygit / bolum)
    return tmp_path / "sys"


def test_ana_disk_ve_usb_hizi_baglantisi(ayarlar, tmp_path, monkeypatch):
    sys_kok = _sahte_sysfs(tmp_path, hiz="480")
    b = tmp_path / "bin"
    _betik(b, "findmnt", 'echo /dev/sda1')
    monkeypatch.setenv("PATH", str(b))
    assert durum._ana_disk(ayarlar, sys_kok) == "sda"
    assert durum.topla(ayarlar, sys_kok=sys_kok)["ssd_usb_mbps"] == 480
    _betik(b, "findmnt", 'echo tmpfs')
    assert durum._ana_disk(ayarlar, sys_kok) is None
    _betik(b, "findmnt", 'echo /dev/sdz9')
    assert durum._ana_disk(ayarlar, sys_kok) is None


def test_ana_disk_nvme_bolumu(ayarlar, tmp_path, monkeypatch):
    sys_kok = _sahte_sysfs(tmp_path, "nvme0n1", "nvme0n1p1")
    b = tmp_path / "bin"
    _betik(b, "findmnt", 'echo /dev/nvme0n1p1')
    monkeypatch.setenv("PATH", str(b))
    assert durum._ana_disk(ayarlar, sys_kok) == "nvme0n1"


def _smart(tmp_path, monkeypatch, cikti):
    b = tmp_path / "sbin"
    _betik(b, "smartctl", f"echo '{cikti}'\nexit 4")
    monkeypatch.setenv("PATH", str(b))


def test_yipranma_nvme(tmp_path, monkeypatch):
    _smart(tmp_path, monkeypatch,
           '{"nvme_smart_health_information_log":{"percentage_used":17}}')
    assert durum._yipranma("nvme0n1") == 17


def test_yipranma_ata(tmp_path, monkeypatch):
    _smart(tmp_path, monkeypatch,
           '{"ata_smart_attributes":{"table":[{"id":9,"value":99},'
           '{"id":231,"value":88}]}}')
    assert durum._yipranma("sda") == 12


def test_yipranma_bozuk_json_ve_bos(tmp_path, monkeypatch):
    _smart(tmp_path, monkeypatch, "bu json degil")
    assert durum._yipranma("sda") is None
    _smart(tmp_path, monkeypatch, "{}")
    assert durum._yipranma("sda") is None


def test_temizle_tek_basina_vekil():
    assert durum._temizle(["a\ud800b", {"k\ud800": "\udce9"}]) == [
        "a?b", {"k?": "\ufffd"}]


def test_servis_bos_cikti_bilinmiyor(tmp_path, monkeypatch):
    b = tmp_path / "bin"
    _betik(b, "systemctl", "exit 1")
    monkeypatch.setenv("PATH", str(b))
    assert durum._servis("nginx") is None


def test_disk_yuzdesi_df_gibi(ayarlar, monkeypatch):
    class K:
        f_frsize = 4096
        f_blocks = 1000
        f_bfree = 100   # root'a ayrılmış blok dahil boş
        f_bavail = 50
    monkeypatch.setattr(durum.os, "statvfs", lambda y: K)
    d = durum._disk_bilgisi(ayarlar)
    assert d["toplam"] == 1000 * 4096
    assert d["bos"] == 50 * 4096
    assert d["yuzde_dolu"] == round(100 * 900 / 950)


def test_metin_hazirlanamayan_videolari_listeler():
    d = _temel()
    d["video"] = {"hatalar": [
        "filmler/bozuk.mkv: Dosya incelenemedi (bozuk.mkv): EBML\nikinci satır",
        "diziler/D/S01/b.mp4: aynı adlı mkv zaten var"]}
    d["uyarilar"] = durum.uyarilari_uret(d, PI5)
    satirlar = durum.metin(d).splitlines()
    i = satirlar.index("- 2 video hazırlanamadı.")
    assert satirlar[i + 1:i + 3] == [
        "    filmler/bozuk.mkv: Dosya incelenemedi (bozuk.mkv): EBML",
        "    diziler/D/S01/b.mp4: aynı adlı mkv zaten var"]
    assert "ikinci satır" not in durum.metin(d)


def test_harita_alani(ayarlar):
    assert durum.topla(ayarlar)["harita"] == {"var": False, "tarih": None}
    ayarlar.harita.mkdir()
    (ayarlar.harita / "turkiye.pmtiles.part").write_bytes(b"yarim")
    assert durum.topla(ayarlar)["harita"] == {"var": False, "tarih": None}
    (ayarlar.harita / "turkiye.pmtiles").write_bytes(b"x")
    assert durum.topla(ayarlar)["harita"] == {"var": True, "tarih": None}
    (ayarlar.harita / "bilgi.json").write_text(json.dumps(
        {"yapim": "20261215.pmtiles", "tarih": "2026-12-15", "boyut": 1}))
    d = durum.topla(ayarlar)
    assert d["harita"] == {"var": True, "tarih": "2026-12-15"}
    assert d["uyarilar"] == [] or all("harita" not in u.lower() for u in d["uyarilar"])
    (ayarlar.harita / "bilgi.json").write_text("bozuk")
    assert durum.topla(ayarlar)["harita"] == {"var": True, "tarih": None}


def test_harita_disk_bagli_degilse_yok(tmp_path, monkeypatch):
    monkeypatch.delenv("KUTU_DISK_KONTROL", raising=False)
    from kutu.ayarlar import Ayarlar
    kok = tmp_path / "kutu"
    (kok / "harita").mkdir(parents=True)
    (kok / "harita" / "turkiye.pmtiles").write_bytes(b"x")
    a = Ayarlar(kok=kok, calisma=tmp_path / "calisma")
    assert durum.topla(a, sys_kok=tmp_path)["harita"] == {"var": False, "tarih": None}


def test_pi3_usb_ve_voltaj():
    d = _temel()
    d["ssd_usb_mbps"] = 480
    d["adaptor_5a"] = None
    assert durum.uyarilari_uret(d, PI3) == []
    d["ssd_usb_mbps"] = 12
    assert durum.uyarilari_uret(d, PI3) == [
        "SSD yavaş bağlantıda. Başka bir USB portu ya da kablo deneyin."]
    d = _temel()
    d["voltaj"]["simdi_dusuk"] = True
    assert durum.uyarilari_uret(d, PI3) == [
        "Güç yetersiz (düşük voltaj). Resmi 5 V / 2,5 A adaptörü kullanın."]


def test_pi3_adaptor_toplanmaz(ayarlar):
    assert durum.topla(replace(ayarlar, cihaz="pi3"))["adaptor_5a"] is None
