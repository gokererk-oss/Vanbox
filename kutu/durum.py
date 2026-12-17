"""VanBox durum toplayıcı: kutunun sağlığını durum.json'a yazar."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Sequence

from kutu.ayarlar import Ayarlar, Profil, disk_bagli_mi, profil, yukle

ADAPTOR_YOLU = Path("/proc/device-tree/chosen/power/max_current")
SERVIS_ADLARI = {
    "kiwix": "Vikipedi (Kiwix)",
    "jellyfin": "Filmler (Jellyfin)",
    "nginx": "Web sunucusu",
    "smbd": "Ağ klasörleri (Samba)",
}


def throttled_coz(deger: int) -> dict:
    return {
        "simdi_dusuk": bool(deger & (1 << 0)),
        "daha_once_dusuk": bool(deger & (1 << 16)),
        "simdi_kisildi": bool(deger & (1 << 2)),
        "daha_once_kisildi": bool(deger & (1 << 18)),
    }


def adaptor_5a_mi(yol: Path = ADAPTOR_YOLU) -> bool | None:
    try:
        ham = Path(yol).read_bytes()
    except OSError:
        return None
    if len(ham) < 4:
        return None
    return int.from_bytes(ham[:4], "big") >= 5000


def usb_hizi(blok_aygit: str, sys_kok: Path = Path("/sys")) -> int | None:
    """Blok aygıtın gerçek sysfs yolundan yukarı çıkıp ilk `speed` dosyasını okur."""
    try:
        sys_kok = Path(os.path.realpath(sys_kok))
        yol = Path(os.path.realpath(sys_kok / "class" / "block" / blok_aygit))
        if not yol.is_dir():
            return None
        while yol != yol.parent:
            hiz = yol / "speed"
            if hiz.is_file():
                return int(hiz.read_text().strip())
            if yol == sys_kok:
                break
            yol = yol.parent
    except (OSError, ValueError):
        pass
    return None


def kitaplari_oku(library_xml: Path) -> list[dict]:
    try:
        kok = ET.parse(library_xml).getroot()
    except (OSError, ET.ParseError):
        return []
    kitaplar = []
    for b in kok.iter("book"):
        ad = Path(b.get("path", "")).name
        if ad.endswith(".zim"):
            ad = ad[:-4]
        if not ad:
            continue
        kitaplar.append({"ad": ad, "baslik": b.get("title", ad),
                         "dil": b.get("language", ""),
                         "url": f"/wiki/content/{ad}"})
    return kitaplar


def uyarilari_uret(d: dict, p: Profil) -> list[str]:
    u: list[str] = []
    disk = d.get("disk") or {}
    if not disk.get("bagli"):
        u.append("Disk bulunamadı. SSD takılı mı? Takılıysa kutuyu yeniden başlatın.")
    elif (disk.get("yuzde_dolu") or 0) >= 90:
        u.append(f"Disk dolmak üzere (%{disk['yuzde_dolu']} dolu).")
    v = d.get("voltaj") or {}
    if v.get("simdi_dusuk") or v.get("daha_once_dusuk"):
        u.append(p.voltaj_metni)
    if d.get("adaptor_5a") is False:
        u.append("Adaptör 5 A bildirmiyor; SSD'ye yeterli güç gitmeyebilir.")
    hiz = d.get("ssd_usb_mbps")
    if hiz is not None and hiz < p.usb_uyari_mbps:
        u.append("SSD yavaş porta takılı. Mavi (USB 3) porta takın.")
    s = d.get("sicaklik")
    if s is not None and s >= 80:
        u.append(f"Kutu çok ısındı ({s:.0f} °C). Havalandırmayı kontrol edin.")
    for anahtar, ad in SERVIS_ADLARI.items():
        if (d.get("servisler") or {}).get(anahtar) is False:
            u.append(f"{ad} çalışmıyor.")
    n = len((d.get("video") or {}).get("hatalar") or [])
    if n:
        u.append(f"{n} video hazırlanamadı.")
    y = d.get("ssd_yipranma")
    if y is not None and y >= 80:
        u.append(f"SSD yıpranmış (%{y}). Yedeğini alıp değiştirmeyi düşünün.")
    return u


def _komut(args: list[str], zaman: float = 10) -> str | None:
    """Komutu çalıştırıp çıktısını döner; bulunamazsa/çökerse None."""
    yol = shutil.which(args[0])
    if yol is None:
        return None
    try:
        s = subprocess.run([yol, *args[1:]], capture_output=True, text=True,
                           timeout=zaman, errors="replace")
    except (OSError, subprocess.SubprocessError):
        return None
    return s.stdout


def _disk_bilgisi(a: Ayarlar) -> dict:
    bos = {"bagli": False, "toplam": None, "bos": None, "yuzde_dolu": None}
    if not disk_bagli_mi(a):
        return bos
    try:
        k = os.statvfs(a.kok)
    except OSError:
        return bos
    toplam = k.f_blocks * k.f_frsize
    bos_alan = k.f_bavail * k.f_frsize
    kullanilan = (k.f_blocks - k.f_bfree) * k.f_frsize
    payda = kullanilan + bos_alan
    yuzde = round(100 * kullanilan / payda) if payda else None
    return {"bagli": True, "toplam": toplam, "bos": bos_alan,
            "yuzde_dolu": yuzde}


def _sicaklik(sys_kok: Path) -> float | None:
    cikti = _komut(["vcgencmd", "measure_temp"])
    if cikti:
        m = re.search(r"temp=([-\d.]+)", cikti)
        if m:
            return float(m.group(1))
    try:
        ham = (sys_kok / "class/thermal/thermal_zone0/temp").read_text()
        return int(ham.strip()) / 1000
    except (OSError, ValueError):
        return None


def _voltaj() -> dict | None:
    cikti = _komut(["vcgencmd", "get_throttled"])
    if not cikti:
        return None
    m = re.search(r"0x([0-9a-fA-F]+)", cikti)
    return throttled_coz(int(m.group(1), 16)) if m else None


def _ana_disk(a: Ayarlar, sys_kok: Path) -> str | None:
    """Kök dizinin bağlı olduğu blok aygıtın ana diskini (örn. sda) bulur."""
    cikti = _komut(["findmnt", "-n", "-o", "SOURCE", str(a.kok)])
    kaynak = cikti.strip().splitlines()[0] if cikti and cikti.strip() else ""
    if not kaynak.startswith("/dev/"):
        return None
    ad = kaynak[len("/dev/"):]
    try:
        yol = Path(os.path.realpath(sys_kok / "class" / "block" / ad))
        if (yol / "partition").exists():
            return yol.parent.name
        return ad if yol.is_dir() else None
    except OSError:
        return None


def _yipranma(ana: str) -> int | None:
    cikti = _komut(["smartctl", "-j", "-a", f"/dev/{ana}"], zaman=20)
    if not cikti:
        return None
    try:
        j = json.loads(cikti)
    except ValueError:
        return None
    try:
        n = j["nvme_smart_health_information_log"]["percentage_used"]
        return int(n)
    except (KeyError, TypeError, ValueError):
        pass
    try:
        for oz in j["ata_smart_attributes"]["table"]:
            if oz.get("id") in (177, 231, 233):
                return max(0, min(100, 100 - int(oz["value"])))
    except (KeyError, TypeError, ValueError):
        pass
    return None


def _servis(ad: str) -> bool | None:
    cikti = _komut(["systemctl", "is-active", ad])
    if cikti is None or not cikti.strip():
        return None
    return cikti.strip() == "active"


def _video_oku(a: Ayarlar) -> dict | None:
    try:
        v = json.loads((a.calisma / "video.json").read_text(
            encoding="utf-8", errors="surrogateescape"))
    except (OSError, ValueError):
        return None
    return v if isinstance(v, dict) else None


def _harita_bilgisi(a: Ayarlar, disk_bagli: bool) -> dict:
    """Ana sayfadaki Harita kartı için: turkiye.pmtiles var mı, hangi tarihli."""
    if not disk_bagli or not (a.harita / "turkiye.pmtiles").is_file():
        return {"var": False, "tarih": None}
    try:
        bilgi = json.loads((a.harita / "bilgi.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        bilgi = None
    tarih = bilgi.get("tarih") if isinstance(bilgi, dict) else None
    return {"var": True, "tarih": tarih if isinstance(tarih, str) else None}


def topla(a: Ayarlar, sys_kok: Path = Path("/sys")) -> dict:
    p = profil(a)
    disk = _disk_bilgisi(a)
    ana = _ana_disk(a, sys_kok) if disk["bagli"] else None
    d = {
        "zaman": int(time.time()),
        "wifi_adi": a.wifi_adi,
        "disk": disk,
        "sicaklik": _sicaklik(sys_kok),
        "voltaj": _voltaj(),
        "adaptor_5a": adaptor_5a_mi() if p.adaptor_kontrol else None,
        "ssd_usb_mbps": usb_hizi(ana, sys_kok) if ana else None,
        "ssd_yipranma": _yipranma(ana) if ana else None,
        "servisler": {k: _servis(k) for k in SERVIS_ADLARI},
        "kitaplar": kitaplari_oku(a.zim / "library.xml") if disk["bagli"] else [],
        "video": _video_oku(a),
        "harita": _harita_bilgisi(a, disk["bagli"]),
    }
    d["uyarilar"] = uyarilari_uret(d, p)
    return d


def _temizle(x):
    """Bozuk (surrogateescape) metinleri tarayıcının okuyabileceği UTF-8'e çevirir."""
    if isinstance(x, str):
        try:
            ham = x.encode("utf-8", "surrogateescape")
        except UnicodeEncodeError:
            ham = x.encode("utf-8", "replace")
        return ham.decode("utf-8", "replace")
    if isinstance(x, list):
        return [_temizle(i) for i in x]
    if isinstance(x, dict):
        return {_temizle(k): _temizle(v) for k, v in x.items()}
    return x


def yaz(a: Ayarlar) -> dict:
    d = _temizle(topla(a))
    a.calisma.mkdir(parents=True, exist_ok=True)
    hedef = a.calisma / "durum.json"
    fd, tmp = tempfile.mkstemp(prefix=".durum", suffix=".tmp", dir=a.calisma)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.chmod(tmp, 0o644)
        os.replace(tmp, hedef)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return d


def _boyut(n: int | None) -> str:
    if n is None:
        return "?"
    if n >= 10**12:
        return f"{n / 10**12:.1f} TB"
    return f"{n / 10**9:.0f} GB"


def metin(d: dict) -> str:
    s = []
    disk = d["disk"]
    if disk["bagli"]:
        s.append(f"Disk: {_boyut(disk['bos'])} boş / {_boyut(disk['toplam'])}")
    else:
        s.append("Disk: bağlı değil")
    if d["sicaklik"] is not None:
        s.append(f"Sıcaklık: {d['sicaklik']:.0f} °C")
    for k, ad in SERVIS_ADLARI.items():
        durum = d["servisler"].get(k)
        isaret = "?" if durum is None else ("✓" if durum else "✗")
        s.append(f"{isaret} {ad}")
    if d["uyarilar"]:
        s.append("")
        s.append("Uyarılar:")
        hatalar = (d.get("video") or {}).get("hatalar") or []
        for u in d["uyarilar"]:
            s.append(f"- {u}")
            if u.endswith("video hazırlanamadı."):
                # her biri "yol: neden"; ffmpeg mesajının yalnız ilk satırı
                s += [f"    {(h.splitlines() or [''])[0]}" for h in hatalar]
    else:
        s.append("Her şey yolunda.")
    return "\n".join(s)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="kutu.durum",
                                description="VanBox durum toplayıcı")
    alt = p.add_subparsers(dest="komut", required=True)
    alt.add_parser("yaz", help="durum.json dosyasını yazar")
    alt.add_parser("metin", help="Türkçe özet yazdırır")
    args = p.parse_args(argv)
    a = yukle()
    if args.komut == "yaz":
        yaz(a)
        return 0
    d = topla(a)
    print(metin(_temizle(d)))
    return 1 if d["uyarilar"] else 0


if __name__ == "__main__":
    sys.exit(main())
