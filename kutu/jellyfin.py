"""Aile Kutusu Jellyfin kurulum istemcisi (yalnızca standart kütüphane)."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from kutu import ayarlar

UYGULAMA = "AileKutusu"
_YETKI = ('MediaBrowser Client="AileKutusu", Device="kutu", '
          'DeviceId="aile-kutusu", Version="1.0"')


class JellyfinHatasi(Exception):
    def __init__(self, durum: int, govde: Any = None):
        super().__init__(f"Jellyfin HTTP {durum}: {govde}")
        self.durum = durum
        self.govde = govde


class Istemci:
    def __init__(self, url: str, belirtec: str | None = None, zaman_asimi: float = 30):
        self.url = url.rstrip("/")
        self.belirtec = belirtec
        self.zaman_asimi = zaman_asimi

    def istek(self, yontem: str, yol: str, govde: Any = None,
              sorgu: dict | None = None) -> Any:
        adres = self.url + yol
        if sorgu:
            adres += "?" + urllib.parse.urlencode(sorgu)
        yetki = _YETKI + (f', Token="{self.belirtec}"' if self.belirtec else "")
        basliklar = {"Authorization": yetki, "Accept": "application/json"}
        veri = None
        if govde is not None:
            veri = json.dumps(govde).encode("utf-8")
            basliklar["Content-Type"] = "application/json"
        if veri is None and yontem == "POST":
            veri = b""
        ist = urllib.request.Request(adres, data=veri, headers=basliklar, method=yontem)
        try:
            with urllib.request.urlopen(ist, timeout=self.zaman_asimi) as yanit:
                ham = yanit.read()
        except urllib.error.HTTPError as e:
            ham = e.read()
            try:
                icerik = json.loads(ham) if ham else None
            except ValueError:
                icerik = ham.decode("utf-8", "replace")
            raise JellyfinHatasi(e.code, icerik) from None
        if not ham:
            return None
        try:
            return json.loads(ham)
        except ValueError:
            return None


def sihirbazi_tamamla(url: str, yonetici: str, sifre: str) -> None:
    ist = Istemci(url)
    bilgi = ist.istek("GET", "/System/Info/Public")
    if bilgi and bilgi.get("StartupWizardCompleted"):
        return
    ist.istek("POST", "/Startup/Configuration", {
        "UICulture": "tr", "MetadataCountryCode": "TR",
        "PreferredMetadataLanguage": "tr"})
    ist.istek("GET", "/Startup/User")
    ist.istek("POST", "/Startup/User", {"Name": yonetici, "Password": sifre})
    ist.istek("POST", "/Startup/RemoteAccess", {
        "EnableRemoteAccess": True, "EnableAutomaticPortMapping": False})
    ist.istek("POST", "/Startup/Complete")


def giris(url: str, kullanici: str, sifre: str) -> str:
    yanit = Istemci(url).istek("POST", "/Users/AuthenticateByName",
                               {"Username": kullanici, "Pw": sifre})
    return yanit["AccessToken"]


def api_anahtari(ist: Istemci) -> str:
    def ara() -> str | None:
        yanit = ist.istek("GET", "/Auth/Keys") or {}
        for oge in yanit.get("Items", []):
            if oge.get("AppName") == UYGULAMA:
                return oge["AccessToken"]
        return None

    anahtar = ara()
    if anahtar is None:
        ist.istek("POST", "/Auth/Keys", sorgu={"app": UYGULAMA})
        anahtar = ara()
    if anahtar is None:
        raise JellyfinHatasi(0, "API anahtarı oluşturulamadı")
    return anahtar


def kullanicilari_ayarla(ist: Istemci, adlar: list[str]) -> None:
    istenen = list(adlar) + ["Misafir"]
    mevcut = {k["Name"]: k["Id"] for k in ist.istek("GET", "/Users") or []}
    for ad in istenen:
        if ad not in mevcut:
            yeni = ist.istek("POST", "/Users/New", {"Name": ad})
            mevcut[ad] = yeni["Id"]
    # Yönetici dahil herkes için politika; yönetici dışındakiler kısıtlanır.
    for ad, kid in mevcut.items():
        politika = dict((ist.istek("GET", f"/Users/{kid}") or {}).get("Policy") or {})
        politika["EnableVideoPlaybackTranscoding"] = False
        politika["EnableAudioPlaybackTranscoding"] = True
        politika["EnablePlaybackRemuxing"] = True
        if ad in istenen:
            politika["IsAdministrator"] = False
            politika["EnableContentDeletion"] = False
        ist.istek("POST", f"/Users/{kid}/Policy", politika)


def kutuphaneleri_ayarla(ist: Istemci, filmler: Path, diziler: Path) -> None:
    var = {k.get("Name") for k in ist.istek("GET", "/Library/VirtualFolders") or []}
    for ad, tur, yol in (("Filmler", "movies", filmler), ("Diziler", "tvshows", diziler)):
        if ad in var:
            continue
        ist.istek("POST", "/Library/VirtualFolders", {"LibraryOptions": {
            "PathInfos": [{"Path": str(yol)}],
            "PreferredMetadataLanguage": "tr", "MetadataCountryCode": "TR"}},
            sorgu={"name": ad, "collectionType": tur, "refreshLibrary": "false"})


def base_url_ayarla(ist: Istemci, base: str = "/jellyfin") -> bool:
    ayar = ist.istek("GET", "/System/Configuration/network") or {}
    if ayar.get("BaseUrl") == base:
        return False
    ayar["BaseUrl"] = base
    ist.istek("POST", "/System/Configuration/network", ayar)
    return True


def kutuphaneyi_yenile(a: ayarlar.Ayarlar) -> bool:
    try:
        belirtec = Path(a.jellyfin_anahtar).read_text(encoding="utf-8").strip()
        if not belirtec:
            return False
        Istemci(a.jellyfin_url, belirtec, zaman_asimi=10).istek("POST", "/Library/Refresh")
        return True
    except Exception:
        return False


def _hazir_bekle(url: str, bekleme: float) -> bool:
    son = time.monotonic() + bekleme
    while True:
        try:
            Istemci(url, zaman_asimi=5).istek("GET", "/System/Info/Public")
            return True
        except Exception:
            if time.monotonic() >= son:
                return False
            time.sleep(min(2.0, max(0.05, bekleme / 20)))


def _anahtari_yaz(yol: Path, anahtar: str) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(anahtar + "\n", encoding="utf-8")
    os.chmod(yol, 0o640)


def _kur(args: argparse.Namespace, bekleme: float) -> int:
    sifre = os.environ.get("JELLYFIN_SIFRE")
    if not sifre:
        print("Hata: yönetici şifresi JELLYFIN_SIFRE ortam değişkeninde verilmeli.",
              file=sys.stderr)
        return 1
    a = ayarlar.yukle()
    aile = [s.strip() for s in args.aile.split(",") if s.strip()]
    print("Jellyfin sunucusunun hazır olması bekleniyor...")
    if not _hazir_bekle(args.url, bekleme):
        print(f"Hata: Jellyfin {args.url} adresinde yanıt vermedi.", file=sys.stderr)
        return 1
    try:
        print("Jellyfin kurulum sihirbazı tamamlanıyor...")
        sihirbazi_tamamla(args.url, args.yonetici, sifre)
        ist = Istemci(args.url, giris(args.url, args.yonetici, sifre))
        print("Kullanıcılar ve oynatma politikaları ayarlanıyor...")
        kullanicilari_ayarla(ist, aile)
        print("Filmler ve Diziler kütüphaneleri ayarlanıyor...")
        kutuphaneleri_ayarla(ist, a.filmler, a.diziler)
        print("API anahtarı hazırlanıyor...")
        _anahtari_yaz(Path(a.jellyfin_anahtar), api_anahtari(ist))
        print("Temel adres (/jellyfin) ayarlanıyor...")
        degisti = base_url_ayarla(ist)
    except (JellyfinHatasi, OSError, KeyError) as e:
        print(f"Hata: Jellyfin kurulumu başarısız: {e}", file=sys.stderr)
        return 1
    if degisti:
        print("Temel adres değişti; Jellyfin'in yeniden başlatılması gerekiyor.")
        return 10
    print("Jellyfin kurulumu tamamlandı.")
    return 0


def main(argv: list[str] | None = None, bekleme: float = 120) -> int:
    ap = argparse.ArgumentParser(prog="kutu.jellyfin",
                                 description="Aile Kutusu Jellyfin kurulumu")
    alt = ap.add_subparsers(dest="komut", required=True)
    kur = alt.add_parser("kur", help="Jellyfin ilk kurulumunu yap")
    kur.add_argument("--url", default="http://127.0.0.1:8096")
    kur.add_argument("--yonetici", required=True)
    kur.add_argument("--aile", default="", help="virgülle ayrılmış kullanıcı adları")
    args = ap.parse_args(argv)
    return _kur(args, bekleme)


if __name__ == "__main__":
    sys.exit(main())
