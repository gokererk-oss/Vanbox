import fcntl
import json
import os
import shutil
import time
from dataclasses import replace

import pytest

from kutu import video
from kutu.ayarlar import Ayarlar


class Sahte:
    """Sahte saat, voltaj ve Jellyfin yenileme."""

    def __init__(self, voltaj=False):
        self.t = time.time()
        self.voltaj_degeri = voltaj
        self.yenileme = 0

    def simdi(self):
        return self.t

    def voltaj(self):
        return self.voltaj_degeri

    def yenile(self, a):
        self.yenileme += 1
        return True

    def tara(self, a, **kw):
        return video.tara(a, simdi=self.simdi, voltaj=self.voltaj,
                          yenile=self.yenile, yoklama_araligi=0.05, **kw)

    def olgun_tara(self, a):
        """Dosyayı gözlemle, 61 sn sonra yeniden tara."""
        self.tara(a)
        self.t += 61
        return self.tara(a)


def durum(a):
    return json.loads(a.video_durum.read_text(encoding="utf-8", errors="surrogateescape"))


def yerlestir(a, ornek, ad, **kw):
    kaynak = ornek(ad, boyut="320x240", **kw)
    a.filmler.mkdir(parents=True, exist_ok=True)
    hedef = a.filmler / ad
    shutil.move(str(kaynak), hedef)
    return hedef


def test_kopyalanan_dosya_beklenir(ayarlar, ornek_video):
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4", kodek="libx265")
    s.tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "gozlemde"
    with open(dosya, "ab") as f:
        f.write(b"\0" * 1024)
    s.t += 61
    s.tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "gozlemde"
    assert dosya.exists()
    s.t += 61
    s.tara(ayarlar)
    d = durum(ayarlar)
    assert "filmler/film.mp4" not in d
    assert d["filmler/film.mkv"]["durum"] == "hazir"


def test_h264_dokunulmaz_ve_yenileme(ayarlar, ornek_video):
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4")
    once = dosya.read_bytes()
    s.olgun_tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "dokunma"
    assert dosya.read_bytes() == once
    assert s.yenileme == 1
    s.tara(ayarlar)
    assert s.yenileme == 1


def test_hevc_donusur_ve_mkv_olur(ayarlar, ornek_video):
    s = Sahte()
    yerlestir(ayarlar, ornek_video, "film.mp4", kodek="libx265")
    sonuc = s.olgun_tara(ayarlar)
    assert not (ayarlar.filmler / "film.mp4").exists()
    yeni = ayarlar.filmler / "film.mkv"
    assert yeni.exists()
    assert video.incele(yeni).kodek == "h264"
    d = durum(ayarlar)
    assert "filmler/film.mp4" not in d
    assert d["filmler/film.mkv"]["durum"] == "hazir"
    assert sonuc["isleniyor"] is None
    assert list(ayarlar.filmler.glob(".*kutu-tmp*")) == []
    assert s.yenileme == 1
    # sonraki taramada yeniden işlenmez
    s.tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mkv"]["durum"] == "hazir"


def test_bozuk_dosya_hata_ve_tekrar_yok(ayarlar, monkeypatch):
    s = Sahte()
    ayarlar.filmler.mkdir()
    bozuk = ayarlar.filmler / "bozuk.mkv"
    veri = os.urandom(4096)
    bozuk.write_bytes(veri)
    sonuc = s.olgun_tara(ayarlar)
    assert durum(ayarlar)["filmler/bozuk.mkv"]["durum"] == "hata"
    assert durum(ayarlar)["filmler/bozuk.mkv"]["mesaj"]
    assert sonuc["hatalar"]
    assert bozuk.read_bytes() == veri
    assert list(ayarlar.filmler.glob("*kutu-tmp*")) == []
    sayac = []
    orijinal_incele = video.incele
    monkeypatch.setattr(video, "incele", lambda d: sayac.append(d) or orijinal_incele(d))
    monkeypatch.setattr(video, "ffmpeg_komutu", lambda *a: sayac.append(a) or ["false"])
    s.t += 120
    s.tara(ayarlar)
    assert sayac == []
    assert durum(ayarlar)["filmler/bozuk.mkv"]["durum"] == "hata"


def test_ffmpeg_hatasi_son_satiri_ve_temizlik(ayarlar, ornek_video, monkeypatch):
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4", kodek="libx265")
    once = dosya.read_bytes()
    monkeypatch.setattr(
        video, "ffmpeg_komutu",
        lambda k, h, i, p, yedek=False: ["sh", "-c", f"echo ilk >&2; echo son hata >&2; echo > '{h}'; exit 1"])
    s.olgun_tara(ayarlar)
    d = durum(ayarlar)["filmler/film.mp4"]
    assert d["durum"] == "hata" and d["mesaj"] == "son hata"
    assert dosya.read_bytes() == once
    assert list(ayarlar.filmler.glob(".*kutu-tmp*")) == []


def test_ayni_adli_mkv_varsa_hata(ayarlar, ornek_video):
    s = Sahte()
    yerlestir(ayarlar, ornek_video, "film.mp4", kodek="libx265")
    (ayarlar.filmler / "film.mkv").write_bytes(b"baska")
    s.olgun_tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "hata"
    assert "aynı adlı mkv zaten var" in durum(ayarlar)["filmler/film.mp4"]["mesaj"]
    assert (ayarlar.filmler / "film.mkv").read_bytes() == b"baska"
    assert (ayarlar.filmler / "film.mp4").exists()


def test_voltaj_duraklatir(ayarlar, ornek_video):
    s = Sahte(voltaj=True)
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4", kodek="libx265")
    sonuc = s.olgun_tara(ayarlar)
    assert sonuc["duraklatildi_voltaj"] is True
    assert sonuc["bekleyen"] == 1
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "bekliyor"
    assert dosya.exists()
    # voltaj düzelince devam eder
    s.voltaj_degeri = False
    sonuc = s.tara(ayarlar)
    assert sonuc["duraklatildi_voltaj"] is False
    assert (ayarlar.filmler / "film.mkv").exists()


def test_voltaj_donusum_sirasinda_keser(ayarlar, ornek_video, monkeypatch):
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4", kodek="libx265")
    cevaplar = iter([False, True])
    s.voltaj = lambda: next(cevaplar, True)

    def komut(k, h, i, p, yedek=False):
        return ["sh", "-c", f"echo x > '{h}'; sleep 30"]

    monkeypatch.setattr(video, "ffmpeg_komutu", komut)
    t0 = time.monotonic()
    sonuc = s.olgun_tara(ayarlar)
    assert time.monotonic() - t0 < 10
    assert sonuc["duraklatildi_voltaj"] is True
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "bekliyor"
    assert dosya.exists()
    assert list(ayarlar.filmler.glob(".*kutu-tmp*")) == []


def test_gizli_ve_gecici_dosyalar_atlanir(ayarlar):
    ayarlar.filmler.mkdir()
    ayarlar.diziler.mkdir()
    for ad in ["._film.mkv", ".film.kutu-tmp.mkv", "film.mkv.part",
               "film.mkv.crdownload", ".gizli.mkv", "notlar.txt"]:
        (ayarlar.filmler / ad).write_bytes(b"x")
    (ayarlar.diziler / "Dizi" / "S01").mkdir(parents=True)
    gecerli = ayarlar.diziler / "Dizi" / "S01" / "b1.mkv"
    gecerli.write_bytes(b"x")
    (ayarlar.filmler / "gercek.mp4").write_bytes(b"x")
    assert sorted(video.adaylar(ayarlar)) == sorted([gecerli, ayarlar.filmler / "gercek.mp4"])


def test_rehberler_taranir(ayarlar, ornek_video):
    s = Sahte()
    kaynak = ornek_video("dugum.mp4", boyut="320x240", kodek="libx265")
    ayarlar.rehberler.mkdir(parents=True)
    shutil.move(str(kaynak), ayarlar.rehberler / "dugum.mp4")
    eski = ayarlar.rehberler / ".x.kutu-tmp.mkv"
    eski.write_bytes(b"x")
    s.olgun_tara(ayarlar)
    assert not eski.exists()
    assert not (ayarlar.rehberler / "dugum.mp4").exists()
    assert video.incele(ayarlar.rehberler / "dugum.mkv").kodek == "h264"
    assert durum(ayarlar)["rehberler/dugum.mkv"]["durum"] == "hazir"


def test_klasorler_yoksa_olusturulmaz(ayarlar):
    s = Sahte()
    sonuc = s.tara(ayarlar)
    assert sonuc["bekleyen"] == 0
    assert not ayarlar.filmler.exists() and not ayarlar.diziler.exists()
    assert not ayarlar.rehberler.exists()


def test_silinen_dosya_kaydi_kalkar(ayarlar, ornek_video):
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4")
    s.tara(ayarlar)
    assert "filmler/film.mp4" in durum(ayarlar)
    dosya.unlink()
    s.tara(ayarlar)
    assert durum(ayarlar) == {}
    assert s.yenileme == 1


def test_disk_bagli_degilse_tarama_yok(tmp_path, monkeypatch):
    monkeypatch.delenv("KUTU_DISK_KONTROL", raising=False)
    kok = tmp_path / "kok"
    kok.mkdir()
    a = Ayarlar(kok=kok, calisma=tmp_path / "calisma")
    assert video.calistir(a) == 2
    assert not (kok / "filmler").exists()
    assert not a.video_durum.exists()
    monkeypatch.setenv("KUTU_DISK_KONTROL", "1")
    assert video.calistir(a) == 2
    assert not a.video_durum.exists()


def test_ikinci_ornek_cikar(ayarlar, ornek_video):
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4")
    ayarlar.calisma.mkdir(exist_ok=True)
    with open(ayarlar.calisma / "video.kilit", "w") as kilit:
        fcntl.flock(kilit, fcntl.LOCK_EX | fcntl.LOCK_NB)
        s.tara(ayarlar)
        assert video.calistir(replace(ayarlar)) == 0
    assert not ayarlar.video_durum.exists()
    assert s.yenileme == 0
    assert dosya.exists()


@pytest.mark.parametrize("cikti,beklenen", [
    ("throttled=0x0", False),
    ("throttled=0x1", True),
    ("throttled=0x50005", True),
    ("throttled=0x50000", False),
    ("anlamsiz", False),
])
def test_voltaj_dusuk_mu(cikti, beklenen):
    assert video.voltaj_dusuk_mu(("echo", cikti)) is beklenen


def test_voltaj_komutu_yoksa_false():
    assert video.voltaj_dusuk_mu(("olmayan-komut-xyz",)) is False


def test_siradaki_dosya_degisirse_islenmez(ayarlar, ornek_video, monkeypatch):
    s = Sahte()
    yerlestir(ayarlar, ornek_video, "a.mp4", kodek="libx265")
    b = yerlestir(ayarlar, ornek_video, "b.mp4", kodek="libx265")
    s.tara(ayarlar)
    s.t += 61
    cagrilar = []

    def komut(k, h, i, p, yedek=False):
        cagrilar.append(k.name)
        return ["sh", "-c", f"echo x > '{h}'; echo yeni >> '{b}'"]

    monkeypatch.setattr(video, "ffmpeg_komutu", komut)
    s.tara(ayarlar)
    assert cagrilar == ["a.mp4"]
    d = durum(ayarlar)
    assert d["filmler/b.mp4"]["durum"] == "gozlemde"
    assert b.exists()


def test_kaynak_donusum_sirasinda_degisirse_silinmez(ayarlar, ornek_video, monkeypatch):
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4", kodek="libx265")
    s.tara(ayarlar)
    s.t += 61
    monkeypatch.setattr(
        video, "ffmpeg_komutu",
        lambda k, h, i, p, yedek=False: ["sh", "-c", f"echo x > '{h}'; echo yeni >> '{k}'"])
    s.tara(ayarlar)
    assert dosya.read_bytes().endswith(b"yeni\n")
    assert not (ayarlar.filmler / "film.mkv").exists()
    assert list(ayarlar.filmler.glob(".*kutu-tmp*")) == []
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "gozlemde"
    assert s.yenileme == 0


def test_kaynak_mkv_donusum_sirasinda_degisirse_ezilmez(ayarlar, ornek_video, monkeypatch):
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mkv", kodek="libx265")
    s.tara(ayarlar)
    s.t += 61
    monkeypatch.setattr(
        video, "ffmpeg_komutu",
        lambda k, h, i, p, yedek=False: ["sh", "-c", f"echo x > '{h}'; echo yeni >> '{k}'"])
    s.tara(ayarlar)
    assert dosya.read_bytes().endswith(b"yeni\n")
    assert list(ayarlar.filmler.glob(".*kutu-tmp*")) == []


def test_eski_gecici_dosyalar_silinir(ayarlar):
    s = Sahte()
    (ayarlar.diziler / "Dizi").mkdir(parents=True)
    eski = ayarlar.diziler / "Dizi" / ".b1.kutu-tmp.mkv"
    eski.write_bytes(b"yarim")
    s.tara(ayarlar)
    assert not eski.exists()


def test_bosta_taramada_dosyalar_yazilmaz(ayarlar, ornek_video):
    s = Sahte()
    yerlestir(ayarlar, ornek_video, "film.mp4")
    s.olgun_tara(ayarlar)
    yollar = [ayarlar.video_durum, ayarlar.calisma / "video.json"]
    once = [y.stat().st_mtime_ns for y in yollar]
    time.sleep(0.05)
    s.tara(ayarlar)
    s.tara(ayarlar)
    assert [y.stat().st_mtime_ns for y in yollar] == once


def test_utf8_olmayan_ad_durumu_bozmaz(ayarlar):
    s = Sahte()
    ayarlar.filmler.mkdir()
    ad = os.fsdecode(b"bozuk-\xff.mkv")
    try:
        (ayarlar.filmler / ad).write_bytes(b"x")
    except OSError:
        pytest.skip("dosya sistemi UTF-8 olmayan adı kabul etmiyor")
    s.tara(ayarlar)
    s.tara(ayarlar)
    d = durum(ayarlar)
    assert f"filmler/{ad}" in d


def test_gelecek_tarihli_dosya_da_islenir(ayarlar, ornek_video):
    # Windows/Mac SMB ile özgün tarihi korur; Pi'nin saati geride kalabilir.
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4")
    ileri = s.t + 3 * 24 * 3600
    os.utime(dosya, (ileri, ileri))
    s.tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "gozlemde"
    s.t += 30
    s.tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "gozlemde"
    s.t += 31
    s.tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "dokunma"


def test_gorulme_zamani_kaydedilir_ve_degisince_yenilenir(ayarlar, ornek_video):
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4", kodek="libx265")
    s.tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["gorulme"] == s.t
    s.t += 50
    with open(dosya, "ab") as f:
        f.write(b"\0")
    s.tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["gorulme"] == s.t


def test_eski_durum_dosyasi_gorulmesiz_okunur(ayarlar, ornek_video):
    s = Sahte()
    dosya = yerlestir(ayarlar, ornek_video, "film.mp4")
    st = dosya.stat()
    ayarlar.video_durum.write_text(json.dumps({"filmler/film.mp4": {
        "boyut": st.st_size, "mtime": st.st_mtime, "durum": "gozlemde",
        "mesaj": ""}}), encoding="utf-8")
    s.tara(ayarlar)
    d = durum(ayarlar)["filmler/film.mp4"]
    assert d["durum"] == "gozlemde" and d["gorulme"] == s.t
    s.t += 61
    s.tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "dokunma"


def test_gunluge_hata_ve_tamam_yazilir(ayarlar, ornek_video, capsys):
    s = Sahte()
    yerlestir(ayarlar, ornek_video, "h264.mp4")
    yerlestir(ayarlar, ornek_video, "hevc.mp4", kodek="libx265")
    (ayarlar.filmler / "bozuk.mkv").write_bytes(os.urandom(4096))
    s.olgun_tara(ayarlar)
    hata = capsys.readouterr().err.splitlines()
    assert "TAMAM: filmler/h264.mp4 (dokunulmadı)" in hata
    assert "TAMAM: filmler/hevc.mp4 (dönüştürüldü)" in hata
    mesaj = durum(ayarlar)["filmler/bozuk.mkv"]["mesaj"]
    # ffprobe mesajı çok satırlı olabilir; günlükte tek satır
    assert "HATA: filmler/bozuk.mkv: " + " ".join(mesaj.split()) in hata
    # sonraki taramada aynı satırlar tekrar yazılmaz
    s.tara(ayarlar)
    assert capsys.readouterr().err == ""


def test_dokunulmayanlar_donusumden_once_islenir(ayarlar, ornek_video, monkeypatch):
    s = Sahte()
    yerlestir(ayarlar, ornek_video, "a.mp4", kodek="libx265")
    yerlestir(ayarlar, ornek_video, "b.mp4")
    s.tara(ayarlar)
    s.t += 61
    donusum_aninda = []
    orijinal = video.ffmpeg_komutu

    def komut(k, h, i, p, yedek=False):
        donusum_aninda.append((durum(ayarlar)["filmler/b.mp4"]["durum"],
                               s.yenileme))
        return orijinal(k, h, i, p)

    monkeypatch.setattr(video, "ffmpeg_komutu", komut)
    s.tara(ayarlar)
    assert donusum_aninda == [("dokunma", 1)]
    d = durum(ayarlar)
    assert d["filmler/a.mkv"]["durum"] == "hazir"
    assert s.yenileme == 2


def test_yeniden_dene_hatalari_gozleme_alir(ayarlar, ornek_video, capsys):
    s = Sahte()
    yerlestir(ayarlar, ornek_video, "iyi.mp4")
    (ayarlar.filmler / "bozuk.mkv").write_bytes(os.urandom(4096))
    s.olgun_tara(ayarlar)
    assert durum(ayarlar)["filmler/bozuk.mkv"]["durum"] == "hata"
    capsys.readouterr()
    assert video.yeniden_dene(ayarlar, simdi=s.simdi) == 0
    d = durum(ayarlar)
    assert d["filmler/bozuk.mkv"]["durum"] == "gozlemde"
    assert d["filmler/bozuk.mkv"]["mesaj"] == ""
    assert d["filmler/bozuk.mkv"]["gorulme"] == s.t
    assert d["filmler/iyi.mp4"]["durum"] == "dokunma"
    assert "1 video yeniden denenecek" in capsys.readouterr().out
    # 60 sn sonra yeniden incelenir (yine bozuk: hata)
    s.t += 61
    s.tara(ayarlar)
    assert durum(ayarlar)["filmler/bozuk.mkv"]["durum"] == "hata"


def test_yeniden_dene_cli_ve_tarama_surerken(ayarlar, monkeypatch, capsys):
    monkeypatch.setattr(video, "yukle", lambda: ayarlar)
    ayarlar.video_durum.write_text(json.dumps({"filmler/x.mkv": {
        "boyut": 1, "mtime": 1.0, "durum": "hata", "mesaj": "bozuk"}}),
        encoding="utf-8")
    with open(ayarlar.calisma / "video.kilit", "w") as kilit:
        fcntl.flock(kilit, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert video.main(["yeniden-dene"]) == 1
    assert "çalışıyor" in capsys.readouterr().err
    assert durum(ayarlar)["filmler/x.mkv"]["durum"] == "hata"
    assert video.main(["yeniden-dene"]) == 0
    assert durum(ayarlar)["filmler/x.mkv"]["durum"] == "gozlemde"


def test_yeniden_dene_disk_bagli_degilse(tmp_path, monkeypatch):
    monkeypatch.delenv("KUTU_DISK_KONTROL", raising=False)
    kok = tmp_path / "kok"
    kok.mkdir()
    a = Ayarlar(kok=kok, calisma=tmp_path / "calisma")
    assert video.yeniden_dene(a) == 2
    assert not a.video_durum.exists()


def test_donanim_kodlayici_basarisizsa_yaziliama_duser(ayarlar, ornek_video,
                                                       monkeypatch, capsys):
    monkeypatch.setenv("KUTU_KODLAYICI", "olmayan_kodlayici")
    a = replace(ayarlar, cihaz="pi3")
    s = Sahte()
    yerlestir(a, ornek_video, "film.mp4", kodek="libx265")
    s.olgun_tara(a)
    assert durum(a)["filmler/film.mkv"]["durum"] == "hazir"
    assert "UYARI: filmler/film.mp4: donanım kodlayıcı başarısız, " \
        "yazılım kodlayıcıyla deneniyor" in capsys.readouterr().err
    assert not list(a.filmler.glob(".*kutu-tmp*"))


def test_pi5_yedek_yok_hata(ayarlar, ornek_video, monkeypatch):
    monkeypatch.setenv("KUTU_KODLAYICI", "olmayan_kodlayici")
    s = Sahte()
    yerlestir(ayarlar, ornek_video, "film.mp4", kodek="libx265")
    s.olgun_tara(ayarlar)
    assert durum(ayarlar)["filmler/film.mp4"]["durum"] == "hata"


def test_uzun_suren_isareti(ayarlar, ornek_video, monkeypatch):
    gorulen = []
    gercek = video._donustur

    def izle(*args, **kw):
        gorulen.append(json.loads(
            (ayarlar.calisma / "video.json").read_text(encoding="utf-8")))
        return gercek(*args, **kw)

    monkeypatch.setattr(video, "_donustur", izle)
    s = Sahte()
    yerlestir(ayarlar, ornek_video, "film.mp4", kodek="libx265")
    ozet = s.olgun_tara(ayarlar)
    assert gorulen[0]["uzun_suren"] is True
    assert ozet["uzun_suren"] is False


def test_iki_kodlayici_da_basarisizsa_iki_hata(ayarlar, ornek_video,
                                               monkeypatch):
    monkeypatch.setenv("KUTU_KODLAYICI", "olmayan_kodlayici")
    monkeypatch.setattr(
        video, "ffmpeg_komutu",
        lambda k, h, i, p, yedek=False: ["sh", "-c", "echo " + (
            "yazilim_hata" if yedek else "donanim_hata") + " >&2; exit 1"])
    a = replace(ayarlar, cihaz="pi3")
    s = Sahte()
    yerlestir(a, ornek_video, "film.mp4", kodek="libx265")
    s.olgun_tara(a)
    k = durum(a)["filmler/film.mp4"]
    assert k["durum"] == "hata"
    assert k["mesaj"] == "donanım: donanim_hata; yazılım: yazilim_hata"


def test_takilan_ffmpeg_oldurulur(tmp_path):
    gecici = tmp_path / "t.mkv"
    t0 = time.monotonic()
    sonuc, mesaj = video._ffmpeg_calistir(
        ["sleep", "30"], gecici, lambda: False, 0.05, durak_saniye=0.3)
    assert sonuc == "hata" and "takıldı" in mesaj
    assert time.monotonic() - t0 < 10


def test_takilan_donanim_kodlayici_yedege_duser(ayarlar, ornek_video,
                                                monkeypatch):
    a = replace(ayarlar, cihaz="pi3")
    sayac = []

    def komut(k, h, i, p, yedek=False):
        sayac.append(yedek)
        if not yedek:
            return ["sleep", "30"]
        return ["sh", "-c", f"echo x > '{h}'"]

    monkeypatch.setattr(video, "ffmpeg_komutu", komut)
    gercek = video._donustur
    monkeypatch.setattr(video, "_donustur", lambda *args, **kw: gercek(
        *args, **kw, durak_saniye=0.3))
    s = Sahte()
    yerlestir(a, ornek_video, "film.mp4", kodek="libx265")
    s.olgun_tara(a)
    assert sayac == [False, True]
    assert durum(a)["filmler/film.mkv"]["durum"] == "hazir"
