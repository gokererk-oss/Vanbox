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
