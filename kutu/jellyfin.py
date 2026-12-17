"""VanBox Jellyfin kurulum istemcisi (yalnızca standart kütüphane)."""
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

UYGULAMA = "AileKutusu"  # iç ad: API anahtarı bu adla bulunur, değiştirmeyin
MARKA_YAZISI = "VanBox — Yolculukta bilgi ve eğlence hep yanında."
# Yalnız giriş ekranı (#loginPage): VanBox logosu (nginx /marka/ altından sunar) ve
# ana renk (tokens.css --primary). Diğer Jellyfin sayfalarına dokunulmaz.
MARKA_CSS = """/* VanBox (kur.sh yazar; elle değişiklikler bir sonraki kurulumda silinir) */
#loginPage .padded-left.padded-right.padded-bottom-page::before {
  content: ""; display: block; height: 4.5em; max-width: 18em; margin: 1.5em auto 1em;
  padding: 0.6em 1em; border-radius: 16px; box-sizing: border-box;
  background: #F7F5F1 url("/marka/logo-horizontal.svg") no-repeat center;
  background-size: contain; background-origin: content-box;
}
#loginPage .button-submit:not([disabled]) { background-color: #236C6A; color: #FFFFFF; }
#loginPage .emby-checkbox:checked + span + .checkboxOutline { background-color: #236C6A; border-color: #236C6A; }
"""
_YETKI = ('MediaBrowser Client="AileKutusu", Device="kutu", '
          'DeviceId="aile-kutusu", Version="1.0"')


class JellyfinHatasi(Exception):
    def __init__(self, durum: int, govde: Any = None):
        super().__init__(f"Jellyfin HTTP {durum}: {govde}")
        self.durum = durum
        self.govde = govde


class _YonlendirmeyiReddet(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # urllib 3xx'i HTTPError olarak fırlatır


_ACICI = urllib.request.build_opener(_YonlendirmeyiReddet)


class Istemci:
    # Pi 3B'de Jellyfin'in ilk istekleri yavaştır: istek başına 60 s.
    def __init__(self, url: str, belirtec: str | None = None, zaman_asimi: float = 60):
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
            with _ACICI.open(ist, timeout=self.zaman_asimi) as yanit:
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
    if not isinstance(bilgi, dict):
        raise JellyfinHatasi(0, "Jellyfin /System/Info/Public yanıtı beklenmedik biçimde")
    if bilgi.get("StartupWizardCompleted"):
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
    if not isinstance(yanit, dict) or "AccessToken" not in yanit:
        raise JellyfinHatasi(0, "Jellyfin yanıtında AccessToken yok")
    return yanit["AccessToken"]


def api_anahtari(ist: Istemci) -> str:
    def ara() -> str | None:
        yanit = ist.istek("GET", "/Auth/Keys") or {}
        for oge in yanit.get("Items", []):
            if oge.get("AppName") == UYGULAMA:
                if "AccessToken" not in oge:
                    raise JellyfinHatasi(0, "Jellyfin yanıtında AccessToken yok")
                return oge["AccessToken"]
        return None

    anahtar = ara()
    if anahtar is None:
        ist.istek("POST", "/Auth/Keys", sorgu={"app": UYGULAMA})
        anahtar = ara()
    if anahtar is None:
        raise JellyfinHatasi(0, "API anahtarı oluşturulamadı")
    return anahtar


def kullanicilari_ayarla(ist: Istemci, adlar: list[str],
                         yonetici: str | None = None) -> None:
    aile = [x for x in adlar
            if not yonetici or x.casefold() != yonetici.casefold()]
    istenen = aile + ["Misafir"]
    mevcut = {k["Name"]: k["Id"] for k in ist.istek("GET", "/Users") or []}
    for ad in istenen:
        if ad not in mevcut:
            yeni = ist.istek("POST", "/Users/New", {"Name": ad})
            if not isinstance(yeni, dict) or "Id" not in yeni:
                raise JellyfinHatasi(0, "Jellyfin yanıtında kullanıcı kimliği (Id) yok")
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
            # Jellyfin yeni kullanıcıyı gizli açar; giriş ekranında görünsün.
            politika["IsHidden"] = False
        ist.istek("POST", f"/Users/{kid}/Policy", politika)


def kutuphaneleri_ayarla(ist: Istemci, filmler: Path, diziler: Path,
                         rehberler: Path) -> None:
    var = {k.get("Name") for k in ist.istek("GET", "/Library/VirtualFolders") or []}
    kutuphaneler = (("Filmler", "movies", filmler), ("Diziler", "tvshows", diziler),
                    ("Rehberler", "homevideos", rehberler))
    for ad, tur, yol in kutuphaneler:
        if ad not in var and not Path(yol).is_dir():
            raise JellyfinHatasi(0, f"{ad} klasörü bulunamadı: {yol}")
    for ad, tur, yol in kutuphaneler:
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


def marka_ayarla(ist: Istemci) -> bool:
    """Giriş ekranına VanBox yazısı ve logosu; yalnız farklıysa yazar."""
    ayar = ist.istek("GET", "/System/Configuration/branding") or {}
    if (ayar.get("LoginDisclaimer") == MARKA_YAZISI
            and ayar.get("CustomCss") == MARKA_CSS):
        return False
    ayar["LoginDisclaimer"] = MARKA_YAZISI
    ayar["CustomCss"] = MARKA_CSS
    ist.istek("POST", "/System/Configuration/branding", ayar)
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


def _hazir_bekle(url: str, bekleme: float) -> str | None:
    """Sunucu yanıt verene kadar bekler; çalışan taban adresi döner (yoksa None).

    Base URL ayarlıysa düz adres 3xx/404 verir; o zaman /jellyfin öneki denenir.
    """
    url = url.rstrip("/")
    son = time.monotonic() + bekleme
    while True:
        for aday in (url, url + "/jellyfin"):
            try:
                if isinstance(Istemci(aday, zaman_asimi=5).istek(
                        "GET", "/System/Info/Public"), dict):
                    return aday
            except JellyfinHatasi as e:
                if not (300 <= e.durum < 400 or e.durum == 404):
                    break
            except Exception:
                break
        if time.monotonic() >= son:
            return None
        time.sleep(min(2.0, max(0.05, bekleme / 20)))


def _anahtari_yaz(yol: Path, anahtar: str) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(yol, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(anahtar + "\n")
    os.chmod(yol, 0o640)


def _kur(args: argparse.Namespace, bekleme: float) -> int:
    sifre = os.environ.get("JELLYFIN_SIFRE")
    if not sifre:
        print("Hata: yönetici şifresi JELLYFIN_SIFRE ortam değişkeninde verilmeli.",
              file=sys.stderr)
        return 1
    aile = [x.strip() for x in args.aile.split(",") if x.strip()]
    try:
        a = ayarlar.yukle()
        print("Jellyfin sunucusunun hazır olması bekleniyor...")
        url = _hazir_bekle(args.url, bekleme)
        if url is None:
            print(f"Hata: Jellyfin {args.url} adresinde yanıt vermedi.", file=sys.stderr)
            return 1
        print("Jellyfin kurulum sihirbazı tamamlanıyor...")
        sihirbazi_tamamla(url, args.yonetici, sifre)
        ist = Istemci(url, giris(url, args.yonetici, sifre))
        print("Kullanıcılar ve oynatma politikaları ayarlanıyor...")
        kullanicilari_ayarla(ist, aile, args.yonetici)
        print("Filmler, Diziler ve Rehberler kütüphaneleri ayarlanıyor...")
        kutuphaneleri_ayarla(ist, a.filmler, a.diziler, a.rehberler)
        print("API anahtarı hazırlanıyor...")
        _anahtari_yaz(Path(a.jellyfin_anahtar), api_anahtari(ist))
        print("Temel adres (/jellyfin) ayarlanıyor...")
        degisti = base_url_ayarla(ist)
    except (JellyfinHatasi, OSError, KeyError, TypeError, ValueError) as e:
        print(f"Hata: Jellyfin kurulumu başarısız: {e}", file=sys.stderr)
        return 1
    # Görünüm (VanBox giriş ekranı) isteğe bağlıdır: hata kurulumu durdurmaz.
    print("Giriş ekranı VanBox markasıyla ayarlanıyor...")
    try:
        marka_ayarla(ist)
    except (JellyfinHatasi, OSError, KeyError, TypeError, ValueError) as e:
        print(f"Uyarı: Jellyfin görünüm ayarı yapılamadı, devam ediliyor ({e}).")
    if degisti:
        print("Temel adres değişti; Jellyfin'in yeniden başlatılması gerekiyor.")
        return 10
    print("Jellyfin kurulumu tamamlandı.")
    return 0


def main(argv: list[str] | None = None, bekleme: float = 120) -> int:
    ap = argparse.ArgumentParser(prog="kutu.jellyfin",
                                 description="VanBox Jellyfin kurulumu")
    alt = ap.add_subparsers(dest="komut", required=True)
    kur = alt.add_parser("kur", help="Jellyfin ilk kurulumunu yap")
    kur.add_argument("--url", default="http://127.0.0.1:8096")
    kur.add_argument("--yonetici", required=True)
    kur.add_argument("--aile", default="", help="virgülle ayrılmış kullanıcı adları")
    kur.add_argument("--bekleme", type=float, default=None,
                     help=f"Jellyfin'in açılması için beklenecek saniye (varsayılan {bekleme:g})")
    args = ap.parse_args(argv)
    return _kur(args, bekleme if args.bekleme is None else args.bekleme)


if __name__ == "__main__":
    sys.exit(main())
