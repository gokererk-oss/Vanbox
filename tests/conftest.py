import pytest

from kutu.ayarlar import Ayarlar


@pytest.fixture
def ayarlar(tmp_path, monkeypatch) -> Ayarlar:
    monkeypatch.setenv("KUTU_DISK_KONTROL", "0")
    kok = tmp_path / "kutu"
    calisma = tmp_path / "calisma"
    kok.mkdir()
    calisma.mkdir()
    return Ayarlar(kok=kok, calisma=calisma, cihaz="pi5")


@pytest.fixture
def ornek_video(tmp_path):
    """ffmpeg ile küçük örnek klipler üreten fabrika."""
    import shutil
    import subprocess

    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg kurulu değil")
    kodlayicilar = subprocess.run(
        ["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True
    ).stdout
    sayac = [0]

    def uret(ad="x.mkv", kodek="libx264", piksel="yuv420p", boyut="1920x1080",
             sure=2, kapak=False, mov_text=False):
        if kodek not in kodlayicilar:
            pytest.skip(f"ffmpeg {kodek} kodlayıcısını desteklemiyor")
        sayac[0] += 1
        calisma = tmp_path / f"ornek{sayac[0]}"
        calisma.mkdir()
        hedef = calisma / ad
        girdiler = ["-f", "lavfi", "-i", f"testsrc=size={boyut}:rate=10:duration={sure}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={sure}"]
        eslem = []
        sonra = []
        if kapak:
            resim = calisma / "kapak.jpg"
            subprocess.run(
                ["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "lavfi",
                 "-i", "testsrc=size=64x64:rate=1:duration=1", "-frames:v", "1", str(resim)],
                check=True)
            girdiler = ["-i", str(resim)] + girdiler
            eslem = ["-map", "0:v", "-map", "1:v", "-map", "2:a"]
            sonra = ["-c:v:0", "copy", "-disposition:v:0", "attached_pic"]
            video_secici = "-c:v:1"
            secici_ek = ":v:1"
        else:
            eslem = ["-map", "0:v", "-map", "1:a"]
            video_secici = "-c:v"
            secici_ek = ""
        if mov_text:
            altyazi = calisma / "alt.srt"
            altyazi.write_text("1\n00:00:00,000 --> 00:00:01,000\nMerhaba\n", encoding="utf-8")
            girdiler += ["-i", str(altyazi)]
            eslem += ["-map", f"{3 if kapak else 2}:0"]
            sonra += ["-c:s", "mov_text"]
        komut = ["ffmpeg", "-nostdin", "-y", "-v", "error", *girdiler, *eslem,
                 video_secici, kodek, f"-pix_fmt{secici_ek}", piksel]
        if kodek in ("libx264", "libx265"):
            komut += ["-preset", "ultrafast"]
        komut += ["-c:a", "aac", *sonra, str(hedef)]
        sonuc = subprocess.run(komut, capture_output=True, text=True)
        if sonuc.returncode != 0:
            pytest.skip(f"örnek video üretilemedi: {sonuc.stderr.strip()[-200:]}")
        return hedef

    return uret
