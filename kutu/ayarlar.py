"""VanBox ayarları: /etc/aile-kutusu/ayarlar.conf okuyucusu."""
from __future__ import annotations

import os
import shlex
from dataclasses import dataclass
from pathlib import Path

VARSAYILAN_YOL = Path("/etc/aile-kutusu/ayarlar.conf")


@dataclass(frozen=True)
class Ayarlar:
    kok: Path = Path("/srv/kutu")
    calisma: Path = Path("/run/aile-kutusu")
    wifi_adi: str = "VanBox"
    wifi_bant: str = "a"
    jellyfin_url: str = "http://127.0.0.1:8096/jellyfin"
    jellyfin_anahtar: Path = Path("/etc/aile-kutusu/jellyfin.key")
    zim_yedek_gb: int = 5

    @property
    def zim(self) -> Path:
        return self.kok / "zim"

    @property
    def filmler(self) -> Path:
        return self.kok / "filmler"

    @property
    def diziler(self) -> Path:
        return self.kok / "diziler"

    @property
    def rehberler(self) -> Path:
        return self.kok / "rehberler"

    @property
    def harita(self) -> Path:
        return self.kok / "harita"

    @property
    def video_durum(self) -> Path:
        return self.kok / ".video-durum.json"


def _oku(yol: Path) -> dict[str, str]:
    degerler: dict[str, str] = {}
    for satir in yol.read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#") or "=" not in satir:
            continue
        anahtar, _, ham = satir.partition("=")
        parcalar = shlex.split(ham, comments=True)
        degerler[anahtar.strip()] = parcalar[0] if parcalar else ""
    return degerler


def yukle(yol: Path | None = None) -> Ayarlar:
    if yol is None:
        yol = Path(os.environ.get("KUTU_AYAR") or VARSAYILAN_YOL)
    if not Path(yol).is_file():
        return Ayarlar()
    d = _oku(Path(yol))
    alanlar: dict = {}
    if "KOK" in d:
        alanlar["kok"] = Path(d["KOK"])
    if "CALISMA" in d:
        alanlar["calisma"] = Path(d["CALISMA"])
    if "WIFI_ADI" in d:
        alanlar["wifi_adi"] = d["WIFI_ADI"]
    if "WIFI_BANT" in d:
        alanlar["wifi_bant"] = d["WIFI_BANT"]
    if "JELLYFIN_URL" in d:
        alanlar["jellyfin_url"] = d["JELLYFIN_URL"]
    if "ZIM_YEDEK_GB" in d:
        try:
            alanlar["zim_yedek_gb"] = int(d["ZIM_YEDEK_GB"])
        except ValueError:
            raise ValueError(
                f"ZIM_YEDEK_GB sayı olmalı, bulunan: {d['ZIM_YEDEK_GB']!r}"
            ) from None
    return Ayarlar(**alanlar)


def disk_bagli_mi(a: Ayarlar) -> bool:
    if os.environ.get("KUTU_DISK_KONTROL") == "0":
        return True
    return os.path.ismount(a.kok)
