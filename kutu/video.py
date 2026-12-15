"""Video inceleme ve dönüştürme kuralı (Jellyfin'de doğrudan oynatma için)."""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from kutu.ayarlar import Ayarlar, disk_bagli_mi, yukle

VIDEO_UZANTILARI = {".mkv", ".mp4", ".m4v", ".avi", ".mov", ".wmv", ".ts",
                    ".webm", ".mpg", ".mpeg"}

_UYGUN_PIKSELLER = {"yuv420p", "yuvj420p"}
_EN_YUKSEK_DOGRUDAN = 1088
_HEDEF_YUKSEKLIK = 1080


class VideoHatasi(Exception):
    """Video incelenemedi veya işlenemedi."""


@dataclass
class Inceleme:
    akis_indeksi: int
    kodek: str
    piksel: str
    genislik: int
    yukseklik: int
    sure: float
    altyazi_kodekleri: list[str]


def incele(dosya: Path) -> Inceleme:
    try:
        sonuc = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json",
             "-show_streams", "-show_format", str(dosya)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
    except OSError as hata:
        raise VideoHatasi(f"ffprobe çalıştırılamadı: {hata}") from hata
    if sonuc.returncode != 0:
        raise VideoHatasi(
            f"Dosya incelenemedi ({dosya.name}): {sonuc.stderr.strip()}")
    try:
        veri = json.loads(sonuc.stdout)
    except json.JSONDecodeError as hata:
        raise VideoHatasi(f"ffprobe çıktısı okunamadı ({dosya.name})") from hata

    akislar = veri.get("streams", [])
    video = next(
        (a for a in akislar
         if a.get("codec_type") == "video"
         and a.get("disposition", {}).get("attached_pic", 0) != 1),
        None,
    )
    if video is None:
        raise VideoHatasi(f"Dosyada video akışı yok: {dosya.name}")

    try:
        sure = float(veri.get("format", {}).get("duration", 0.0))
    except (TypeError, ValueError):
        sure = 0.0
    return Inceleme(
        akis_indeksi=int(video["index"]),
        kodek=video.get("codec_name", ""),
        piksel=video.get("pix_fmt", ""),
        genislik=int(video.get("width", 0)),
        yukseklik=int(video.get("height", 0)),
        sure=sure,
        altyazi_kodekleri=[a.get("codec_name", "") for a in akislar
                           if a.get("codec_type") == "subtitle"],
    )


def karar(i: Inceleme) -> Literal["dokunma", "donustur"]:
    if (i.kodek == "h264" and i.piksel in _UYGUN_PIKSELLER
            and i.yukseklik <= _EN_YUKSEK_DOGRUDAN):
        return "dokunma"
    return "donustur"


def hedef_adi(kaynak: Path) -> Path:
    return kaynak.with_suffix(".mkv")


def gecici_adi(kaynak: Path) -> Path:
    return kaynak.parent / f".{kaynak.stem}.kutu-tmp.mkv"


def ffmpeg_komutu(kaynak: Path, hedef: Path, i: Inceleme) -> list[str]:
    komut = ["ffmpeg", "-nostdin", "-y", "-i", str(kaynak),
             "-map", f"0:{i.akis_indeksi}", "-map", "0:a?", "-map", "0:s?",
             "-map", "0:t?", "-map_metadata", "0",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
             "-pix_fmt", "yuv420p", "-profile:v", "high"]
    if i.yukseklik > _HEDEF_YUKSEKLIK:
        komut += ["-vf", f"scale=-2:{_HEDEF_YUKSEKLIK}"]
    altyazi = "srt" if "mov_text" in i.altyazi_kodekleri else "copy"
    komut += ["-c:a", "copy", "-c:s", altyazi, "-c:t", "copy", str(hedef)]
    return komut


# --- Tarama döngüsü -------------------------------------------------------

_KARARLI_SANIYE = 60
_ATLANAN_SONEKLER = (".part", ".crdownload")


def voltaj_dusuk_mu(
        komut: Sequence[str] = ("vcgencmd", "get_throttled")) -> bool:
    """`throttled=0x…` değerinin 0. biti (düşük voltaj şu an) açık mı?"""
    try:
        sonuc = subprocess.run(list(komut), capture_output=True, text=True,
                               timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    _, _, deger = sonuc.stdout.strip().partition("=")
    try:
        return bool(int(deger, 16) & 1)
    except ValueError:
        return False


def _jellyfin_yenile(a: Ayarlar) -> bool:
    try:
        from kutu.jellyfin import kutuphaneyi_yenile
        return bool(kutuphaneyi_yenile(a))
    except Exception:
        return False


def adaylar(a: Ayarlar) -> list[Path]:
    sonuc: list[Path] = []
    for kok in (a.filmler, a.diziler, a.rehberler):
        for dizin, alt, dosyalar in os.walk(kok):
            alt[:] = sorted(d for d in alt if not d.startswith("."))
            for ad in sorted(dosyalar):
                if (ad.startswith(".") or ".kutu-tmp." in ad
                        or ad.lower().endswith(_ATLANAN_SONEKLER)):
                    continue
                yol = Path(dizin) / ad
                if yol.suffix.lower() in VIDEO_UZANTILARI:
                    sonuc.append(yol)
    return sonuc


def _atomik_yaz(yol: Path, veri: dict) -> None:
    """İçerik değişmediyse yazmaz (SSD'yi gereksiz yıpratmamak için)."""
    metin = json.dumps(veri, ensure_ascii=False, indent=1)
    try:
        if yol.read_text(encoding="utf-8", errors="surrogateescape") == metin:
            return
    except OSError:
        pass
    gecici = yol.with_name(f".{yol.name}.tmp")
    gecici.write_text(metin, encoding="utf-8", errors="surrogateescape")
    os.replace(gecici, yol)


def _durum_oku(yol: Path) -> dict:
    try:
        veri = json.loads(
            yol.read_text(encoding="utf-8", errors="surrogateescape"))
    except (OSError, ValueError):
        return {}
    return veri if isinstance(veri, dict) else {}


def _son_satir(dosya) -> str:
    dosya.seek(0)
    satirlar = [s.strip() for s in
                dosya.read().decode("utf-8", errors="replace").splitlines()]
    satirlar = [s for s in satirlar if s]
    return satirlar[-1] if satirlar else "ffmpeg bilinmeyen bir hatayla durdu"


def _sil(yol: Path) -> None:
    try:
        yol.unlink()
    except FileNotFoundError:
        pass


def _ayni_mi(yol: Path, k: dict) -> bool:
    try:
        st = yol.stat()
    except OSError:
        return False
    return k.get("boyut") == st.st_size and k.get("mtime") == st.st_mtime


def _eski_gecicileri_sil(a: Ayarlar) -> None:
    """Kilit tutulduğu için çalışan ffmpeg yoktur; kalan geçiciler artıktır."""
    for kok in (a.filmler, a.diziler, a.rehberler):
        for dizin, _, dosyalar in os.walk(kok):
            for ad in dosyalar:
                if ".kutu-tmp." in ad:
                    _sil(Path(dizin) / ad)


def _donustur(kaynak: Path, hedef: Path, gecici: Path, i: Inceleme,
              voltaj: Callable[[], bool], yoklama_araligi: float,
              degismedi: Callable[[], bool] = lambda: True
              ) -> tuple[str, str]:
    """("tamam"|"hata"|"voltaj"|"degisti", mesaj).

    Geçici dosyayı başarısızlıkta siler; kaynak dönüşüm sırasında
    değiştiyse kaynağa dokunmaz.
    """
    _sil(gecici)
    komut = ffmpeg_komutu(kaynak, gecici, i)
    with tempfile.TemporaryFile() as hata_dosyasi:
        try:
            surec = subprocess.Popen(komut, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL,
                                     stderr=hata_dosyasi)
        except OSError as hata:
            return "hata", f"ffmpeg çalıştırılamadı: {hata}"
        while True:
            try:
                kod = surec.wait(timeout=yoklama_araligi)
                break
            except subprocess.TimeoutExpired:
                if voltaj():
                    surec.terminate()
                    try:
                        surec.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        surec.kill()
                        surec.wait()
                    _sil(gecici)
                    return "voltaj", "düşük voltaj"
        if kod != 0:
            _sil(gecici)
            return "hata", _son_satir(hata_dosyasi)
    if not degismedi():
        _sil(gecici)
        return "degisti", "kaynak dönüşüm sırasında değişti"
    try:
        st = kaynak.stat()
        try:
            os.chown(gecici, st.st_uid, st.st_gid)
        except PermissionError:
            pass
        shutil.copymode(kaynak, gecici)
        if not degismedi():
            _sil(gecici)
            return "degisti", "kaynak dönüşüm sırasında değişti"
        os.replace(gecici, hedef)
        if hedef != kaynak:
            kaynak.unlink()
    except OSError as hata:
        _sil(gecici)
        return "hata", f"Dosya yerine konamadı: {hata}"
    return "tamam", ""


def tara(a: Ayarlar,
         simdi: Callable[[], float] = time.time,
         voltaj: Callable[[], bool] = voltaj_dusuk_mu,
         yenile: Callable[[Ayarlar], bool] = _jellyfin_yenile,
         yoklama_araligi: float = 10.0) -> dict:
    """Tek tarama geçişi; `video.json` içeriğini döner."""
    a.calisma.mkdir(parents=True, exist_ok=True)
    with open(a.calisma / "video.kilit", "w") as kilit:
        try:
            fcntl.flock(kilit, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return _durum_oku(a.calisma / "video.json")
        return _tara_kilitli(a, simdi, voltaj, yenile, yoklama_araligi)


def _tara_kilitli(a, simdi, voltaj, yenile, yoklama_araligi) -> dict:
    calisma_json = a.calisma / "video.json"
    kayit = _durum_oku(a.video_durum)
    degisti = False
    duraklatildi = False
    isleniyor: str | None = None

    def ozet() -> dict:
        return {
            "bekleyen": sum(1 for k in kayit.values()
                            if k.get("durum") == "bekliyor"),
            "isleniyor": isleniyor,
            "duraklatildi_voltaj": duraklatildi,
            "hatalar": [f"{yol}: {k.get('mesaj', '')}"
                        for yol, k in sorted(kayit.items())
                        if k.get("durum") == "hata"],
        }

    def kaydet() -> None:
        _atomik_yaz(a.video_durum, kayit)
        _atomik_yaz(calisma_json, ozet())

    _eski_gecicileri_sil(a)
    var = {str(y.relative_to(a.kok)): y for y in adaylar(a)}
    for rel in [r for r in kayit if r not in var]:
        del kayit[rel]
        degisti = True

    hazirlar: list[str] = []
    for rel, yol in var.items():
        try:
            st = yol.stat()
        except OSError:
            continue
        k = kayit.get(rel)
        if (k is None or k.get("boyut") != st.st_size
                or k.get("mtime") != st.st_mtime):
            kayit[rel] = {"boyut": st.st_size, "mtime": st.st_mtime,
                          "durum": "gozlemde", "mesaj": ""}
        elif (k.get("durum") in ("gozlemde", "bekliyor")
              and simdi() - st.st_mtime >= _KARARLI_SANIYE):
            k["durum"] = "bekliyor"
            hazirlar.append(rel)
    kaydet()

    for rel in hazirlar:
        yol = var[rel]
        k = kayit[rel]
        if not _ayni_mi(yol, k):
            # sıra beklerken dosya değişti: yeniden gözlemle
            try:
                st = yol.stat()
                kayit[rel] = {"boyut": st.st_size, "mtime": st.st_mtime,
                              "durum": "gozlemde", "mesaj": ""}
            except OSError:
                del kayit[rel]
                degisti = True
            kaydet()
            continue
        try:
            i = incele(yol)
        except VideoHatasi as hata:
            k.update(durum="hata", mesaj=str(hata))
            kaydet()
            continue
        if karar(i) == "dokunma":
            k.update(durum="dokunma", mesaj="")
            degisti = True
            kaydet()
            continue
        hedef = hedef_adi(yol)
        if hedef != yol and hedef.exists():
            k.update(durum="hata", mesaj="aynı adlı mkv zaten var")
            kaydet()
            continue
        if voltaj():
            duraklatildi = True
            break
        isleniyor = rel
        kaydet()
        sonuc, mesaj = _donustur(yol, hedef, gecici_adi(yol), i, voltaj,
                                 yoklama_araligi, lambda: _ayni_mi(yol, k))
        isleniyor = None
        if sonuc == "voltaj":
            duraklatildi = True
            kaydet()
            break
        if sonuc == "degisti":
            try:
                st = yol.stat()
                kayit[rel] = {"boyut": st.st_size, "mtime": st.st_mtime,
                              "durum": "gozlemde", "mesaj": ""}
            except OSError:
                del kayit[rel]
                degisti = True
        elif sonuc == "hata":
            k.update(durum="hata", mesaj=mesaj)
        else:
            del kayit[rel]
            st = hedef.stat()
            kayit[str(hedef.relative_to(a.kok))] = {
                "boyut": st.st_size, "mtime": st.st_mtime,
                "durum": "hazir", "mesaj": ""}
            degisti = True
        kaydet()

    kaydet()
    if degisti:
        try:
            yenile(a)
        except Exception:
            pass
    return ozet()


def calistir(a: Ayarlar) -> int:
    if not disk_bagli_mi(a):
        print(f"Disk bulunamadı: {a.kok} bağlı değil, tarama yapılmadı.",
              file=sys.stderr)
        return 2
    tara(a)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    ayri = argparse.ArgumentParser(prog="kutu.video",
                                   description="Aile Kutusu video hazırlayıcı")
    ayri.add_subparsers(dest="komut", required=True).add_parser(
        "tara", help="Filmler ve Diziler klasörlerini tara")
    ayri.parse_args(argv)
    return calistir(yukle())


if __name__ == "__main__":
    sys.exit(main())
