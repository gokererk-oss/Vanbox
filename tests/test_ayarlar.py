from pathlib import Path

import pytest

from kutu.ayarlar import Ayarlar, disk_bagli_mi, profil, yukle


def test_varsayilanlar(tmp_path, monkeypatch):
    monkeypatch.delenv("KUTU_AYAR", raising=False)
    a = yukle(tmp_path / "yok.conf")
    assert a.kok == Path("/srv/kutu")
    assert a.wifi_bant == "a"
    assert a.wifi_adi == "VanBox"
    assert a.video_durum == Path("/srv/kutu/.video-durum.json")


def test_dosyadan_okur(tmp_path):
    f = tmp_path / "a.conf"
    f.write_text('# yorum\nKOK="/tmp/x"\nFOO=1\nWIFI_ADI=Ev\nZIM_YEDEK_GB=9\n', encoding="utf-8")
    a = yukle(f)
    assert a.kok == Path("/tmp/x")
    assert a.zim == Path("/tmp/x/zim")
    assert a.filmler == Path("/tmp/x/filmler")
    assert a.diziler == Path("/tmp/x/diziler")
    assert a.rehberler == Path("/tmp/x/rehberler")
    assert a.wifi_adi == "Ev"
    assert a.zim_yedek_gb == 9


def test_ortam_degiskeni(tmp_path, monkeypatch):
    f = tmp_path / "b.conf"
    f.write_text("KOK=/tmp/y\n", encoding="utf-8")
    monkeypatch.setenv("KUTU_AYAR", str(f))
    assert yukle().kok == Path("/tmp/y")


def test_hatali_sayi(tmp_path):
    f = tmp_path / "c.conf"
    f.write_text("ZIM_YEDEK_GB=abc\n", encoding="utf-8")
    with pytest.raises(ValueError, match="ZIM_YEDEK_GB"):
        yukle(f)


def test_disk_kontrolu(tmp_path, monkeypatch):
    a = Ayarlar(kok=tmp_path)
    monkeypatch.setenv("KUTU_DISK_KONTROL", "0")
    assert disk_bagli_mi(a)
    monkeypatch.delenv("KUTU_DISK_KONTROL")
    assert not disk_bagli_mi(a)


def test_profil_pi3_varsayilan():
    p = profil(Ayarlar())
    assert Ayarlar().cihaz == "pi3"
    assert p.kisa_kenar_siniri == 736
    assert "h264_v4l2m2m" in p.kodlayici
    assert p.yedek_kodlayici is not None


def test_profil_pi5(tmp_path):
    f = tmp_path / "a.conf"
    f.write_text("CIHAZ=pi5\n", encoding="utf-8")
    p = profil(yukle(f))
    assert p.kisa_kenar_siniri == 1088
    assert "libx264" in p.kodlayici
    assert p.yedek_kodlayici is None


@pytest.mark.parametrize("deger", ["pi4", '""'])
def test_bilinmeyen_cihaz(tmp_path, deger):
    f = tmp_path / "a.conf"
    f.write_text(f"CIHAZ={deger}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="CIHAZ"):
        yukle(f)


def test_kodlayici_ortam_degiskeni(monkeypatch):
    monkeypatch.setenv("KUTU_KODLAYICI", "libx264")
    assert profil(Ayarlar()).kodlayici == ("-c:v", "libx264")
    monkeypatch.setenv("KUTU_KODLAYICI", "-c:v,libx264,-preset,ultrafast")
    assert profil(Ayarlar()).kodlayici == ("-c:v", "libx264", "-preset",
                                           "ultrafast")
