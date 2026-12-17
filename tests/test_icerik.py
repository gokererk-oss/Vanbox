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


def test_icerik_listesi_video_rehberler():
    yol = Path(__file__).parent.parent / "config" / "icerik.conf"
    satirlar = listeyi_oku(yol.read_text(encoding="utf-8"))
    cift = {(s.klasor, s.onek) for s in satirlar}
    beklenen = {
        ("videos", "canadian-prepper_en_bugoutconcepts"),
        ("videos", "canadian-prepper_en_preppingfood"),
        ("videos", "canadian-prepper_en_winterprepping"),
        ("videos", "urban-prepper_en_all"),
        ("other", "trueprepper.com_en_all"),
        ("ted", "ted_mul_natural-disaster"),
        ("ted", "ted_mul_water"),
        ("ted", "ted_mul_health"),
        ("ted", "ted_mul_food"),
        ("other", "crashcourse_en_all"),
        ("wikipedia", "wikipedia_en_knots_maxi"),
        ("other", "scoutwiki.org_en_all_maxi"),
    }
    assert beklenen <= cift
    assert "# --- Video rehberler / Video tutorials ---" in yol.read_text(encoding="utf-8")


def test_icerik_listesi_nopic():
    """512 GB SSD: İngilizce Vikipedi resimsiz (nopic); resimli (maxi) listede yok."""
    yol = Path(__file__).parent.parent / "config" / "icerik.conf"
    metin = yol.read_text(encoding="utf-8")
    onekler = {s.onek for s in listeyi_oku(metin)}
    assert "wikipedia_en_all_nopic" in onekler
    assert "wikipedia_en_all_maxi" not in metin
    assert "wikipedia_tr_all_maxi" in onekler
    satir = [x for x in metin.splitlines() if x.startswith("wikipedia") and "en_all_nopic" in x]
    assert len(satir) == 1 and "# ~55 GB" in satir[0]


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
        '#!/bin/sh\nprintf "%s\\n" "$@" >> "' + str(kayit) + '"\n'
        'echo "<library/>" > "$1"\n'
    )
    sahte.chmod(0o755)
    kiwix_kutuphanesini_yenile(zim, komut=str(sahte))
    arglar = kayit.read_text().split("\n")
    # her ZIM için ayrı çağrı: <lib> add <zim>
    assert [arglar[i + 1 : i + 3] for i in range(0, len(arglar) - 1, 3)] == [
        ["add", str(zim / "a_2026-01.zim")],
        ["add", str(zim / "b_2026-01.zim")],
    ]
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


def test_klasorden_sol_sinir():
    html = '<a href="xwikipedia_tr_all_maxi_2026-12.zim">x</a>'
    assert klasorden_bul(html, "wikipedia", "wikipedia_tr_all_maxi") is None


def _sahte_kiwix(tmp_path):
    sahte = tmp_path / "sahte-kiwix-manage"
    kayit = tmp_path / "kayit.txt"
    sahte.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >> "' + str(kayit) + '"\necho "<library/>" > "$1"\n')
    sahte.chmod(0o755)
    return str(sahte), kayit


def _katalog(adres, ad="x_2026-10", boyut=100):
    return (
        '<feed><entry><link rel="http://opds-spec.org/acquisition/open-access" '
        f'type="application/x-zim" href="{adres}/zim/other/{ad}.zim.meta4" length="{boyut}" />'
        "</entry></feed>"
    )


def test_calistir_mutlu_yol(tmp_path, sunucu, ayarlar):
    kok, adres = sunucu
    ayarlar = Ayarlar(kok=ayarlar.kok, calisma=ayarlar.calisma, zim_yedek_gb=0)
    veri = b"zim-icerigi" * 10
    (kok / "zim" / "other").mkdir(parents=True)
    (kok / "zim" / "other" / "x_2026-10.zim").write_bytes(veri)
    (kok / "zim" / "other" / "x_2026-10.zim.sha256").write_text(
        hashlib.sha256(veri).hexdigest() + "  x_2026-10.zim\n"
    )
    (kok / "katalog.xml").write_text(_katalog(adres, boyut=len(veri)))
    ayarlar.zim.mkdir()
    (ayarlar.zim / "x_2026-08.zim").write_bytes(b"eski")
    liste = tmp_path / "icerik.conf"
    liste.write_text("other x\n")
    komut, kayit = _sahte_kiwix(tmp_path)
    assert calistir(ayarlar, liste, f"{adres}/katalog.xml", komut) == 0
    assert (ayarlar.zim / "x_2026-10.zim").read_bytes() == veri
    assert not (ayarlar.zim / "x_2026-08.zim").exists()
    assert not list(ayarlar.zim.glob("*.part"))
    assert kayit.read_text().split("\n")[1:3] == ["add", str(ayarlar.zim / "x_2026-10.zim")]
    assert (ayarlar.zim / "library.xml").exists()


def test_indirme_basarisizsa_eski_kalir(tmp_path, sunucu, ayarlar):
    kok, adres = sunucu
    ayarlar = Ayarlar(kok=ayarlar.kok, calisma=ayarlar.calisma, zim_yedek_gb=0)
    (kok / "katalog.xml").write_text(_katalog(adres))  # zim dosyası sunucuda yok
    ayarlar.zim.mkdir()
    (ayarlar.zim / "x_2026-08.zim").write_bytes(b"eski")
    (ayarlar.zim / "x_2026-09.zim.part").write_bytes(b"yarim")
    liste = tmp_path / "icerik.conf"
    liste.write_text("other x\n")
    komut, _ = _sahte_kiwix(tmp_path)
    assert calistir(ayarlar, liste, f"{adres}/katalog.xml", komut) == 1
    assert (ayarlar.zim / "x_2026-08.zim").read_bytes() == b"eski"
    assert not (ayarlar.zim / "x_2026-09.zim.part").exists()


def test_katalog_hatasi_klasore_duser(tmp_path, ayarlar, monkeypatch):
    import http.client

    import kutu.icerik as m

    monkeypatch.setattr(m.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(http.client.IncompleteRead(b"")))
    liste = tmp_path / "icerik.conf"
    liste.write_text("other x\n")
    assert calistir(ayarlar, liste, "http://127.0.0.1:1/k.xml") == 1


def _katalog_cok(adres, *adlar):
    return "<feed>" + "".join(
        '<entry><link rel="http://opds-spec.org/acquisition/open-access" '
        f'type="application/x-zim" href="{adres}/zim/other/{ad}.zim.meta4" length="10" /></entry>'
        for ad in adlar) + "</feed>"


def _eklenenler(kayit):
    arglar = kayit.read_text().split("\n")
    return [arglar[i + 2] for i in range(0, len(arglar) - 1, 3)]


def test_hepsi_zaten_varsa_kutuphane_yine_yazilir(tmp_path, sunucu, ayarlar):
    kok, adres = sunucu
    (kok / "katalog.xml").write_text(_katalog_cok(adres, "x_2026-10", "y_2026-10"))
    ayarlar.zim.mkdir()
    for ad in ("x_2026-10.zim", "y_2026-10.zim"):
        (ayarlar.zim / ad).write_bytes(b"var")
    liste = tmp_path / "icerik.conf"
    liste.write_text("other x\nother y\n")
    komut, kayit = _sahte_kiwix(tmp_path)
    assert calistir(ayarlar, liste, f"{adres}/katalog.xml", komut) == 0
    assert (ayarlar.zim / "library.xml").exists()
    assert _eklenenler(kayit) == [str(ayarlar.zim / "x_2026-10.zim"),
                                  str(ayarlar.zim / "y_2026-10.zim")]


def test_kiwix_manage_bir_zimde_basarisizsa_digerleri_eklenir(tmp_path, sunucu, ayarlar, capsys):
    kok, adres = sunucu
    (kok / "katalog.xml").write_text(_katalog_cok(adres, "a_2026-10", "b_2026-10", "c_2026-10"))
    ayarlar.zim.mkdir()
    for ad in ("a_2026-10.zim", "b_2026-10.zim", "c_2026-10.zim"):
        (ayarlar.zim / ad).write_bytes(b"var")
    liste = tmp_path / "icerik.conf"
    liste.write_text("other a\nother b\nother c\n")
    sahte = tmp_path / "sahte-kiwix-manage"
    # b_ dosyasında hata verir; diğerlerini kütüphane dosyasına ekler
    sahte.write_text(
        '#!/bin/sh\ncase "$3" in *b_2026-10.zim) echo bozuk >&2; exit 1;; esac\n'
        'echo "$3" >> "$1"\n')
    sahte.chmod(0o755)
    assert calistir(ayarlar, liste, f"{adres}/katalog.xml", str(sahte)) == 1
    kutuphane = (ayarlar.zim / "library.xml").read_text()
    assert "a_2026-10.zim" in kutuphane and "c_2026-10.zim" in kutuphane
    assert "b_2026-10.zim" not in kutuphane
    assert "b_2026-10.zim" in capsys.readouterr().out


def _sha_ile_sunucu(kok, adres, veri, sha_veri):
    (kok / "zim" / "other").mkdir(parents=True)
    (kok / "zim" / "other" / "x_2026-10.zim").write_bytes(veri)
    (kok / "zim" / "other" / "x_2026-10.zim.sha256").write_text(
        hashlib.sha256(sha_veri).hexdigest() + "  x_2026-10.zim\n")
    (kok / "katalog.xml").write_text(_katalog(adres, boyut=len(veri)))


def test_sha_uyusmazsa_part_zim_olmaz(tmp_path, sunucu, ayarlar):
    kok, adres = sunucu
    ayarlar = Ayarlar(kok=ayarlar.kok, calisma=ayarlar.calisma, zim_yedek_gb=0)
    _sha_ile_sunucu(kok, adres, b"bozuk-icerik", b"dogru-icerik")
    liste = tmp_path / "icerik.conf"
    liste.write_text("other x\n")
    komut, _ = _sahte_kiwix(tmp_path)
    assert calistir(ayarlar, liste, f"{adres}/katalog.xml", komut) == 1
    assert not (ayarlar.zim / "x_2026-10.zim").exists()
    assert not (ayarlar.zim / "x_2026-10.zim.part").exists()


def test_dogrulamadan_once_kesilirse_zim_olmaz(tmp_path, sunucu, ayarlar, monkeypatch):
    import kutu.icerik as m

    kok, adres = sunucu
    ayarlar = Ayarlar(kok=ayarlar.kok, calisma=ayarlar.calisma, zim_yedek_gb=0)
    _sha_ile_sunucu(kok, adres, b"icerik", b"icerik")
    liste = tmp_path / "icerik.conf"
    liste.write_text("other x\n")
    komut, _ = _sahte_kiwix(tmp_path)

    def kesinti(*a):
        raise KeyboardInterrupt

    orijinal = m.sha256_dogrula
    monkeypatch.setattr(m, "sha256_dogrula", kesinti)
    with pytest.raises(KeyboardInterrupt):
        calistir(ayarlar, liste, f"{adres}/katalog.xml", komut)
    # doğrulanmamış dosya .zim adını almaz; sonraki çalıştırmada "zaten var" sayılmaz
    assert not (ayarlar.zim / "x_2026-10.zim").exists()
    assert (ayarlar.zim / "x_2026-10.zim.part").read_bytes() == b"icerik"
    monkeypatch.setattr(m, "sha256_dogrula", orijinal)
    assert calistir(ayarlar, liste, f"{adres}/katalog.xml", komut) == 0
    assert (ayarlar.zim / "x_2026-10.zim").read_bytes() == b"icerik"
