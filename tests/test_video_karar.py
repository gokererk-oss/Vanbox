import json
import subprocess
from pathlib import Path

import pytest

from kutu.ayarlar import Ayarlar, profil
from kutu.video import (
    Inceleme, VideoHatasi, ffmpeg_komutu, hedef_adi, incele, karar,
)

PI5 = profil(Ayarlar(cihaz="pi5"))
PI3 = profil(Ayarlar(cihaz="pi3"))


def test_h264_1080p_dokunulmaz(ornek_video):
    i = incele(ornek_video("a.mkv"))
    assert (i.kodek, i.piksel, i.yukseklik) == ("h264", "yuv420p", 1080)
    assert karar(i, PI5) == "dokunma"


def test_hevc_donusturulur(ornek_video):
    i = incele(ornek_video("a.mkv", kodek="libx265", boyut="320x240"))
    assert i.kodek == "hevc"
    assert karar(i, PI5) == "donustur"


def test_10bit_h264_donusturulur(ornek_video):
    i = incele(ornek_video("a.mkv", piksel="yuv420p10le", boyut="320x240"))
    assert i.kodek == "h264"
    assert karar(i, PI5) == "donustur"


def _sahte(yukseklik, kodek="h264", piksel="yuv420p"):
    return Inceleme(0, kodek, piksel, yukseklik * 16 // 9, yukseklik, 10.0, [])


def test_4k_donusturulur_ve_olceklenir():
    i = _sahte(2160)
    assert karar(i, PI5) == "donustur"
    komut = ffmpeg_komutu(Path("a.mkv"), Path("b.mkv"), i, PI5)
    assert "scale=-2:1080" in komut
    assert "-vf" not in ffmpeg_komutu(Path("a.mkv"), Path("b.mkv"), _sahte(1080, "hevc"), PI5)


def test_sinir_degerleri():
    assert karar(_sahte(1088), PI5) == "dokunma"
    assert karar(_sahte(1089), PI5) == "donustur"
    assert karar(_sahte(720, piksel="yuvj420p"), PI5) == "dokunma"
    assert karar(_sahte(720, piksel="yuv444p"), PI5) == "donustur"


def test_kapak_resmi_atlanir(ornek_video):
    # mp4 kapak resmini gerçek attached_pic akışı olarak saklar (mkv saklamaz).
    i = incele(ornek_video("k.mp4", kapak=True, boyut="320x240"))
    assert i.kodek == "h264"
    assert i.piksel == "yuv420p"


def test_kapak_resmi_birinci_akis_ise_atlanir(tmp_path, monkeypatch):
    # Kapak resmi (mjpeg, attached_pic) birinci, H.264 ikinci akış.
    veri = {"streams": [
        {"index": 0, "codec_type": "video", "codec_name": "mjpeg",
         "pix_fmt": "yuvj420p", "width": 600, "height": 600,
         "disposition": {"attached_pic": 1}},
        {"index": 1, "codec_type": "video", "codec_name": "h264",
         "pix_fmt": "yuv420p", "width": 1920, "height": 1080,
         "disposition": {"attached_pic": 0}},
        {"index": 2, "codec_type": "audio", "codec_name": "aac"},
    ], "format": {"duration": "12.5"}}

    def sahte_calistir(komut, **kw):
        return subprocess.CompletedProcess(komut, 0, json.dumps(veri), "")

    monkeypatch.setattr(subprocess, "run", sahte_calistir)
    i = incele(tmp_path / "k.mkv")
    assert i.akis_indeksi == 1
    assert i.kodek == "h264"
    assert i.sure == 12.5


def test_mov_text_srt_olur(ornek_video):
    dosya = ornek_video("s.mp4", mov_text=True, boyut="320x240", kodek="libx265")
    i = incele(dosya)
    assert "mov_text" in i.altyazi_kodekleri
    komut = ffmpeg_komutu(dosya, hedef_adi(dosya), i, PI5)
    assert komut[komut.index("-c:s") + 1] == "srt"


def test_komut_gercekten_calisir(ornek_video, tmp_path):
    kaynak = ornek_video("h.mkv", kodek="libx265", boyut="320x240")
    hedef = tmp_path / "cikti.mkv"
    i = incele(kaynak)
    subprocess.run(ffmpeg_komutu(kaynak, hedef, i, PI5), check=True, capture_output=True)
    c = incele(hedef)
    assert (c.kodek, c.piksel) == ("h264", "yuv420p")
    ses = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
         "stream=codec_name", "-of", "csv=p=0", str(hedef)],
        capture_output=True, text=True, check=True).stdout.strip()
    assert ses != ""


def test_turkce_ve_ozel_karakterli_ad(ornek_video):
    kaynak = ornek_video('Esaretin Bedeli (1994) – "Özel".mp4', kodek="libx265", boyut="320x240")
    hedef = hedef_adi(kaynak)
    assert hedef.name == 'Esaretin Bedeli (1994) – "Özel".mkv'
    i = incele(kaynak)
    subprocess.run(ffmpeg_komutu(kaynak, hedef, i, PI5), check=True, capture_output=True)
    assert incele(hedef).kodek == "h264"


def test_video_akisi_yoksa_hata(tmp_path):
    dosya = tmp_path / "ses.mka"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                    "sine=duration=1", str(dosya)], check=True)
    with pytest.raises(VideoHatasi):
        incele(dosya)


def test_ffprobe_hatasi(tmp_path):
    dosya = tmp_path / "bozuk.mkv"
    dosya.write_bytes(b"degil")
    with pytest.raises(VideoHatasi):
        incele(dosya)


def test_dikey_telefon_videosu_dokunulmaz():
    dikey = Inceleme(0, "h264", "yuv420p", 1080, 1920, 10.0, [])
    assert karar(dikey, PI5) == "dokunma"
    assert karar(Inceleme(0, "h264", "yuv420p", 1088, 1920, 10.0, []), PI5) == "dokunma"
    assert karar(Inceleme(0, "h264", "yuv420p", 1089, 1940, 10.0, []), PI5) == "donustur"


def test_dikey_4k_kisa_kenar_1080_olur():
    dikey = Inceleme(0, "h264", "yuv420p", 2160, 3840, 10.0, [])
    assert karar(dikey, PI5) == "donustur"
    komut = ffmpeg_komutu(Path("a.mp4"), Path("b.mkv"), dikey, PI5)
    assert komut[komut.index("-vf") + 1] == "scale=1080:-2"
    # dikey 1080x1920 HEVC ölçeklenmez
    hevc = Inceleme(0, "hevc", "yuv420p", 1080, 1920, 10.0, [])
    assert "-vf" not in ffmpeg_komutu(Path("a.mp4"), Path("b.mkv"), hevc, PI5)


def _pi3(yukseklik, kodek="h264", piksel="yuv420p", bit=None, genislik=None):
    return Inceleme(0, kodek, piksel, genislik or yukseklik * 16 // 9,
                    yukseklik, 10.0, [], bit)


def test_pi3_kararlar():
    assert karar(_pi3(720, bit=3_000_000), PI3) == "dokunma"
    assert karar(_pi3(1080), PI3) == "donustur"
    assert karar(Inceleme(0, "h264", "yuv420p", 720, 1280, 10.0, [], 2_000_000),
                 PI3) == "dokunma"
    assert karar(_pi3(720, bit=8_000_000), PI3) == "donustur"
    assert karar(_pi3(720, bit=4_000_000), PI3) == "dokunma"
    assert karar(_pi3(720, kodek="hevc"), PI3) == "donustur"


def test_pi3_komut():
    komut = ffmpeg_komutu(Path("a.mkv"), Path("b.mkv"), _pi3(1080), PI3)
    assert "scale=-2:720" in komut
    assert "h264_v4l2m2m" in komut
    assert komut[komut.index("-g") + 1] == "60"
    # h264_v4l2m2m'in "high" adlı seçeneği yok; sayısal FF_PROFILE_H264_HIGH.
    assert komut[komut.index("-profile:v") + 1] == "100"
    assert komut[komut.index("-b:v") + 1] == "2500k"
    # Yazılım çözme iş parçacığı sınırı girdiden önce (1 GB bellek).
    assert komut[:komut.index("-i")] == ["ffmpeg", "-nostdin", "-y", "-threads", "2"]
    assert komut[komut.index("-pix_fmt") + 1] == "yuv420p"
    dikey = Inceleme(0, "h264", "yuv420p", 1080, 1920, 10.0, [])
    komut = ffmpeg_komutu(Path("a.mkv"), Path("b.mkv"), dikey, PI3)
    assert komut[komut.index("-vf") + 1] == "scale=720:-2"
    yedek = ffmpeg_komutu(Path("a.mkv"), Path("b.mkv"), _pi3(1080), PI3,
                          yedek=True)
    assert "libx264" in yedek and "ultrafast" in yedek
    assert "h264_v4l2m2m" not in yedek
    assert yedek[:yedek.index("-i")] == ["ffmpeg", "-nostdin", "-y", "-threads", "2"]


def test_pi5_komut_main_ile_ayni():
    """Pi 5 komutunda çözme sınırı yok; girdiden önceki kısım main ile aynı."""
    assert PI5.cozme_argumanlari == ()
    komut = ffmpeg_komutu(Path("a.mkv"), Path("b.mkv"), _sahte(2160), PI5)
    assert "-threads" not in komut
    assert komut[:komut.index("-i")] == ["ffmpeg", "-nostdin", "-y"]


def _kodlayici_var(ad):
    import shutil
    if not shutil.which("ffmpeg"):
        return False
    s = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                       capture_output=True, text=True)
    return f" {ad} " in s.stdout


@pytest.mark.skipif(not _kodlayici_var("h264_v4l2m2m"),
                    reason="ffmpeg ya da h264_v4l2m2m yok")
def test_pi3_kodlayici_argumanlari_ffmpeg_kabul_eder():
    """Seçenekler kodlayıcıya geçerli: aygıt yoksa yalnız aygıt hatası çıkar."""
    s = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", *PI3.cozme_argumanlari,
         "-f", "lavfi", "-i", "testsrc=d=1:s=320x240", *PI3.kodlayici,
         "-pix_fmt", "yuv420p", "-f", "null", "-"],
        capture_output=True, text=True, timeout=60)
    for hata in ("Error setting option", "Unrecognized option",
                 "Unable to parse option"):
        assert hata not in s.stderr, s.stderr


def test_bit_hizi_yoksa_yalniz_cozunurluk():
    assert karar(_pi3(720, bit=None), PI3) == "dokunma"
    assert karar(_pi3(1080, bit=None), PI3) == "donustur"


def test_incele_bit_hizini_okur(ornek_video):
    i = incele(ornek_video("a.mkv", boyut="320x240"))
    assert isinstance(i.bit_hizi, int) and i.bit_hizi > 0


def _sahte_probe(monkeypatch, tmp_path, akis_bit, format_bit):
    akis = {"index": 0, "codec_type": "video", "codec_name": "h264",
            "pix_fmt": "yuv420p", "width": 1280, "height": 720}
    if akis_bit is not None:
        akis["bit_rate"] = akis_bit
    bicim = {"duration": "1"}
    if format_bit is not None:
        bicim["bit_rate"] = format_bit
    veri = {"streams": [akis], "format": bicim}
    monkeypatch.setattr(subprocess, "run", lambda komut, **kw:
                        subprocess.CompletedProcess(komut, 0, json.dumps(veri), ""))
    return incele(tmp_path / "k.mkv")


def test_bit_hizi_akis_oncelikli(monkeypatch, tmp_path):
    assert _sahte_probe(monkeypatch, tmp_path, "1000", "2000").bit_hizi == 1000


def test_bit_hizi_formata_duser(monkeypatch, tmp_path):
    assert _sahte_probe(monkeypatch, tmp_path, None, "2000").bit_hizi == 2000


def test_bit_hizi_yok_ya_da_sayi_degil(monkeypatch, tmp_path):
    assert _sahte_probe(monkeypatch, tmp_path, None, None).bit_hizi is None
    assert _sahte_probe(monkeypatch, tmp_path, "N/A", "x").bit_hizi is None
