"""Çevrimdışı Türkiye haritası indirici.

Protomaps'in günlük OpenStreetMap yapımından Türkiye kutusunu go-pmtiles ile
çıkarır ve `/srv/kutu/harita/turkiye.pmtiles` olarak yerleştirir; yanına
`bilgi.json` yazar. Kullanım: `sudo ./harita-indir.sh` (ya da
`python3 -m kutu.harita indir [--zorla]`).
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

from kutu.ayarlar import Ayarlar, disk_bagli_mi, yukle

PMTILES_SURUM = "1.31.2"
PMTILES_TABANI = f"https://github.com/protomaps/go-pmtiles/releases/download/v{PMTILES_SURUM}/"
# go-pmtiles sürümlerinde checksums.txt yayımlanmıyor (goreleaser'da checksum
# kapalı); bu yüzden resmi arşivlerin SHA-256 değerleri burada sabit. Değerler
# 2026-12-16'da sürüm sayfasındaki arşivlerden hesaplandı. Sürüm değişirse
# ikisini birlikte güncelleyin.
PMTILES_SHA256 = {
    "arm64": "f8bd47e7ea866863489cad588fbaf2f31f42e5821f7a03f009b3769f05801cb1",
    "x86_64": "3ed7dbf4ec2e6dfe5e25b6f70d1ffc932729f93c86db353bf514dd71010a312f",
}
KUTU = (25.6, 35.8, 44.9, 42.2)  # Türkiye: batı, güney, doğu, kuzey
YAPIM_LISTESI = "https://build-metadata.protomaps.dev/builds.json"
YAPIM_TABANI = "https://build.protomaps.com/"
YEDEK_GB = 5
VARSAYILAN_BOYUT = 2 * 1024**3  # deneme çıkarımı boyut vermezse
INDIRME_ISLEMCIGI = 4
DOSYA = "turkiye.pmtiles"
_YAPIM = re.compile(r"(\d{4})(\d{2})(\d{2})\.pmtiles")
_BIRIM = {"B": 1, "kB": 10**3, "MB": 10**6, "GB": 10**9, "TB": 10**12}
# build-metadata.protomaps.dev "Python-urllib/…" kimliğini 403 ile reddediyor.
KIMLIK = {"User-Agent": "VanBox-harita/1.0"}


class HaritaHatasi(Exception):
    pass


class UyumluYapimYok(HaritaHatasi):
    """Listede bu VanBox sürümünün stiliyle uyumlu (v4) yapım yok."""


def en_yeni_yapim(liste_json: str) -> str:
    """Yapım listesinden en yeni (anahtar adına göre) v4 şemalı yapımı seçer.

    Gömülü @protomaps/basemaps stili v4 karo şemasına göredir; başka ana
    sürümdeki yapımlar atlanır.
    """
    try:
        liste = json.loads(liste_json)
    except ValueError as e:
        raise HaritaHatasi("Yapım listesi okunamadı") from e
    adaylar = []
    if isinstance(liste, list):
        for y in liste:
            if not isinstance(y, dict):
                continue
            anahtar = y.get("key")
            surum = str(y.get("version", ""))
            if (isinstance(anahtar, str) and _YAPIM.fullmatch(anahtar)
                    and surum.split(".")[0] == "4"):
                adaylar.append(anahtar)
    if not adaylar:
        raise UyumluYapimYok("Uygun harita yapımı bulunamadı")
    return max(adaylar)


def mimari_coz(makine: str) -> str:
    m = makine.lower()
    if m in ("aarch64", "arm64"):
        return "arm64"
    if m in ("x86_64", "amd64"):
        return "x86_64"
    raise HaritaHatasi(f"Bu işlemci için go-pmtiles yok: {makine}")


def arsiv_adi(mimari: str) -> str:
    return f"go-pmtiles_{PMTILES_SURUM}_Linux_{mimari}.tar.gz"


def boyut_coz(metin: str) -> int | None:
    """`pmtiles extract --dry-run` çıktısından arşiv boyutunu (bayt) okur."""
    m = re.search(r"archive size of ([0-9.]+) (B|kB|MB|GB|TB)\b", metin)
    if not m:
        return None
    return int(float(m.group(1)) * _BIRIM[m.group(2)])


def _indir(url: str, hedef: Path) -> str:
    """URL'yi dosyaya indirir, SHA-256 özetini döner."""
    h = hashlib.sha256()
    try:
        istek = urllib.request.Request(url, headers=KIMLIK)
        with urllib.request.urlopen(istek, timeout=60) as y, open(hedef, "wb") as f:
            for blok in iter(lambda: y.read(1024 * 1024), b""):
                h.update(blok)
                f.write(blok)
    except (OSError, http.client.HTTPException) as e:
        raise HaritaHatasi(f"{url} indirilemedi: {e}") from e
    return h.hexdigest()


def pmtiles_ikilisi(hedef_klasor: Path, taban_url: str = PMTILES_TABANI,
                    mimari: str | None = None,
                    saglamalar: dict[str, str] = PMTILES_SHA256) -> Path:
    """go-pmtiles ikilisini döner; yoksa resmi sürüm arşivinden indirip doğrular."""
    hedef_klasor = Path(hedef_klasor)
    yol = hedef_klasor / f"pmtiles-{PMTILES_SURUM}"
    if yol.is_file() and os.access(yol, os.X_OK):
        return yol
    mimari = mimari or mimari_coz(platform.machine())
    ad = arsiv_adi(mimari)
    beklenen = saglamalar.get(mimari)
    if not beklenen:
        raise HaritaHatasi(f"{ad} için SHA-256 değeri bilinmiyor")
    hedef_klasor.mkdir(parents=True, exist_ok=True)
    print(f">> go-pmtiles {PMTILES_SURUM} indiriliyor ({ad})")
    with tempfile.TemporaryDirectory(prefix=".pmtiles-", dir=hedef_klasor) as gecici:
        arsiv = Path(gecici) / ad
        ozet = _indir(taban_url + ad, arsiv)
        if ozet != beklenen:
            raise HaritaHatasi(f"{ad} SHA-256 uyuşmuyor (beklenen {beklenen}, bulunan {ozet})")
        ara = Path(gecici) / "pmtiles"
        try:
            with tarfile.open(arsiv, "r:gz") as tar:
                uye = tar.getmember("pmtiles")
                kaynak = tar.extractfile(uye) if uye.isfile() else None
                if kaynak is None:
                    raise HaritaHatasi(f"{ad} içinde pmtiles dosyası yok")
                with kaynak, open(ara, "wb") as f:
                    shutil.copyfileobj(kaynak, f)
        except (tarfile.TarError, KeyError, OSError) as e:
            raise HaritaHatasi(f"{ad} açılamadı: {e}") from e
        ara.chmod(0o755)
        os.replace(ara, yol)
    print("   SHA-256 doğru")
    for eski in hedef_klasor.glob("pmtiles-*"):
        if eski != yol and eski.is_file():
            eski.unlink()
    return yol


def _kutu_metni() -> str:
    return ",".join(str(x) for x in KUTU)


def tahmini_boyut(pmtiles: Path, kaynak_url: str, hedef: Path) -> int | None:
    """Deneme çıkarımıyla (--dry-run, veri indirmez) arşiv boyutunu tahmin eder."""
    try:
        s = subprocess.run(
            [str(pmtiles), "extract", kaynak_url, str(hedef), f"--bbox={_kutu_metni()}",
             "--dry-run"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
            timeout=600)
    except (OSError, subprocess.SubprocessError):
        return None
    if s.returncode != 0:
        return None
    return boyut_coz(s.stdout + s.stderr)


def cikar(pmtiles: Path, kaynak_url: str, hedef: Path) -> None:
    """Türkiye kutusunu `.part` dosyasına çıkarır, doğrular, atomik yerleştirir.

    Yarım ya da doğrulanamayan dosya hiçbir zaman `hedef` adını almaz; eski
    harita yenisi doğrulanana kadar yerinde kalır.
    """
    hedef = Path(hedef)
    part = hedef.with_name(hedef.name + ".part")
    part.unlink(missing_ok=True)  # pmtiles extract kaldığı yerden devam edemez
    try:
        try:
            s = subprocess.run(
                [str(pmtiles), "extract", kaynak_url, str(part), f"--bbox={_kutu_metni()}",
                 f"--download-threads={INDIRME_ISLEMCIGI}"],
                stdin=subprocess.DEVNULL)
            if s.returncode != 0 or not part.is_file():
                raise HaritaHatasi(f"Harita çıkarılamadı (pmtiles çıkış kodu {s.returncode})")
            print("   pmtiles verify ile doğrulanıyor")
            s = subprocess.run([str(pmtiles), "verify", str(part)], stdin=subprocess.DEVNULL)
        except OSError as e:
            raise HaritaHatasi(f"pmtiles çalıştırılamadı: {e}") from e
        if s.returncode != 0:
            raise HaritaHatasi("Çıkarılan harita doğrulanamadı (pmtiles verify)")
        part.chmod(0o644)  # nginx okuyabilsin
        os.replace(part, hedef)
    except BaseException:
        part.unlink(missing_ok=True)
        raise


def _bilgi_oku(klasor: Path) -> dict:
    try:
        d = json.loads((klasor / "bilgi.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _bilgi_yaz(klasor: Path, bilgi: dict) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".bilgi", suffix=".tmp", dir=klasor)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(bilgi, f, ensure_ascii=False)
        os.chmod(tmp, 0o644)
        os.replace(tmp, klasor / "bilgi.json")
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _al(url: str) -> str:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=KIMLIK), timeout=60) as y:
            return y.read().decode("utf-8", "replace")
    except http.client.HTTPException as e:
        raise OSError(f"HTTP hatası: {e!r}") from e


def _gb(n: int) -> str:
    return f"{n / 10**9:.1f} GB".replace(".", ",")


def calistir(a: Ayarlar, zorla: bool = False, liste_url: str = YAPIM_LISTESI,
             yapim_tabani: str = YAPIM_TABANI, arac: Path | None = None) -> int:
    if not disk_bagli_mi(a):
        print(f"!! Disk bağlı değil ({a.kok}); harita indirilmedi.")
        return 2
    print(">> Protomaps harita yapımları listesi alınıyor")
    try:
        yapim = en_yeni_yapim(_al(liste_url))
    except UyumluYapimYok:
        print("!! Protomaps harita biçimi değişmiş; bu VanBox sürümüyle uyumlu harita yok. "
              "VanBox güncellenmeli: depo klasöründe git pull && sudo ./kur.sh, sonra "
              "sudo ./harita-indir.sh. Var olan harita çalışmaya devam eder.")
        return 1
    except (OSError, ValueError, HaritaHatasi) as e:
        print(f"!! Harita yapımları listesi alınamadı ({e}). İnternet bağlantısını kontrol edin.")
        return 1
    hedef = a.harita / DOSYA
    bilgi = _bilgi_oku(a.harita)
    if not zorla and hedef.is_file() and bilgi.get("yapim") == yapim:
        print(f"== Harita güncel ({yapim}); yeniden indirmek için: --zorla")
        return 0

    a.harita.mkdir(parents=True, exist_ok=True)
    try:
        arac = arac or pmtiles_ikilisi(a.kok / ".arac")
    except HaritaHatasi as e:
        print(f"!! {e}")
        return 1
    url = yapim_tabani + yapim
    part = hedef.with_name(hedef.name + ".part")
    print(">> Türkiye haritasının boyutu hesaplanıyor")
    tahmini = tahmini_boyut(arac, url, part) or VARSAYILAN_BOYUT
    bos = shutil.disk_usage(a.harita).free
    if bos < tahmini + YEDEK_GB * 1024**3:
        print(f"!! Harita için yer yok: gerekli {_gb(tahmini)} + {YEDEK_GB} GB pay, "
              f"boş {_gb(bos)}")
        return 1
    print(f">> Türkiye haritası indiriliyor ({yapim}, yaklaşık {_gb(tahmini)}); "
          "bu bir saati bulabilir")
    try:
        cikar(arac, url, hedef)
    except HaritaHatasi as e:
        print(f"!! {e} (tekrar çalıştırırsanız baştan başlar)")
        return 1
    m = _YAPIM.fullmatch(yapim)
    tarih = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else None
    _bilgi_yaz(a.harita, {"yapim": yapim, "tarih": tarih, "boyut": hedef.stat().st_size})
    print(f"OK Türkiye haritası hazır ({_gb(hedef.stat().st_size)}, {tarih} verisi): "
          "http://kutu.lan/harita/")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="kutu.harita",
                                description="VanBox çevrimdışı Türkiye haritası")
    alt = p.add_subparsers(dest="komut", required=True)
    indir = alt.add_parser("indir", help="en yeni Türkiye haritasını indirir")
    indir.add_argument("--zorla", action="store_true",
                       help="aynı yapım zaten varsa da yeniden indirir")
    args = p.parse_args(argv)
    return calistir(yukle(), zorla=args.zorla)


if __name__ == "__main__":
    sys.exit(main())
