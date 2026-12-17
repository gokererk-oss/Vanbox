"""Belgelerin gerçek depoyla tutarlı olduğunu denetler."""
import re
from pathlib import Path

DEPO = Path(__file__).resolve().parent.parent
README = (DEPO / "README.md").read_text(encoding="utf-8")
KULLANIM = (DEPO / "docs" / "kullanim.md").read_text(encoding="utf-8")
KONTROL = (DEPO / "docs" / "pi-kontrol-listesi.md").read_text(encoding="utf-8")


def test_urun_adi_vanbox():
    for ad, metin in (("README.md", README), ("kullanim.md", KULLANIM),
                      ("pi-kontrol-listesi.md", KONTROL)):
        assert "Aile Kutusu" not in metin, f"{ad} eski ürün adını kullanıyor"
    assert README.startswith("# VanBox")
    assert KULLANIM.startswith("# VanBox")
    assert "varsayılan `VanBox`" in README
    assert "**VanBox**" in KULLANIM


def test_jellyfin_markasi_yalniz_yonetici_girilince():
    # kutu.jellyfin kur (marka dahil) yalnız Jellyfin yönetici adı/şifresi girilince çalışır.
    for ad, metin in (("README.md", README), ("pi-kontrol-listesi.md", KONTROL)):
        assert "VanBox giriş ekranı" in metin, ad
        bolum = metin[metin.index("VanBox giriş ekranı"):][:400]
        assert "yönetici" in bolum, ad


def test_readme_icerik_listesi_varsayilan():
    # icerik-indir.sh depodaki config/icerik.conf'u kendiliğinden kullanır (R23).
    assert "icerik-indir.sh config/icerik.conf" not in README


def test_readme_komutlari_gercek():
    betikler = set(re.findall(r"sudo \./([\w.-]+)", README))
    assert {"kur.sh", "ssd-hazirla.sh", "icerik-indir.sh", "harita-indir.sh",
            "durum.sh"} <= betikler
    for ad in betikler:
        assert (DEPO / ad).is_file(), f"README'de geçen {ad} depoda yok"


def test_kullanim_iki_isletim_sistemi():
    basliklar = re.findall(r"^#+ .*$", KULLANIM, flags=re.M)
    assert any("Windows" in b for b in basliklar)
    assert any("Mac" in b for b in basliklar)
    assert "\\\\kutu.lan" in KULLANIM
    assert "smb://kutu.lan" in KULLANIM


def test_kullanim_paylasimlar_ve_oyunlar():
    for ad in ("Filmler", "Diziler", "Rehberler",
               "Sudoku", "Üçle Patlat", "Hafıza Kartları", "Adam Asmaca"):
        assert ad in KULLANIM, f"kullanim.md içinde {ad} geçmiyor"


def test_kullanim_dokunulacak_yazilar_sayfalarda_var():
    sayfalar = "".join(
        p.read_text(encoding="utf-8")
        for p in [DEPO / "www" / "index.html", DEPO / "www" / "harita" / "index.html",
                  *(DEPO / "www" / "oyunlar").glob("*.html")]
    )
    # Kalın yazılar: ekrandaki gerçek yazılar sayfalarda geçmeli; geri kalanı
    # işletim sistemi menüleri, ağ paylaşımı adları ve kişi/profil adlarıdır.
    ekran = {"Filmler ve Diziler", "Rehberler", "Vikipedi – Türkçe", "Tüm arşivler",
             "Kutu Durumu", "← Ana sayfa", "Bilgi", "Oyunlar", "Tek renk",
             "Harita – Türkiye"}
    disaridan = {"Windows", "Mac", "Kayıtlı Kullanıcı", "Sunucuya Bağlan", "Git",
                 "Bağlan", "Tamam", "Enter", "Windows tuşu + E", "⌘ K", "Misafir",
                 "Filmler", "Diziler", "VanBox", "http://kutu.lan",
                 "http://10.42.0.1", "üç ağ klasörü", "Kutu yedek değildir.",
                 "Afişler için internet", "Yer sınırlıdır.", "Altyazı",
                 "Kullanıcı adı", "Şifre", "Sudoku", "Üçle Patlat",
                 "Hafıza Kartları", "Adam Asmaca", "düzgünce kapatarak",
                 # Organic Maps: uygulama mağazası ve uygulamanın kendi ekranları
                 "Google Play", "App Store", "Yükle", "Al", "Türkiye",
                 "sizin nerede olduğunuzu göstermez", "evdeyken, internet varken"}
    kalinlar = {k.rstrip(":") for k in re.findall(r"\*\*([^*]+)\*\*", KULLANIM)}
    for ad in ekran:
        assert ad in kalinlar, f"{ad} kullanim.md içinde kalın değil"
        assert ad in sayfalar, f"{ad} sayfalarda yok"
    bilinmeyen = kalinlar - ekran - disaridan
    assert not bilinmeyen, f"Sınıflandırılmamış kalın yazılar: {bilinmeyen}"


def test_readme_harita_adimi():
    bolum = README[README.index("Arşivleri indirin"):]
    assert "sudo ./harita-indir.sh" in bolum[:1500]
    assert "1,6 GB" in README
    assert "tmux" in bolum[:1500]


def test_kullanim_harita_ve_organic_maps():
    basliklar = re.findall(r"^#+ .*$", KULLANIM, flags=re.M)
    assert any("Harita" in b for b in basliklar)
    assert any("Organic Maps" in b for b in basliklar)
    harita = KULLANIM[KULLANIM.index("Harita"):]
    assert "iki parmak" in harita
    assert "Google Play" in KULLANIM and "App Store" in KULLANIM
    assert "internet" in KULLANIM[KULLANIM.index("Organic Maps"):]


def test_kontrol_listesi_harita():
    assert "sudo ./harita-indir.sh" in KONTROL
    assert "http://kutu.lan/harita/" in KONTROL


TASARIM = (DEPO / "docs" / "2026-12-15-aile-kutusu-tasarim.md").read_text(encoding="utf-8")


def test_readme_pi3():
    assert "-b pi3" in README
    assert "Pi 3B" in README and "512 GB" in README
    assert "5 V / 2,5 A" in README
    assert "27 W" not in README
    assert "`main`" in README
    assert "64 bit" in README
    assert "2.4 GHz" in README
    assert "HEVC" in README
    assert "wikipedia_en_all_maxi" not in README.split("Eski bir `main`")[0]


def test_kontrol_listesi_pi3():
    for parca in ("h264_v4l2m2m", "swapon", "zram", "vcgencmd get_throttled",
                  "free -h", "kanal", "720"):
        assert parca in KONTROL, parca
    assert "Raspberry Pi 5" not in KONTROL


def test_kullanim_pi3():
    assert "720p" in KULLANIM
    assert "2–4 kişi" in KULLANIM
    assert "(uzun sürebilir)" in KULLANIM


def test_tasarim_pi3_bolumu():
    assert "## 11. Pi 3B sürümü" in TASARIM
    assert "2026-12-17-pi3-surumu-design.md" in TASARIM
    assert (DEPO / "docs" / "superpowers" / "specs"
            / "2026-12-17-pi3-surumu-design.md").is_file()


def test_readme_uyari_tablosu_profil_metinleri():
    assert "Resmi 5 V / 2,5 A adaptörü kullanın." in README
    assert "Başka bir USB portu ya da kablo deneyin." in README


SPEC = (DEPO / "docs" / "superpowers" / "specs"
        / "2026-12-17-pi3-surumu-design.md").read_text(encoding="utf-8")
PI3_BELGELER = (("README.md", README), ("kullanim.md", KULLANIM),
                ("pi-kontrol-listesi.md", KONTROL),
                ("tasarım §11", TASARIM[TASARIM.index("## 11. Pi 3B sürümü"):]),
                ("pi3 tasarımı", SPEC))


def test_pi3_izleyici_sayisi_tutarli():
    for ad, metin in PI3_BELGELER:
        assert "4–6" not in metin and "4-6" not in metin, ad
    for ad, metin in (("README.md", README), ("kullanim.md", KULLANIM),
                      ("pi-kontrol-listesi.md", KONTROL), ("pi3 tasarımı", SPEC)):
        assert "2–4" in metin and "6" in metin, ad
    assert "2–4 kişi rahat" in README and "iyi koşulda 6" in README
    assert "dtoverlay=disable-bt" in README


def test_pi3_yer_rehberi_tutarli():
    for ad, metin in PI3_BELGELER:
        assert "120 GB" not in metin and "380 GB" not in metin, ad
    for ad, metin in (("README.md", README), ("tasarım §11", PI3_BELGELER[3][1]),
                      ("pi3 tasarımı", SPEC)):
        assert "140 GB" in metin and "330 GB" in metin, ad


def test_kontrol_listesi_donanim_kodlayici_gercek_deneme():
    assert "Donanım video kodlayıcısı çalışıyor" in KONTROL
    assert "-encoders" not in KONTROL
    bolum = KONTROL[KONTROL.index("Donanım video kodlayıcısı çalışıyor"):][:900]
    assert ("ffmpeg -hide_banner -f lavfi -i testsrc=d=3:s=1280x720 -c:v h264_v4l2m2m "
            "-b:v 2500k -g 60 -profile:v 100 -pix_fmt yuv420p -f null -") in bolum
    assert "Conversion failed" in bolum


def test_kontrol_listesi_bellek_dolmasi():
    assert "dmesg | grep -i oom" in KONTROL
    bolum = KONTROL[KONTROL.index("dmesg | grep -i oom") - 900:][:1200]
    assert "4K" in bolum and "HEVC" in bolum
