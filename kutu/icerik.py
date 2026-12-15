"""Kiwix içerik indirici.

HAS_Disk (MIT, © 2026 Burak Bozkurt) `scripts/download-content.sh` betiğinden
uyarlanmıştır; ayrıntı için NOTICE dosyasına bakın.
"""
from __future__ import annotations

import hashlib
import http.client
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from kutu.ayarlar import Ayarlar, disk_bagli_mi, yukle

KIWIX_TABAN = "https://download.kiwix.org/zim"
KATALOG_URL = "https://library.kiwix.org/catalog/v2/entries?count=-1"
VARSAYILAN_LISTE = Path("/opt/aile-kutusu/config/icerik.conf")
_SURUM = r"_[0-9]{4}-[0-9]{2}[a-z]?"


class IndirmeHatasi(Exception):
    pass


class DogrulamaHatasi(IndirmeHatasi):
    """İndirilen dosya doğrulanamadı; yarım dosya silindi."""


@dataclass(frozen=True)
class Satir:
    klasor: str
    onek: str


@dataclass(frozen=True)
class Surum:
    url: str
    dosya: str
    boyut: int | None


def listeyi_oku(metin: str) -> list[Satir]:
    sonuc: list[Satir] = []
    for ham in metin.splitlines():
        parcalar = ham.split("#", 1)[0].split()
        if len(parcalar) >= 2:
            sonuc.append(Satir(parcalar[0], parcalar[1]))
    return sonuc


def katalogdan_bul(katalog: str, onek: str) -> Surum | None:
    desen = re.compile(
        r'href="(https?://[^"]*/(' + re.escape(onek) + _SURUM + r'\.zim))\.meta4"'
        r'[^>]*?length="([0-9]+)"'
    )
    adaylar = {(m.group(2), m.group(1), int(m.group(3))) for m in desen.finditer(katalog)}
    if not adaylar:
        return None
    dosya, url, boyut = max(adaylar)
    return Surum(url=url, dosya=dosya, boyut=boyut)


def klasorden_bul(html: str, klasor: str, onek: str) -> Surum | None:
    desen = re.compile(r"(?<![\w.-])" + re.escape(onek) + _SURUM + r"\.zim")
    bulunanlar = sorted(set(desen.findall(html)))
    if not bulunanlar:
        return None
    dosya = bulunanlar[-1]
    return Surum(url=f"{KIWIX_TABAN}/{klasor}/{dosya}", dosya=dosya, boyut=None)


def yer_yeterli_mi(boyut: int, bos: int, yedek_gb: int) -> bool:
    return bos >= boyut + yedek_gb * 1024**3


def sha256_dogrula(dosya: Path, sha_metni: str) -> bool:
    parcalar = sha_metni.split()
    if not parcalar or not re.fullmatch(r"[0-9a-fA-F]{64}", parcalar[0]):
        return False
    h = hashlib.sha256()
    with open(dosya, "rb") as f:
        for blok in iter(lambda: f.read(1024 * 1024), b""):
            h.update(blok)
    return h.hexdigest() == parcalar[0].lower()


def indir(url: str, hedef: Path,
          dogrula: Callable[[Path], bool] | None = None) -> None:
    """`.part` dosyasına indirir; doğrulama geçerse `hedef` adını verir.

    Doğrulanmamış dosya hiçbir zaman `.zim` adını almaz: kesilen bir çalıştırma
    sonraki seferde "zaten var" diye bozuk dosyayı kabul etmesin.
    """
    hedef = Path(hedef)
    part = Path(str(hedef) + ".part")
    try:
        sonuc = subprocess.run(
            ["curl", "-fL", "--retry", "3", "-C", "-", "-o", str(part), url],
            stdin=subprocess.DEVNULL,
        )
    except OSError as e:
        raise IndirmeHatasi(f"curl çalıştırılamadı: {e}") from e
    if sonuc.returncode == 33 and part.exists():
        # Sunucu kaldığı yerden devamı desteklemiyor; baştan dene.
        part.unlink()
        sonuc = subprocess.run(
            ["curl", "-fL", "--retry", "3", "-o", str(part), url],
            stdin=subprocess.DEVNULL,
        )
    if sonuc.returncode != 0:
        if sonuc.returncode in (22, 33, 36) and part.exists() and part.stat().st_size == 0:
            part.unlink()
        raise IndirmeHatasi(f"{url} indirilemedi (curl çıkış kodu {sonuc.returncode})")
    if dogrula is not None and not dogrula(part):
        part.unlink(missing_ok=True)
        raise DogrulamaHatasi(f"{hedef.name} doğrulanamadı")
    os.replace(part, hedef)


def eskileri_temizle(klasor: Path, onek: str, tut: str, sadece_part: bool = False) -> list[Path]:
    desen = re.compile(re.escape(onek) + _SURUM + r"\.zim(\.part)?")
    silinen: list[Path] = []
    for p in sorted(Path(klasor).iterdir()):
        if p.name != tut and p.name != tut + ".part" and desen.fullmatch(p.name):
            if sadece_part and not p.name.endswith(".part"):
                continue
            p.unlink()
            silinen.append(p)
            sha = Path(str(p) + ".sha256")
            if sha.exists():
                sha.unlink()
    return silinen


def kiwix_kutuphanesini_yenile(zim: Path, komut: str = "kiwix-manage") -> list[Path]:
    """library.xml'i baştan yazar; eklenemeyen ZIM'leri atlayıp listesini döner."""
    zim = Path(zim)
    atlananlar: list[Path] = []
    dosyalar = sorted(zim.glob("*.zim"))
    fd, tmp_ad = tempfile.mkstemp(prefix=".library", suffix=".xml", dir=zim)
    os.close(fd)
    tmp = Path(tmp_ad)
    try:
        tmp.unlink()  # kiwix-manage yeni dosya oluşturur
        for dosya in dosyalar:
            sonuc = subprocess.run(
                [komut, str(tmp), "add", str(dosya)],
                stdin=subprocess.DEVNULL,
            )
            if sonuc.returncode != 0:
                print(f"!! {dosya.name} Kiwix kütüphanesine eklenemedi (dosya bozuk "
                      f"olabilir; silip icerik-indir.sh'yi yeniden çalıştırın), atlandı")
                atlananlar.append(dosya)
        if not tmp.exists():
            tmp.write_text('<library version="20110515"/>\n', encoding="utf-8")
        tmp.chmod(0o644)
        os.replace(tmp, zim / "library.xml")
    finally:
        tmp.unlink(missing_ok=True)
    return atlananlar


def _al(url: str, zaman: int) -> bytes:
    try:
        with urllib.request.urlopen(url, timeout=zaman) as y:
            return y.read()
    except http.client.HTTPException as e:
        raise OSError(f"HTTP hatası: {e!r}") from e


def _gb(n: int) -> str:
    return f"{n / 1024**3:.1f} GB"


def calistir(
    a: Ayarlar,
    liste: Path,
    katalog_url: str = KATALOG_URL,
    kiwix_komut: str = "kiwix-manage",
) -> int:
    if not disk_bagli_mi(a):
        print(f"!! Disk bağlı değil ({a.kok}); indirme yapılmadı.", file=sys.stderr)
        return 2
    satirlar = listeyi_oku(Path(liste).read_text(encoding="utf-8"))
    a.zim.mkdir(parents=True, exist_ok=True)

    print(">> Kiwix kataloğu alınıyor")
    try:
        katalog: str | None = _al(katalog_url, 300).decode("utf-8", "replace")
    except (OSError, ValueError) as e:
        print(f"!! Katalog alınamadı ({e}), klasör listesine düşülüyor")
        katalog = None

    hata = False
    for s in satirlar:
        surum = katalogdan_bul(katalog, s.onek) if katalog is not None else None
        if surum is None and katalog is None:
            try:
                html = _al(f"{KIWIX_TABAN}/{s.klasor}/", 60).decode("utf-8", "replace")
                surum = klasorden_bul(html, s.klasor, s.onek)
            except OSError as e:
                print(f"!! {s.klasor} klasör listesi alınamadı: {e}")
        if surum is None:
            print(f"!! {s.onek} bulunamadı (adı değişmiş veya kaldırılmış olabilir)")
            hata = True
            continue

        hedef = a.zim / surum.dosya
        if hedef.exists():
            print(f"== {surum.dosya} zaten var")
            eskileri_temizle(a.zim, s.onek, surum.dosya)
            continue
        # Eski sürümlerin yarım indirmeleri yer kaplar; çalışan .zim'lere yeni dosya
        # doğrulanana kadar dokunulmaz.
        eskileri_temizle(a.zim, s.onek, surum.dosya, sadece_part=True)

        part = Path(str(hedef) + ".part")
        if surum.boyut is not None:
            var = part.stat().st_size if part.exists() else 0
            bos = shutil.disk_usage(a.zim).free
            if not yer_yeterli_mi(surum.boyut - var, bos, a.zim_yedek_gb):
                print(
                    f"!! {surum.dosya} için yer yok: gerekli {_gb(surum.boyut - var)} "
                    f"+ {a.zim_yedek_gb} GB pay, boş {_gb(bos)}"
                )
                hata = True
                continue
        try:
            sha: str | None = _al(surum.url + ".sha256", 60).decode("utf-8", "replace")
        except OSError:
            sha = None
        dogrula: Callable[[Path], bool] | None = None
        if sha is not None and sha.strip():
            def sha_dogrula(p: Path, sha: str = sha) -> bool:
                print("   sha256 doğrulanıyor")
                return sha256_dogrula(p, sha)
            dogrula = sha_dogrula

        boyut_metni = _gb(surum.boyut) if surum.boyut is not None else "boyut bilinmiyor"
        print(f">> {surum.dosya} indiriliyor ({boyut_metni})")
        try:
            indir(surum.url, hedef, dogrula)
        except DogrulamaHatasi:
            print(f"!! {surum.dosya} sha256 uyuşmuyor, bozuk dosya silindi")
            hata = True
            continue
        except IndirmeHatasi as e:
            print(f"!! {surum.dosya} indirilemedi: {e} (tekrar çalıştırırsanız kaldığı yerden devam eder)")
            hata = True
            continue
        if dogrula is None:
            print(f"   Uyarı: {surum.dosya} için .sha256 alınamadı, doğrulanmadan kabul edildi")
        else:
            print("   sha256 doğru")
        print(f"OK {surum.dosya} tamamlandı")
        for eski in eskileri_temizle(a.zim, s.onek, surum.dosya):
            print(f"-- eski sürüm silindi: {eski.name}")

    # "Zaten var" olanlar dahil her çalıştırmada kütüphane baştan yazılır.
    if any(a.zim.glob("*.zim")):
        try:
            if kiwix_kutuphanesini_yenile(a.zim, kiwix_komut):
                hata = True
        except OSError as e:
            print(f"!! Kiwix kütüphanesi güncellenemedi: {e}")
            hata = True
    return 1 if hata else 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    liste = Path(argv[0]) if argv else VARSAYILAN_LISTE
    return calistir(yukle(), liste)


if __name__ == "__main__":
    sys.exit(main())
