import pytest

from kutu.ayarlar import Ayarlar


@pytest.fixture
def ayarlar(tmp_path, monkeypatch) -> Ayarlar:
    monkeypatch.setenv("KUTU_DISK_KONTROL", "0")
    kok = tmp_path / "kutu"
    calisma = tmp_path / "calisma"
    kok.mkdir()
    calisma.mkdir()
    return Ayarlar(kok=kok, calisma=calisma)
