"""Çevrimdışı Türkiye haritası indiricisi (kutu.harita) testleri.

İnternet gerekmez: yapım listesi ve go-pmtiles arşivi yerel http.server'dan,
`pmtiles` komutu sahte bir betikten gelir.
"""
import functools
import hashlib
import http.server
import io
import json
import os
import subprocess
import tarfile
import threading
from pathlib import Path

import pytest

from kutu import harita
from kutu.ayarlar import Ayarlar
from kutu.harita import (
    HaritaHatasi,
    arsiv_adi,
    boyut_coz,
    calistir,
    cikar,
    en_yeni_yapim,
    mimari_coz,
    pmtiles_ikilisi,
)

KOK = Path(__file__).resolve().parent.parent
G = 1024**3


def _yapim(anahtar, surum="4.15.2"):
    return {"key": anahtar, "size": 140 * 10**9, "b3sum": "x",
            "uploaded": "2026-12-15T09:03:44.268Z", "version": surum}


# --- saf işlevler -------------------------------------------------------------

def test_sabitler():
    assert harita.PMTILES_SURUM == "1.31.2"
    assert harita.KUTU == (25.6, 35.8, 44.9, 42.2)
    assert harita.YAPIM_LISTESI == "https://build-metadata.protomaps.dev/builds.json"
    assert harita.YAPIM_TABANI == "https://build.protomaps.com/"
    assert harita.YEDEK_GB == 5
    assert Ayarlar().harita == Path("/srv/kutu/harita")
    assert Ayarlar(kok=Path("/x")).harita == Path("/x/harita")


def test_en_yeni_yapim_anahtar_adina_gore():
    liste = [_yapim("20261213.pmtiles"), _yapim("20261215.pmtiles"),
             _yapim("20261214.pmtiles"), _yapim("20230918.pmtiles", "0.0.0")]
    assert en_yeni_yapim(json.dumps(liste)) == "20261215.pmtiles"


def test_en_yeni_yapim_yalniz_v4_semasi():
    # Gömülü @protomaps/basemaps stili v4 karo şemasına göre; başka şema atlanır.
    liste = [_yapim("20261215.pmtiles"), _yapim("20270101.pmtiles", "5.0.0"),
             _yapim("20231002.pmtiles", "3.7.1"), {"key": "notlar.txt", "version": "4.1.0"}]
    assert en_yeni_yapim(json.dumps(liste)) == "20261215.pmtiles"


@pytest.mark.parametrize("metin", ["[]", "{}", "bozuk", json.dumps([_yapim("20230918.pmtiles", "3.0.0")])])
def test_en_yeni_yapim_bulunamazsa_hata(metin):
    with pytest.raises(HaritaHatasi):
        en_yeni_yapim(metin)


def test_mimari_ve_arsiv_adi():
    assert mimari_coz("aarch64") == "arm64"
    assert mimari_coz("arm64") == "arm64"
    assert mimari_coz("x86_64") == "x86_64"
    assert mimari_coz("AMD64") == "x86_64"
    with pytest.raises(HaritaHatasi):
        mimari_coz("armv7l")
    # goreleaser adları (sürüm sayfasında doğrulandı, 2026-12-16)
    assert arsiv_adi("arm64") == "go-pmtiles_1.31.2_Linux_arm64.tar.gz"
    assert arsiv_adi("x86_64") == "go-pmtiles_1.31.2_Linux_x86_64.tar.gz"
    assert set(harita.PMTILES_SHA256) == {"arm64", "x86_64"}
    for deger in harita.PMTILES_SHA256.values():
        assert len(deger) == 64 and int(deger, 16) >= 0


def test_boyut_coz():
    cikti = ("2026/12/16 00:20:41 extract.go:612: Extract transferred 1.7 GB "
             "(overfetch 0.05) for an archive size of 1.6 GB\n")
    assert boyut_coz(cikti) == 1_600_000_000
    assert boyut_coz("... for an archive size of 806 kB") == 806_000
    assert boyut_coz("... for an archive size of 51 MB") == 51_000_000
    assert boyut_coz("... for an archive size of 12 B") == 12
    assert boyut_coz("başka bir şey") is None


# --- yerel sunucu ve sahte araçlar -------------------------------------------

@pytest.fixture
def sunucu(tmp_path):
    kok = tmp_path / "www"
    kok.mkdir()
    isleyici = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(kok))
    isleyici.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), isleyici)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield kok, f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def _tarball(icerik: bytes, ad="pmtiles") -> bytes:
    tampon = io.BytesIO()
    with tarfile.open(fileobj=tampon, mode="w:gz") as tar:
        for dosya, veri in ((ad, icerik), ("LICENSE", b"BSD-3"), ("README.md", b"x")):
            bilgi = tarfile.TarInfo(dosya)
            bilgi.size = len(veri)
            bilgi.mode = 0o755
            tar.addfile(bilgi, io.BytesIO(veri))
    return tampon.getvalue()


def test_pmtiles_ikilisi_indirir_dogrular_ve_tekrar_indirmez(tmp_path, sunucu):
    kok, adres = sunucu
    arsiv = _tarball(b"#!/bin/sh\necho sahte-pmtiles\n")
    surum = kok / "v1.31.2"
    surum.mkdir()
    (surum / "go-pmtiles_1.31.2_Linux_arm64.tar.gz").write_bytes(arsiv)
    hedef = tmp_path / "arac"
    yol = pmtiles_ikilisi(hedef, taban_url=f"{adres}/v1.31.2/", mimari="arm64",
                          saglamalar={"arm64": hashlib.sha256(arsiv).hexdigest()})
    assert yol.parent == hedef
    assert yol.read_bytes() == b"#!/bin/sh\necho sahte-pmtiles\n"
    assert os.access(yol, os.X_OK)
    assert subprocess.run([str(yol)], capture_output=True, text=True).stdout == "sahte-pmtiles\n"
    assert sorted(p.name for p in hedef.iterdir()) == [yol.name]  # geçici dosya kalmaz
    # Sunucuda artık yok: var olan ikili yeniden indirilmeden kullanılır.
    (surum / "go-pmtiles_1.31.2_Linux_arm64.tar.gz").unlink()
    assert pmtiles_ikilisi(hedef, taban_url=f"{adres}/v1.31.2/", mimari="arm64",
                           saglamalar={"arm64": "0" * 64}) == yol


def test_pmtiles_ikilisi_saglama_uyusmazsa_hata(tmp_path, sunucu):
    kok, adres = sunucu
    arsiv = _tarball(b"kotu")
    (kok / "go-pmtiles_1.31.2_Linux_x86_64.tar.gz").write_bytes(arsiv)
    hedef = tmp_path / "arac"
    with pytest.raises(HaritaHatasi, match="SHA-256"):
        pmtiles_ikilisi(hedef, taban_url=f"{adres}/", mimari="x86_64",
                        saglamalar={"x86_64": hashlib.sha256(b"baska").hexdigest()})
    assert not hedef.exists() or not any(hedef.iterdir())


def test_pmtiles_ikilisi_indirilemezse_hata(tmp_path, sunucu):
    _, adres = sunucu
    with pytest.raises(HaritaHatasi):
        pmtiles_ikilisi(tmp_path / "arac", taban_url=f"{adres}/yok/", mimari="arm64",
                        saglamalar={"arm64": "0" * 64})


def test_pmtiles_ikilisi_arsivde_ikili_yoksa_hata(tmp_path, sunucu):
    kok, adres = sunucu
    arsiv = _tarball(b"x", ad="baska")
    (kok / "go-pmtiles_1.31.2_Linux_arm64.tar.gz").write_bytes(arsiv)
    with pytest.raises(HaritaHatasi):
        pmtiles_ikilisi(tmp_path / "arac", taban_url=f"{adres}/", mimari="arm64",
                        saglamalar={"arm64": hashlib.sha256(arsiv).hexdigest()})


SAHTE_PMTILES = r"""#!/bin/sh
printf '%s\n' "$*" >> "$(dirname "$0")/kayit.txt"
case "$1" in
  extract)
    for a in "$@"; do
      if [ "$a" = --dry-run ]; then
        echo "extract.go:612: Extract transferred 1.1 kB (overfetch 0.05) for an archive size of ${SAHTE_BOYUT:-1.0 kB}" >&2
        exit 0
      fi
    done
    [ -n "${SAHTE_EXTRACT_HATA:-}" ] && { printf 'yarim' > "$3"; exit 1; }
    printf 'PMTILES-VERI' > "$3" ;;
  verify)
    [ -f "$2" ] || exit 3
    exit "${SAHTE_VERIFY:-0}" ;;
esac
"""


@pytest.fixture
def sahte_pmtiles(tmp_path):
    klasor = tmp_path / "sahte-arac"
    klasor.mkdir()
    yol = klasor / "pmtiles"
    yol.write_text(SAHTE_PMTILES)
    yol.chmod(0o755)
    return yol


def _kayit(arac):
    k = arac.parent / "kayit.txt"
    return k.read_text().splitlines() if k.exists() else []


def test_cikar_basarili(tmp_path, sahte_pmtiles):
    hedef = tmp_path / "harita" / "turkiye.pmtiles"
    hedef.parent.mkdir()
    cikar(sahte_pmtiles, "https://ornek/20261215.pmtiles", hedef)
    assert hedef.read_bytes() == b"PMTILES-VERI"
    assert oct(hedef.stat().st_mode & 0o777) == "0o644"  # nginx okuyabilsin
    assert not (hedef.parent / "turkiye.pmtiles.part").exists()
    extract, verify = _kayit(sahte_pmtiles)
    assert extract.startswith(f"extract https://ornek/20261215.pmtiles {hedef}.part ")
    assert "--bbox=25.6,35.8,44.9,42.2" in extract.split()
    assert any(a.startswith("--download-threads=") for a in extract.split())
    assert verify == f"verify {hedef}.part"


@pytest.mark.parametrize("ortam", [{"SAHTE_VERIFY": "1"}, {"SAHTE_EXTRACT_HATA": "1"}])
def test_cikar_hata_part_silinir_eski_kalir(tmp_path, sahte_pmtiles, monkeypatch, ortam):
    for k, v in ortam.items():
        monkeypatch.setenv(k, v)
    hedef = tmp_path / "turkiye.pmtiles"
    hedef.write_bytes(b"ESKI")
    with pytest.raises(HaritaHatasi):
        cikar(sahte_pmtiles, "https://ornek/x.pmtiles", hedef)
    assert not (tmp_path / "turkiye.pmtiles.part").exists()
    assert hedef.read_bytes() == b"ESKI"


def test_cikar_eski_part_temizlenir(tmp_path, sahte_pmtiles):
    hedef = tmp_path / "turkiye.pmtiles"
    (tmp_path / "turkiye.pmtiles.part").write_bytes(b"onceki yarim")
    cikar(sahte_pmtiles, "https://ornek/x.pmtiles", hedef)
    assert hedef.read_bytes() == b"PMTILES-VERI"


# --- calistir -----------------------------------------------------------------

def _liste(kok, *anahtarlar):
    (kok / "builds.json").write_text(json.dumps([_yapim(a) for a in anahtarlar]))


def _calistir(ayarlar, adres, arac, **ek):
    return calistir(ayarlar, liste_url=f"{adres}/builds.json",
                    yapim_tabani=f"{adres}/yapim/", arac=arac, **ek)


def test_calistir_disk_bagli_degilse_durur(tmp_path, monkeypatch, sahte_pmtiles, capsys):
    monkeypatch.delenv("KUTU_DISK_KONTROL", raising=False)
    kok = tmp_path / "bagli-degil"
    kok.mkdir()
    a = Ayarlar(kok=kok, calisma=tmp_path / "calisma")
    assert _calistir(a, "http://127.0.0.1:1", sahte_pmtiles) == 2
    assert not (kok / "harita").exists()
    assert _kayit(sahte_pmtiles) == []
    # Tüm "!!" satırları aynı akışta (stdout)
    cikti = capsys.readouterr()
    assert "!! Disk bağlı değil" in cikti.out and cikti.err == ""


def test_calistir_basarida_bilgi_json(ayarlar, sunucu, sahte_pmtiles, capsys):
    kok, adres = sunucu
    _liste(kok, "20261214.pmtiles", "20261215.pmtiles")
    assert _calistir(ayarlar, adres, sahte_pmtiles) == 0
    hedef = ayarlar.harita / "turkiye.pmtiles"
    assert hedef.read_bytes() == b"PMTILES-VERI"
    bilgi = json.loads((ayarlar.harita / "bilgi.json").read_text(encoding="utf-8"))
    assert bilgi == {"yapim": "20261215.pmtiles", "tarih": "2026-12-15",
                     "boyut": len(b"PMTILES-VERI")}
    cagri = _kayit(sahte_pmtiles)
    assert cagri[0].startswith(f"extract {adres}/yapim/20261215.pmtiles ")
    assert "--dry-run" in cagri[0].split()
    assert cagri[1].startswith(f"extract {adres}/yapim/20261215.pmtiles ")
    assert cagri[2].startswith("verify ")
    cikti = capsys.readouterr().out
    assert "20261215.pmtiles" in cikti
    assert "Türkiye haritası" in cikti


def test_calistir_ayni_yapim_varsa_gunceldir(ayarlar, sunucu, sahte_pmtiles, capsys):
    kok, adres = sunucu
    _liste(kok, "20261215.pmtiles")
    ayarlar.harita.mkdir()
    (ayarlar.harita / "turkiye.pmtiles").write_bytes(b"VAR")
    (ayarlar.harita / "bilgi.json").write_text(json.dumps(
        {"yapim": "20261215.pmtiles", "tarih": "2026-12-15", "boyut": 3}))
    assert _calistir(ayarlar, adres, sahte_pmtiles) == 0
    assert _kayit(sahte_pmtiles) == []
    assert "güncel" in capsys.readouterr().out
    # --zorla: aynı yapım yeniden çıkarılır
    assert _calistir(ayarlar, adres, sahte_pmtiles, zorla=True) == 0
    assert (ayarlar.harita / "turkiye.pmtiles").read_bytes() == b"PMTILES-VERI"


def test_calistir_dosya_silinmisse_yeniden_indirir(ayarlar, sunucu, sahte_pmtiles):
    kok, adres = sunucu
    _liste(kok, "20261215.pmtiles")
    ayarlar.harita.mkdir()
    (ayarlar.harita / "bilgi.json").write_text(json.dumps({"yapim": "20261215.pmtiles"}))
    assert _calistir(ayarlar, adres, sahte_pmtiles) == 0
    assert (ayarlar.harita / "turkiye.pmtiles").read_bytes() == b"PMTILES-VERI"


def test_calistir_yer_yetersizse_1(ayarlar, sunucu, sahte_pmtiles, monkeypatch, capsys):
    kok, adres = sunucu
    _liste(kok, "20261215.pmtiles")
    monkeypatch.setenv("SAHTE_BOYUT", "1.6 GB")
    toplam = 100 * G
    monkeypatch.setattr(harita.shutil, "disk_usage",
                        lambda p: harita.shutil._ntuple_diskusage(toplam, toplam - 6 * G, 6 * G))
    assert _calistir(ayarlar, adres, sahte_pmtiles) == 1  # 1,6 GB + 5 GB pay > 6 GB
    assert not (ayarlar.harita / "turkiye.pmtiles").exists()
    assert all(not c.startswith("extract") or "--dry-run" in c for c in _kayit(sahte_pmtiles))
    assert "yer yok" in capsys.readouterr().out


def test_calistir_boyut_bilinmezse_2_gb_varsayilir(ayarlar, sunucu, sahte_pmtiles, monkeypatch):
    kok, adres = sunucu
    _liste(kok, "20261215.pmtiles")
    monkeypatch.setenv("SAHTE_BOYUT", "?")
    toplam = 100 * G
    monkeypatch.setattr(harita.shutil, "disk_usage",
                        lambda p: harita.shutil._ntuple_diskusage(toplam, toplam - 6 * G, 6 * G))
    assert _calistir(ayarlar, adres, sahte_pmtiles) == 1  # 2 GB + 5 GB > 6 GB
    monkeypatch.setattr(harita.shutil, "disk_usage",
                        lambda p: harita.shutil._ntuple_diskusage(toplam, toplam - 8 * G, 8 * G))
    assert _calistir(ayarlar, adres, sahte_pmtiles) == 0


def test_calistir_liste_alinamazsa_1(ayarlar, sunucu, sahte_pmtiles, capsys):
    _, adres = sunucu  # builds.json yok → 404
    assert _calistir(ayarlar, adres, sahte_pmtiles) == 1
    cikti = capsys.readouterr().out
    assert "!!" in cikti and "İnternet bağlantısını kontrol edin" in cikti
    assert _kayit(sahte_pmtiles) == []


def test_calistir_uyumlu_yapim_yoksa_guncelleme_ister(ayarlar, sunucu, sahte_pmtiles, capsys):
    kok, adres = sunucu
    (kok / "builds.json").write_text(json.dumps([_yapim("20270101.pmtiles", "5.0.0")]))
    assert _calistir(ayarlar, adres, sahte_pmtiles) == 1
    cikti = capsys.readouterr().out
    assert "!! Protomaps harita biçimi değişmiş" in cikti
    assert "VanBox güncellenmeli" in cikti
    assert "İnternet" not in cikti
    assert _kayit(sahte_pmtiles) == []
    assert not ayarlar.harita.exists()


def test_uyumlu_yapim_yok_hatasi_ayri_tur():
    with pytest.raises(harita.UyumluYapimYok):
        en_yeni_yapim(json.dumps([_yapim("20270101.pmtiles", "5.0.0")]))
    with pytest.raises(HaritaHatasi) as h:
        en_yeni_yapim("bozuk")
    assert not isinstance(h.value, harita.UyumluYapimYok)


def test_calistir_cikarma_hatasi_1(ayarlar, sunucu, sahte_pmtiles, monkeypatch, capsys):
    kok, adres = sunucu
    _liste(kok, "20261215.pmtiles")
    monkeypatch.setenv("SAHTE_VERIFY", "1")
    assert _calistir(ayarlar, adres, sahte_pmtiles) == 1
    assert not (ayarlar.harita / "bilgi.json").exists()
    assert not list(ayarlar.harita.glob("*.part"))


def test_main_argumanlari(monkeypatch):
    cagrilar = []
    monkeypatch.setattr(harita, "calistir", lambda a, zorla=False: cagrilar.append(zorla) or 0)
    assert harita.main(["indir"]) == 0
    assert harita.main(["indir", "--zorla"]) == 0
    assert cagrilar == [False, True]
    with pytest.raises(SystemExit):
        harita.main([])


# --- harita-indir.sh ------------------------------------------------------------

@pytest.fixture
def indir_betigi(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "python3").write_text(
        "#!/bin/bash\nprintf '%s\\n' \"$*\" \"$PYTHONPATH\" > \"$SAHTE_KAYIT\"\n")
    (bin_ / "python3").chmod(0o755)
    kayit = tmp_path / "kayit.txt"

    def calistir(*args, euid="0"):
        env = {"PATH": f"{bin_}:{os.environ['PATH']}", "SAHTE_KAYIT": str(kayit),
               "KUR_TEST_EUID": euid, "LANG": "C.UTF-8", "TERM": "xterm"}
        s = subprocess.run(["bash", str(KOK / "harita-indir.sh"), *args],
                           capture_output=True, text=True, env=env, timeout=30)
        return s, (kayit.read_text().splitlines() if kayit.exists() else None)
    return calistir


def test_harita_indir_root_ister(indir_betigi):
    s, kayit = indir_betigi(euid="1000")
    assert s.returncode == 1
    assert "root" in s.stderr and "sudo" in s.stderr
    assert kayit is None


def test_harita_indir_modulu_calistirir(indir_betigi):
    s, kayit = indir_betigi("--zorla")
    assert s.returncode == 0, s.stderr
    assert kayit == ["-m kutu.harita indir --zorla", "/opt/aile-kutusu"]
    assert "tmux" in s.stdout  # SSH koparsa yarıda kalmasın önerisi


def test_python_urllib_kimligi_reddedilse_de_calisir(tmp_path):
    """build-metadata.protomaps.dev "Python-urllib" kimliğini 403 ile reddeder (2026-12-16)."""
    liste = json.dumps([_yapim("20261215.pmtiles")]).encode()
    arsiv = _tarball(b"ikili")

    class Isleyici(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("User-Agent", "").startswith("Python-urllib"):
                self.send_response(403)
                self.end_headers()
                return
            govde = liste if self.path == "/builds.json" else arsiv
            self.send_response(200)
            self.send_header("Content-Length", str(len(govde)))
            self.end_headers()
            self.wfile.write(govde)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Isleyici)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        adres = f"http://127.0.0.1:{srv.server_address[1]}"
        assert en_yeni_yapim(harita._al(f"{adres}/builds.json")) == "20261215.pmtiles"
        yol = pmtiles_ikilisi(tmp_path / "arac", taban_url=f"{adres}/", mimari="arm64",
                              saglamalar={"arm64": hashlib.sha256(arsiv).hexdigest()})
        assert yol.read_bytes() == b"ikili"
    finally:
        srv.shutdown()
        srv.server_close()
