import socket
import stat
import threading
import time
from pathlib import Path

import pytest

from kutu import jellyfin
from kutu.ayarlar import Ayarlar
from sahte_jellyfin import SahteJellyfin


@pytest.fixture
def sahte():
    s = SahteJellyfin()
    yield s
    s.kapat()


def _yollar(s, yontem=None):
    return [(i["yontem"], i["yol"]) for i in s.istekler
            if yontem is None or i["yontem"] == yontem]


def test_sihirbaz_sirasi(sahte):
    jellyfin.sihirbazi_tamamla(sahte.url, "baba", "gizli")
    assert _yollar(sahte) == [
        ("GET", "/System/Info/Public"),
        ("POST", "/Startup/Configuration"),
        ("GET", "/Startup/User"),
        ("POST", "/Startup/User"),
        ("POST", "/Startup/RemoteAccess"),
        ("POST", "/Startup/Complete"),
    ]
    g = [i["govde"] for i in sahte.istekler]
    assert g[1] == {"UICulture": "tr", "MetadataCountryCode": "TR",
                    "PreferredMetadataLanguage": "tr"}
    assert g[3] == {"Name": "baba", "Password": "gizli"}
    assert g[4] == {"EnableRemoteAccess": True, "EnableAutomaticPortMapping": False}
    assert sahte.istekler[1]["tur"] == "application/json"
    assert sahte.istekler[0]["yetki"].startswith('MediaBrowser Client="AileKutusu"')
    assert sahte.tamamlandi


def test_sihirbaz_tamamsa_dokunmaz():
    s = SahteJellyfin(tamamlandi=True)
    try:
        jellyfin.sihirbazi_tamamla(s.url, "baba", "gizli")
        assert _yollar(s) == [("GET", "/System/Info/Public")]
    finally:
        s.kapat()


def _yonetici_hazir(sahte):
    jellyfin.sihirbazi_tamamla(sahte.url, "baba", "gizli")
    belirtec = jellyfin.giris(sahte.url, "baba", "gizli")
    return jellyfin.Istemci(sahte.url, belirtec)


def test_giris_belirtec_dondurur(sahte):
    jellyfin.sihirbazi_tamamla(sahte.url, "baba", "gizli")
    assert jellyfin.giris(sahte.url, "baba", "gizli") == "belirtec-id1"
    son = sahte.istekler[-1]
    assert son["govde"] == {"Username": "baba", "Pw": "gizli"}


def test_istemci_belirtec_basligi(sahte):
    ist = jellyfin.Istemci(sahte.url, "tok")
    ist.istek("GET", "/System/Info/Public")
    assert sahte.istekler[-1]["yetki"].endswith(', Token="tok"')


def test_istemci_bos_yanit_none(sahte):
    ist = jellyfin.Istemci(sahte.url)
    assert ist.istek("POST", "/Startup/Complete") is None


def test_istemci_http_hatasi(sahte):
    ist = jellyfin.Istemci(sahte.url)
    with pytest.raises(jellyfin.JellyfinHatasi) as e:
        ist.istek("GET", "/yok")
    assert e.value.durum == 404


def test_kullanicilar_ve_politika(sahte):
    ist = _yonetici_hazir(sahte)
    jellyfin.kullanicilari_ayarla(ist, ["Ali", "Ayşe"])
    adlar = sorted(k["Name"] for k in sahte.kullanicilar.values())
    assert adlar == ["Ali", "Ayşe", "Misafir", "baba"]
    for k in sahte.kullanicilar.values():
        p = k["Policy"]
        assert p["EnableVideoPlaybackTranscoding"] is False
        assert p["EnableAudioPlaybackTranscoding"] is True
        assert p["EnablePlaybackRemuxing"] is True
        # diğer anahtarlar korunur
        assert p["LoginAttemptsBeforeLockout"] == -1
        assert p["AuthenticationProviderId"].startswith("Jellyfin.")
        if k["Name"] == "baba":
            assert p["IsAdministrator"] is True
        else:
            assert p["IsAdministrator"] is False
            assert p["EnableContentDeletion"] is False
            # giriş ekranında görünmeli (Jellyfin varsayılanı gizli)
            assert p["IsHidden"] is False
    yeni = [i for i in sahte.istekler if i["yol"] == "/Users/New"]
    assert all("Password" not in (i["govde"] or {}) for i in yeni)


def test_kullanicilar_ikinci_kez_tekrar_olusmaz(sahte):
    ist = _yonetici_hazir(sahte)
    jellyfin.kullanicilari_ayarla(ist, ["Ali"])
    jellyfin.kullanicilari_ayarla(ist, ["Ali"])
    assert len([i for i in sahte.istekler if i["yol"] == "/Users/New"]) == 2
    assert len(sahte.kullanicilar) == 3


def test_kutuphaneler_bir_kez(sahte, tmp_path):
    ist = jellyfin.Istemci(sahte.url)
    f, d, r = tmp_path / "filmler", tmp_path / "diziler", tmp_path / "rehberler"
    for k in (f, d, r):
        k.mkdir()
    jellyfin.kutuphaneleri_ayarla(ist, f, d, r)
    jellyfin.kutuphaneleri_ayarla(ist, f, d, r)
    posts = [i for i in sahte.istekler
             if i["yontem"] == "POST" and i["yol"] == "/Library/VirtualFolders"]
    assert len(posts) == 3
    assert posts[0]["sorgu"] == {"name": "Filmler", "collectionType": "movies",
                                 "refreshLibrary": "false"}
    assert posts[0]["govde"] == {"LibraryOptions": {
        "PathInfos": [{"Path": str(f)}],
        "PreferredMetadataLanguage": "tr", "MetadataCountryCode": "TR"}}
    assert posts[1]["sorgu"]["name"] == "Diziler"
    assert posts[1]["sorgu"]["collectionType"] == "tvshows"
    assert posts[2]["sorgu"]["name"] == "Rehberler"
    assert posts[2]["sorgu"]["collectionType"] == "homevideos"
    assert posts[2]["govde"]["LibraryOptions"]["PathInfos"] == [{"Path": str(r)}]


def test_api_anahtari_yeniden_kullanilir(sahte):
    ist = jellyfin.Istemci(sahte.url, "t")
    a1 = jellyfin.api_anahtari(ist)
    a2 = jellyfin.api_anahtari(ist)
    assert a1 == a2 == "anahtar1"
    assert len([i for i in sahte.istekler
                if i["yontem"] == "POST" and i["yol"] == "/Auth/Keys"]) == 1


def test_base_url_degisince_true(sahte):
    ist = jellyfin.Istemci(sahte.url, "t")
    assert jellyfin.base_url_ayarla(ist) is True
    assert sahte.ag["BaseUrl"] == "/jellyfin"
    assert sahte.ag["EnableHttps"] is False  # diğer alanlar korunur
    assert jellyfin.base_url_ayarla(ist) is False


def test_marka_ayarla_bir_kez(sahte):
    sahte.marka["SplashscreenEnabled"] = True
    ist = jellyfin.Istemci(sahte.url, "t")
    assert jellyfin.marka_ayarla(ist) is True
    m = sahte.marka
    assert m["LoginDisclaimer"] == "VanBox — Yolculukta bilgi ve eğlence hep yanında."
    assert "/marka/logo-horizontal.svg" in m["CustomCss"]
    assert "#236C6A" in m["CustomCss"]          # VanBox ana rengi
    assert "<" not in m["CustomCss"]            # yalnız CSS
    assert m["SplashscreenEnabled"] is True     # diğer alanlar korunur
    n = len(sahte.istekler)
    assert jellyfin.marka_ayarla(ist) is False
    assert _yollar(sahte)[n:] == [("GET", "/System/Configuration/branding")]


def test_marka_css_yalniz_giris_sayfasinda():
    import re
    css = jellyfin.MARKA_CSS
    govde = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    seciciler = [x.strip() for x in re.findall(r"([^{}]+)\{", govde)]
    assert seciciler
    for secici in seciciler:
        for parca in secici.split(","):
            assert parca.strip().startswith("#loginPage"), parca


def test_kur_marka_hatasi_kurulumu_durdurmaz(sahte, kur_ortami, capsys):
    sahte.marka_hatasi = True
    kod = jellyfin.main(["kur", "--url", sahte.url, "--yonetici", "baba",
                         "--aile", "Ali"], bekleme=5)
    assert kod == 10
    assert sahte.ag["BaseUrl"] == "/jellyfin"
    assert kur_ortami.read_text().strip() == "anahtar1"
    assert "Jellyfin görünüm ayarı yapılamadı, devam ediliyor" in capsys.readouterr().out
    yollar = _yollar(sahte)
    assert yollar.index(("POST", "/System/Configuration/network")) < \
        yollar.index(("GET", "/System/Configuration/branding"))
    sahte.marka_hatasi = False
    assert jellyfin.main(["kur", "--url", sahte.url, "--yonetici", "baba"], bekleme=5) == 0
    assert sahte.marka["LoginDisclaimer"].startswith("VanBox")


def test_marka_ayarla_eski_yaziyi_duzeltir(sahte):
    sahte.marka["LoginDisclaimer"] = "Aile Kutusu"
    ist = jellyfin.Istemci(sahte.url, "t")
    assert jellyfin.marka_ayarla(ist) is True
    assert sahte.marka["LoginDisclaimer"].startswith("VanBox")


def _ayar(tmp_path, url, anahtar_icerik=None):
    anahtar = tmp_path / "jf.key"
    if anahtar_icerik is not None:
        anahtar.write_text(anahtar_icerik)
    return Ayarlar(kok=tmp_path, calisma=tmp_path, jellyfin_url=url,
                   jellyfin_anahtar=anahtar)


def test_yenile_basarili(sahte, tmp_path):
    a = _ayar(tmp_path, sahte.url, "anahtar1\n")
    assert jellyfin.kutuphaneyi_yenile(a) is True
    assert sahte.yenilemeler == 1
    assert sahte.istekler[-1]["yetki"].endswith(', Token="anahtar1"')


def test_yenile_anahtar_yoksa_false(sahte, tmp_path):
    assert jellyfin.kutuphaneyi_yenile(_ayar(tmp_path, sahte.url)) is False
    assert sahte.istekler == []


def test_yenile_hata_yutulur(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    a = _ayar(tmp_path, f"http://127.0.0.1:{port}", "x")
    assert jellyfin.kutuphaneyi_yenile(a) is False


@pytest.fixture
def kur_ortami(tmp_path, monkeypatch):
    (tmp_path / "filmler").mkdir()
    (tmp_path / "diziler").mkdir()
    (tmp_path / "rehberler").mkdir()
    anahtar = tmp_path / "alt" / "jellyfin.key"
    a = Ayarlar(kok=tmp_path, calisma=tmp_path, jellyfin_anahtar=anahtar)
    monkeypatch.setattr(jellyfin.ayarlar, "yukle", lambda *x, **k: a)
    monkeypatch.setenv("JELLYFIN_SIFRE", "gizli")
    return anahtar


def test_kur_uctan_uca(sahte, kur_ortami, capsys):
    anahtar = kur_ortami
    kod = jellyfin.main(["kur", "--url", sahte.url, "--yonetici", "baba",
                         "--aile", "Ali, Ayşe,,BABA"], bekleme=5)
    assert kod == 10
    assert anahtar.read_text().strip() == "anahtar1"
    assert stat.S_IMODE(anahtar.stat().st_mode) == 0o640
    adlar = sorted(k["Name"] for k in sahte.kullanicilar.values())
    assert adlar == ["Ali", "Ayşe", "Misafir", "baba"]
    assert sahte.kullanicilar["id1"]["Policy"]["IsAdministrator"] is True
    gorunur = {k["Name"]: k["Policy"]["IsHidden"] for k in sahte.kullanicilar.values()}
    assert gorunur["Ali"] is False and gorunur["Ayşe"] is False
    assert gorunur["Misafir"] is False
    assert sorted(f["Name"] for f in sahte.klasorler) == ["Diziler", "Filmler", "Rehberler"]
    assert sahte.marka["LoginDisclaimer"].startswith("VanBox — ")
    assert "Jellyfin" in capsys.readouterr().out
    assert jellyfin.main(["kur", "--url", sahte.url, "--yonetici", "baba"],
                         bekleme=5) == 0


def test_kur_ikinci_calistirma_base_url_yonlendirmesi(kur_ortami):
    s = SahteJellyfin(yonlendir=True)
    try:
        arg = ["kur", "--url", s.url, "--yonetici", "baba", "--aile", "Ali"]
        assert jellyfin.main(arg, bekleme=5) == 10
        n = len(s.istekler)
        assert jellyfin.main(arg, bekleme=5) == 0
        yeni = s.istekler[n:]
        assert not [i for i in yeni if i["yol"].startswith("/Startup/")
                    or i["yol"].endswith("/Startup/Complete")]
        assert len(s.kullanicilar) == 3
        assert len(s.klasorler) == 3
        assert len(s.anahtarlar) == 1
        assert not [i for i in yeni if i["yontem"] == "POST"
                    and i["yol"].endswith(("/Users/New", "/VirtualFolders", "/Auth/Keys"))]
        # Sahte sunucu Base URL'yi hemen uygular (gerçeği yeniden başlatınca); ilk
        # çalıştırmadaki marka isteği yönlendirmeye takılır, ikincide yazılır.
        assert s.marka["LoginDisclaimer"].startswith("VanBox")
        n = len(s.istekler)
        assert jellyfin.main(arg, bekleme=5) == 0
        assert not [i for i in s.istekler[n:] if i["yontem"] == "POST"
                    and i["yol"].endswith("/Configuration/branding")]
    finally:
        s.kapat()


def test_istemci_yonlendirme_takip_etmez():
    s = SahteJellyfin(yonlendir=True)
    try:
        s.ag["BaseUrl"] = "/jellyfin"
        with pytest.raises(jellyfin.JellyfinHatasi) as e:
            jellyfin.Istemci(s.url).istek("GET", "/System/Info/Public")
        assert e.value.durum == 302
    finally:
        s.kapat()


def test_sihirbaz_dict_olmayan_yanit_hata():
    s = SahteJellyfin(yonlendir=True)
    try:
        s.ag["BaseUrl"] = "/jellyfin"
        with pytest.raises(jellyfin.JellyfinHatasi):
            jellyfin.sihirbazi_tamamla(s.url, "a", "b")
    finally:
        s.kapat()


def test_kutuphane_yolu_yoksa_hata_ve_yarim_kalmaz(sahte, tmp_path):
    (tmp_path / "filmler").mkdir()
    (tmp_path / "diziler").mkdir()
    with pytest.raises(jellyfin.JellyfinHatasi, match="bulunamadı"):
        jellyfin.kutuphaneleri_ayarla(jellyfin.Istemci(sahte.url), tmp_path / "filmler",
                                      tmp_path / "diziler", tmp_path / "yok")
    assert sahte.klasorler == []


def test_kullanici_listesinden_yonetici_cikarilir(sahte):
    ist = _yonetici_hazir(sahte)
    jellyfin.kullanicilari_ayarla(ist, ["BABA", "Ali"], "baba")
    assert sahte.kullanicilar["id1"]["Policy"]["IsAdministrator"] is True
    assert len(sahte.kullanicilar) == 3


def test_kur_sifre_yoksa_hata(monkeypatch, capsys):
    monkeypatch.delenv("JELLYFIN_SIFRE", raising=False)
    assert jellyfin.main(["kur", "--yonetici", "baba"], bekleme=1) == 1
    assert "JELLYFIN_SIFRE" in capsys.readouterr().err


def test_kur_ayar_hatasi_turkce(monkeypatch, tmp_path, capsys):
    bozuk = tmp_path / "a.conf"
    bozuk.write_text("ZIM_YEDEK_GB=abc\n")
    monkeypatch.setenv("KUTU_AYAR", str(bozuk))
    monkeypatch.setenv("JELLYFIN_SIFRE", "x")
    assert jellyfin.main(["kur", "--yonetici", "b"], bekleme=1) == 1
    assert "Hata" in capsys.readouterr().err


def test_kur_sunucu_gecikmeli_acilir(kur_ortami):
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        port = k.getsockname()[1]
    kutular = []

    def gec_baslat():
        time.sleep(0.6)
        kutular.append(SahteJellyfin(port=port))

    t = threading.Thread(target=gec_baslat)
    t.start()
    try:
        kod = jellyfin.main(["kur", "--url", f"http://127.0.0.1:{port}",
                             "--yonetici", "b"], bekleme=10)
        assert kod == 10
    finally:
        t.join()
        for s in kutular:
            s.kapat()


def test_kur_sunucu_hic_acilmaz(kur_ortami, capsys):
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        port = k.getsockname()[1]
    assert jellyfin.main(["kur", "--url", f"http://127.0.0.1:{port}",
                          "--yonetici", "b"], bekleme=0.5) == 1
    assert "yanıt vermedi" in capsys.readouterr().err


def test_kur_bekleme_secenegi(monkeypatch):
    """--bekleme (saniye) Jellyfin'in açılmasını bekleme süresini belirler."""
    alinan = []
    monkeypatch.setattr(jellyfin, "_kur", lambda args, bekleme: alinan.append(bekleme) or 0)
    assert jellyfin.main(["kur", "--yonetici", "b", "--bekleme", "600"]) == 0
    assert jellyfin.main(["kur", "--yonetici", "b"]) == 0
    assert alinan == [600, 120]


def test_kur_bekleme_secenegi_gercek(kur_ortami, capsys):
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        port = k.getsockname()[1]
    bas = time.monotonic()
    assert jellyfin.main(["kur", "--url", f"http://127.0.0.1:{port}",
                          "--yonetici", "b", "--bekleme", "0.5"]) == 1
    assert time.monotonic() - bas < 30
    assert "yanıt vermedi" in capsys.readouterr().err


def test_istek_zaman_asimi_60():
    # Pi 3B'de Jellyfin'in ilk istekleri yavaştır.
    assert jellyfin.Istemci("http://127.0.0.1:1").zaman_asimi == 60
