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
    assert {"kur.sh", "ssd-hazirla.sh", "icerik-indir.sh", "durum.sh"} <= betikler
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
        for p in [DEPO / "www" / "index.html", *(DEPO / "www" / "oyunlar").glob("*.html")]
    )
    # Kalın yazılar: ekrandaki gerçek yazılar sayfalarda geçmeli; geri kalanı
    # işletim sistemi menüleri, ağ paylaşımı adları ve kişi/profil adlarıdır.
    ekran = {"Filmler ve Diziler", "Rehberler", "Vikipedi – Türkçe", "Tüm arşivler",
             "Kutu Durumu", "← Ana sayfa", "Bilgi", "Oyunlar", "Tek renk"}
    disaridan = {"Windows", "Mac", "Kayıtlı Kullanıcı", "Sunucuya Bağlan", "Git",
                 "Bağlan", "Tamam", "Enter", "Windows tuşu + E", "⌘ K", "Misafir",
                 "Filmler", "Diziler", "VanBox", "http://kutu.lan",
                 "http://10.42.0.1", "üç ağ klasörü", "Kutu yedek değildir.",
                 "Afişler için internet", "Yer sınırlıdır.", "Altyazı",
                 "Kullanıcı adı", "Şifre", "Sudoku", "Üçle Patlat",
                 "Hafıza Kartları", "Adam Asmaca", "düzgünce kapatarak"}
    kalinlar = {k.rstrip(":") for k in re.findall(r"\*\*([^*]+)\*\*", KULLANIM)}
    for ad in ekran:
        assert ad in kalinlar, f"{ad} kullanim.md içinde kalın değil"
        assert ad in sayfalar, f"{ad} sayfalarda yok"
    bilinmeyen = kalinlar - ekran - disaridan
    assert not bilinmeyen, f"Sınıflandırılmamış kalın yazılar: {bilinmeyen}"
