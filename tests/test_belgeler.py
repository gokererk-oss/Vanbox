"""Belgelerin gerçek depoyla tutarlı olduğunu denetler."""
import re
from pathlib import Path

DEPO = Path(__file__).resolve().parent.parent
README = (DEPO / "README.md").read_text(encoding="utf-8")
KULLANIM = (DEPO / "docs" / "kullanim.md").read_text(encoding="utf-8")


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
    ekran = {"Filmleri aç", "Oyunları aç", "Tüm arşivler", "Kutu Durumu",
             "← Ana sayfa", "Bilgi", "Oyunlar", "Filmler ve Diziler"}
    disaridan = {"Windows", "Mac", "Kayıtlı Kullanıcı", "Sunucuya Bağlan", "Git",
                 "Bağlan", "Tamam", "Enter", "Windows tuşu + E", "⌘ K", "Misafir",
                 "Filmler", "Diziler", "Rehberler", "AileKutusu", "http://kutu.lan",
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
