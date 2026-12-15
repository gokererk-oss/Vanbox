"""Bellek içi sahte Jellyfin sunucusu (testler için)."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


class SahteJellyfin:
    def __init__(self, tamamlandi: bool = False, yonlendir: bool = False, port: int = 0):
        self.yonlendir = yonlendir
        self.tamamlandi = tamamlandi
        self.kullanicilar: dict[str, dict] = {}
        self.klasorler: list[dict] = []
        self.anahtarlar: list[dict] = []
        self.ag = {"BaseUrl": "", "EnableHttps": False}
        self.marka = {"LoginDisclaimer": "", "CustomCss": "", "SplashscreenEnabled": False}
        self.marka_hatasi = False  # True: branding uç noktası 500 döner
        self.istekler: list[dict] = []
        self.yenilemeler = 0
        self._sayac = 0
        outer = self

        class Isleyici(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _isle(self):
                u = urlsplit(self.path)
                uzunluk = int(self.headers.get("Content-Length") or 0)
                ham = self.rfile.read(uzunluk) if uzunluk else b""
                govde = json.loads(ham) if ham else None
                sorgu = {k: v[0] for k, v in parse_qs(u.query).items()}
                outer.istekler.append({
                    "yontem": self.command, "yol": u.path, "sorgu": sorgu,
                    "govde": govde,
                    "yetki": self.headers.get("Authorization"),
                    "tur": self.headers.get("Content-Type"),
                })
                yol = u.path
                if outer.yonlendir and outer.ag["BaseUrl"]:
                    if yol == outer.ag["BaseUrl"] or yol.startswith(outer.ag["BaseUrl"] + "/"):
                        yol = yol[len(outer.ag["BaseUrl"]):] or "/"
                    else:
                        self.send_response(302)
                        self.send_header("Location", outer.ag["BaseUrl"] + "/web/")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                durum, yanit = outer._yonlendir(self.command, yol, sorgu, govde)
                if yanit is None:
                    self.send_response(durum)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                veri = json.dumps(yanit).encode()
                self.send_response(durum)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(veri)))
                self.end_headers()
                self.wfile.write(veri)

            do_GET = do_POST = _isle

        self.sunucu = ThreadingHTTPServer(("127.0.0.1", port), Isleyici)
        self.url = f"http://127.0.0.1:{self.sunucu.server_address[1]}"
        self.kanal = threading.Thread(target=self.sunucu.serve_forever, daemon=True)
        self.kanal.start()

    def kapat(self):
        self.sunucu.shutdown()
        self.sunucu.server_close()

    def _yeni_kullanici(self, ad: str) -> dict:
        self._sayac += 1
        kid = f"id{self._sayac}"
        k = {"Id": kid, "Name": ad, "Policy": {
            "IsAdministrator": False, "EnableContentDeletion": True,
            "EnableVideoPlaybackTranscoding": True,
            "EnableAudioPlaybackTranscoding": False,
            "EnablePlaybackRemuxing": False,
            "IsDisabled": False, "IsHidden": True,
            "LoginAttemptsBeforeLockout": -1,
            "AuthenticationProviderId": "Jellyfin.Server.Implementations.Users.DefaultAuthenticationProvider",
        }}
        self.kullanicilar[kid] = k
        return k

    def _yonlendir(self, yontem, yol, sorgu, govde):
        if yol == "/System/Info/Public":
            return 200, {"StartupWizardCompleted": self.tamamlandi}
        if yol == "/Startup/User" and yontem == "GET":
            return 200, {"Name": "root", "Password": ""}
        if yol == "/Startup/User" and yontem == "POST":
            k = self._yeni_kullanici(govde["Name"])
            k["Policy"]["IsAdministrator"] = True
            return 204, None
        if yol == "/Startup/Complete":
            self.tamamlandi = True
            return 204, None
        if yol.startswith("/Startup/"):
            return 204, None
        if yol == "/Users/AuthenticateByName":
            for k in self.kullanicilar.values():
                if k["Name"] == govde["Username"]:
                    return 200, {"AccessToken": "belirtec-" + k["Id"], "User": k}
            return 401, {"hata": "yetkisiz"}
        if yol == "/Auth/Keys" and yontem == "GET":
            return 200, {"Items": list(self.anahtarlar)}
        if yol == "/Auth/Keys" and yontem == "POST":
            self.anahtarlar.append({"AppName": sorgu["app"],
                                    "AccessToken": f"anahtar{len(self.anahtarlar) + 1}"})
            return 204, None
        if yol == "/Users" and yontem == "GET":
            return 200, [{"Id": k["Id"], "Name": k["Name"]} for k in self.kullanicilar.values()]
        if yol == "/Users/New":
            k = self._yeni_kullanici(govde["Name"])
            return 200, {"Id": k["Id"], "Name": k["Name"]}
        if yol.startswith("/Users/"):
            parcalar = yol.split("/")
            k = self.kullanicilar.get(parcalar[2])
            if k is None:
                return 404, {"hata": "yok"}
            if len(parcalar) == 3 and yontem == "GET":
                return 200, k
            if len(parcalar) == 4 and parcalar[3] == "Policy" and yontem == "POST":
                k["Policy"] = govde
                return 204, None
        if yol == "/Library/VirtualFolders" and yontem == "GET":
            return 200, list(self.klasorler)
        if yol == "/Library/VirtualFolders" and yontem == "POST":
            self.klasorler.append({"Name": sorgu["name"],
                                   "CollectionType": sorgu["collectionType"],
                                   "LibraryOptions": govde["LibraryOptions"]})
            return 204, None
        if yol == "/System/Configuration/network":
            if yontem == "GET":
                return 200, dict(self.ag)
            self.ag = govde
            return 204, None
        if yol == "/System/Configuration/branding":
            if self.marka_hatasi:
                return 500, {"hata": "sunucu hatası"}
            if yontem == "GET":
                return 200, dict(self.marka)
            self.marka = govde
            return 204, None
        if yol == "/Library/Refresh":
            self.yenilemeler += 1
            return 204, None
        return 404, {"hata": "bilinmeyen uç nokta"}
