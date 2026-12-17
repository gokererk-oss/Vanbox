"""VanBox ayarları: /etc/aile-kutusu/ayarlar.conf okuyucusu."""
from __future__ import annotations

import os
import shlex
from dataclasses import dataclass, replace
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
    cihaz: str = "pi3"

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


@dataclass(frozen=True)
class Profil:
    """Cihaza (Pi 3B / Pi 5) göre değişen video ve durum eşikleri.

    `kodlayici` / `yedek_kodlayici`: ffmpeg'in video kodlayıcı argümanları.
    `cozme_argumanlari`: girdiden (-i) önce gelen çözme seçenekleri.
    """
    kisa_kenar_siniri: int
    bit_hizi_siniri: int | None
    hedef_kisa_kenar: int
    kodlayici: tuple[str, ...]
    yedek_kodlayici: tuple[str, ...] | None
    usb_uyari_mbps: int
    usb_metni: str
    adaptor_kontrol: bool
    voltaj_metni: str
    cozme_argumanlari: tuple[str, ...] = ()


_PROFILLER = {
    "pi3": Profil(
        kisa_kenar_siniri=736, bit_hizi_siniri=4_000_000,
        hedef_kisa_kenar=720,
        # h264_v4l2m2m "high" adını tanımaz; 100 = FF_PROFILE_H264_HIGH.
        kodlayici=("-c:v", "h264_v4l2m2m", "-b:v", "2500k", "-g", "60",
                   "-profile:v", "100"),
        yedek_kodlayici=("-c:v", "libx264", "-preset", "ultrafast",
                         "-crf", "23"),
        usb_uyari_mbps=480,
        usb_metni=("SSD yavaş bağlantıda. "
                   "Başka bir USB portu ya da kablo deneyin."), adaptor_kontrol=False,
        voltaj_metni=("Güç yetersiz (düşük voltaj). "
                      "Resmi 5 V / 2,5 A adaptörü kullanın."),
        # 1 GB bellek: yazılım çözme (HEVC, 4K) iş parçacıkları sınırlanır.
        cozme_argumanlari=("-threads", "2")),
    "pi5": Profil(
        kisa_kenar_siniri=1088, bit_hizi_siniri=None,
        hedef_kisa_kenar=1080,
        kodlayici=("-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                   "-profile:v", "high"),
        yedek_kodlayici=None,
        usb_uyari_mbps=5000,
        usb_metni="SSD yavaş porta takılı. Mavi (USB 3) porta takın.", adaptor_kontrol=True,
        voltaj_metni=("Güç yetersiz (düşük voltaj). "
                      "Resmi 27 W adaptörü kullanın.")),
}


def profil(a: Ayarlar) -> Profil:
    """Ayarlardaki cihaza ait profil.

    KUTU_KODLAYICI ortam değişkeni (yalnız test/tanı): birincil kodlayıcıyı
    değiştirir. Virgülle ayrılmış ffmpeg argümanları ("-c:v,libx264") ya da
    tek bir kodlayıcı adı ("libx264" -> ["-c:v", "libx264"]).
    """
    p = _PROFILLER[a.cihaz]
    ek = os.environ.get("KUTU_KODLAYICI", "").strip()
    if ek:
        parcalar = tuple(x for x in ek.split(",") if x)
        if len(parcalar) == 1:
            parcalar = ("-c:v", parcalar[0])
        p = replace(p, kodlayici=parcalar)
    return p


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
    if "CIHAZ" in d:
        if d["CIHAZ"] not in _PROFILLER:
            raise ValueError(
                f"CIHAZ pi3 ya da pi5 olmalı, bulunan: {d['CIHAZ']!r}")
        alanlar["cihaz"] = d["CIHAZ"]
    return Ayarlar(**alanlar)


def disk_bagli_mi(a: Ayarlar) -> bool:
    if os.environ.get("KUTU_DISK_KONTROL") == "0":
        return True
    return os.path.ismount(a.kok)
