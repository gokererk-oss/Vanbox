"""Video inceleme ve dönüştürme kuralı (Jellyfin'de doğrudan oynatma için)."""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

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
