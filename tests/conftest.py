"""Pengaturan bersama untuk semua tes."""

import pytest

from notula import pengaturan


def pytest_configure(config):
    config.addinivalue_line("markers", "panaskan_asli: pakai AILokal.panaskan yang asli (dengan Ollama tiruan)")


@pytest.fixture(autouse=True)
def pengaturan_uji(tmp_path, monkeypatch):
    """Tes tidak boleh membaca atau mengubah data/pengaturan.json milik pengguna.

    Tes memakai pengaturan bawaan (nama pemilik 'Pengguna 1').
    """
    path = tmp_path / "pengaturan.json"
    monkeypatch.setattr(pengaturan, "FILE_PENGATURAN", path)
    return path


@pytest.fixture(autouse=True)
def awan_tidak_istirahat(monkeypatch):
    """Status 'kuota harian habis' disimpan di memori modul: setiap tes mulai dari keadaan bersih."""
    from notula import penyedia

    monkeypatch.setattr(penyedia, "_istirahat", {"sampai": 0.0, "pesan": ""})


@pytest.fixture(autouse=True)
def kunci_di_memori(monkeypatch):
    """Tes tidak boleh menyentuh Windows Credential Manager milik pengguna; kunci hanya di memori."""
    from notula import kunci

    monkeypatch.setattr(kunci, "gudang", kunci.GudangMemori())


@pytest.fixture(autouse=True)
def tanpa_memanaskan_ollama_asli(request, monkeypatch):
    """Tes tidak boleh memuat model di Ollama sungguhan (misalnya setelah berhenti_rekam).

    Tes bertanda `panaskan_asli` memakai versi asli dengan Ollama tiruan.
    """
    from notula import ai_lokal

    if request.node.get_closest_marker("panaskan_asli"):
        return
    monkeypatch.setattr(ai_lokal.AILokal, "panaskan", lambda self, keep_alive="30m": False)


@pytest.fixture(autouse=True)
def glosarium_uji(tmp_path, monkeypatch):
    """Tes memakai kamus fiktif sendiri, bukan konfigurasi/glosarium.txt milik pengguna (yang tidak ikut repo)."""
    from notula import glosarium, transkripsi

    path = tmp_path / "glosarium-uji.txt"
    path.write_text(
        "# kamus uji (fiktif)\nYKN | Yayasan Karya Nusantara |\nGolf YKN | | GOV-YK, gov yk\n"
        "Marlina (Lina) | | Linna, Lini, Marlini, Marlinia\nPRK | Pekan Raya Komunitas | pe er ka\nDana Sentosa | |\n",
        encoding="utf-8")
    monkeypatch.setattr(glosarium, "FILE_GLOSARIUM", path)
    monkeypatch.setattr(transkripsi, "FILE_GLOSARIUM", path)
    return path
