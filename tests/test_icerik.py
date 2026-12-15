import functools
import hashlib
import http.server
import threading
from pathlib import Path

import pytest

from kutu.ayarlar import Ayarlar
from kutu.icerik import (
    Satir,
    eskileri_temizle,
    indir,
    katalogdan_bul,
    klasorden_bul,
    kiwix_kutuphanesini_yenile,
    listeyi_oku,
    calistir,
    sha256_dogrula,
    yer_yeterli_mi,
)

G = 1024**3
KATALOG = (Path(__file__).parent / "veri" / "katalog.xml").read_text(encoding="utf-8")


def test_listeyi_oku():
    metin = (
        "# başlık\n\n"
        "wikipedia       wikipedia_tr_all_maxi # ~9 GB\n"
        "   # girintili yorum\n"
        "other zimgit-water_en\n"
    )
    assert listeyi_oku(metin) == [
        Satir("wikipedia", "wikipedia_tr_all_maxi"),
        Satir("other", "zimgit-water_en"),
    ]


def test_katalogdan_en_yeni():
    s = katalogdan_bul(KATALOG, "wikipedia_tr_all_maxi")
    assert s is not None
    assert s.dosya == "wikipedia_tr_all_maxi_2026-10.zim"
    assert s.boyut == 9876543210
    assert s.url == (
        "https://download.kiwix.org/zim/wikipedia/wikipedia_tr_all_maxi_2026-10.zim"
    )


def test_onek_karismaz():
    s = katalogdan_bul(KATALOG, "wikipedia_en_all_maxi")
    assert s is not None and s.dosya == "wikipedia_en_all_maxi_2026-09.zim"
    assert katalogdan_bul(KATALOG, "wikipedia_en_medicine") is None
    assert katalogdan_bul(KATALOG, "wikipedia_en_all") is None
    s = katalogdan_bul(KATALOG, "wikipedia_en_medicine_maxi")
    assert s is not None and s.dosya == "wikipedia_en_medicine_maxi_2026-10.zim"
    assert katalogdan_bul(KATALOG, "yok_boyle_bir_sey") is None


def test_klasorden_bul():
    html = (
        '<a href="wikipedia_tr_all_maxi_2026-08.zim">x</a>'
        '<a href="wikipedia_tr_all_maxi_2026-10.zim">x</a>'
        '<a href="wikipedia_tr_all_maxi_nopic_2026-11.zim">x</a>'
    )
    s = klasorden_bul(html, "wikipedia", "wikipedia_tr_all_maxi")
    assert s is not None
    assert s.dosya == "wikipedia_tr_all_maxi_2026-10.zim"
    assert s.url == "https://download.kiwix.org/zim/wikipedia/wikipedia_tr_all_maxi_2026-10.zim"
    assert s.boyut is None
    assert klasorden_bul(html, "wikipedia", "baska") is None


def test_yer_kontrolu():
    assert yer_yeterli_mi(10 * G, 16 * G, 5) is True
    assert yer_yeterli_mi(12 * G, 16 * G, 5) is False


def test_sha256(tmp_path):
    f = tmp_path / "a.zim"
    f.write_bytes(b"merhaba dunya")
    h = hashlib.sha256(b"merhaba dunya").hexdigest()
    assert sha256_dogrula(f, f"{h}  a.zim\n") is True
    assert sha256_dogrula(f, f"{'0' * 64}  a.zim\n") is False
    assert sha256_dogrula(f, "") is False


@pytest.fixture
def sunucu(tmp_path):
    kok = tmp_path / "www"
    kok.mkdir()
    isleyici = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(kok))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), isleyici)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield kok, f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def test_indir_yerel_sunucu(tmp_path, sunucu):
    kok, adres = sunucu
    (kok / "x.zim").write_bytes(b"icerik" * 1000)
    hedef = tmp_path / "cikti" / "x.zim"
    hedef.parent.mkdir()
    indir(f"{adres}/x.zim", hedef)
    assert hedef.read_bytes() == b"icerik" * 1000
    assert not Path(str(hedef) + ".part").exists()


def test_indir_hata(tmp_path, sunucu):
    from kutu.icerik import IndirmeHatasi

    _, adres = sunucu
    with pytest.raises(IndirmeHatasi):
        indir(f"{adres}/yok.zim", tmp_path / "yok.zim")
    assert not (tmp_path / "yok.zim").exists()


def test_eskileri_temizle(tmp_path):
    for ad in ("x_2026-08.zim", "x_2026-09.zim.part", "x_2026-10.zim", "y_2026-01.zim"):
        (tmp_path / ad).write_bytes(b"1")
    silinen = eskileri_temizle(tmp_path, "x", "x_2026-10.zim")
    assert sorted(p.name for p in silinen) == ["x_2026-08.zim", "x_2026-09.zim.part"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["x_2026-10.zim", "y_2026-01.zim"]


def test_kutuphaneyi_yenile(tmp_path):
    zim = tmp_path / "zim"
    zim.mkdir()
    (zim / "b_2026-01.zim").write_bytes(b"1")
    (zim / "a_2026-01.zim").write_bytes(b"1")
    (zim / "c.zim.part").write_bytes(b"1")
    kayit = tmp_path / "kayit.txt"
    sahte = tmp_path / "sahte-kiwix-manage"
    sahte.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$@" > "' + str(kayit) + '"\n'
        'echo "<library/>" > "$1"\n'
    )
    sahte.chmod(0o755)
    kiwix_kutuphanesini_yenile(zim, komut=str(sahte))
    arglar = kayit.read_text().split("\n")
    assert arglar[1] == "add"
    assert arglar[2:4] == [str(zim / "a_2026-01.zim"), str(zim / "b_2026-01.zim")]
    assert (zim / "library.xml").read_text().strip() == "<library/>"
    assert not [p for p in zim.iterdir() if p.name.startswith(".library")]


def test_disk_bagli_degilse_durur(tmp_path, monkeypatch):
    monkeypatch.delenv("KUTU_DISK_KONTROL", raising=False)
    kok = tmp_path / "bagli-degil"
    kok.mkdir()
    a = Ayarlar(kok=kok, calisma=tmp_path / "calisma")
    liste = tmp_path / "icerik.conf"
    liste.write_text("wikipedia wikipedia_tr_all_maxi\n")
    assert calistir(a, liste) == 2
    assert not (kok / "zim").exists()
