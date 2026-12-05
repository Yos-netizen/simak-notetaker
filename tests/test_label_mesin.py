"""Keterangan mesin dan lama transkrip: dicatat antrean, dibaca jembatan."""

from datetime import datetime

import pytest

from notula.antrean import Antrean
from notula.jembatan import format_lama, keterangan_proses, nama_mesin_transkrip
from notula.penyimpanan import Penyimpanan, Segmen


class TranskriptorAwanPalsu:
    def __init__(self, awan=True, kerja=None, catatan="", rahasia_lokal=False):
        self.memakai_awan, self.nama_layanan = awan, "Deepgram"
        self.ringkasan_kerja, self.catatan_awan = kerja or {}, catatan
        self.dipanggil_lokal = False

    def hanya_lokal(self):
        self.memakai_awan = False
        self.dipanggil_lokal = True

    def transkrip_rapat(self, simpan, rapat_id, kemajuan=None, batal=None):
        simpan.simpan_segmen(rapat_id, [Segmen(1.0, 5.0, "mikrofon", "Pengguna 1", "Halo.")])
        kemajuan(1.0)


class TranskriptorLokalPalsu(TranskriptorAwanPalsu):
    """Mirip Transkriptor biasa: tidak punya memakai_awan atau nama_layanan."""

    def __init__(self):
        self.ringkasan_kerja, self.catatan_awan = {}, ""

    memakai_awan = property(lambda self: (_ for _ in ()).throw(AttributeError()))
    nama_layanan = property(lambda self: (_ for _ in ()).throw(AttributeError()))


def _jalankan(tmp_path, transkriptor, rahasia=False):
    db, folder = tmp_path / "u.db", tmp_path / "r"
    simpan = Penyimpanan(db, folder)
    rapat = simpan.buat_rapat("Rapat uji", datetime(2026, 12, 5, 9, 0))
    simpan.selesaikan_rekaman(rapat.id, 30.0)
    if rahasia:
        simpan.atur_rahasia(rapat.id, True)
    simpan.tutup()
    antrean = Antrean(db, folder, lambda: transkriptor, lambda: None, lambda: None)
    antrean.tambah(rapat.id)
    simpan = Penyimpanan(db, folder)
    antrean._langkah_transkrip(simpan, rapat.id)
    baris = simpan.ambil_antrean(rapat.id)
    simpan.tutup()
    return baris["hasil"]


def test_awan_berhasil_dicatat_sebagai_awan(tmp_path):
    t = TranskriptorAwanPalsu(kerja={"mikrofon": {"potongan_awan": 3, "potongan_lokal": 0, "potongan_titik": 0}})
    h = _jalankan(tmp_path, t)
    assert h["mesin_transkrip"] == {"mesin": "awan", "nama": "Deepgram"}
    assert isinstance(h["detik_transkrip"], int)
    assert nama_mesin_transkrip(h["mesin_transkrip"]) == "Deepgram (awan)"


def test_awan_gagal_semua_potongan_jadi_cadangan(tmp_path):
    t = TranskriptorAwanPalsu(kerja={"mikrofon": {"potongan_awan": 0, "potongan_lokal": 0, "potongan_titik": 0}},
                              catatan="Deepgram gagal (kunci salah). Transkrip dibuat di laptop.")
    h = _jalankan(tmp_path, t)
    assert h["mesin_transkrip"]["mesin"] == "cadangan"
    assert "cadangan" in nama_mesin_transkrip(h["mesin_transkrip"])


def test_awan_pindah_di_tengah_jalan_jadi_sebagian(tmp_path):
    t = TranskriptorAwanPalsu(kerja={"mikrofon": {"potongan_awan": 2, "potongan_lokal": 1, "potongan_titik": 0}},
                              catatan="Deepgram gagal. 2 potongan awal sudah selesai.")
    assert _jalankan(tmp_path, t)["mesin_transkrip"]["mesin"] == "sebagian"


def test_whisper_laptop_dicatat_lokal(tmp_path):
    h = _jalankan(tmp_path, TranskriptorLokalPalsu())
    assert h["mesin_transkrip"] == {"mesin": "lokal", "nama": ""}
    assert nama_mesin_transkrip(h["mesin_transkrip"]) == "Whisper (laptop)"


def test_rapat_rahasia_tidak_pernah_tercatat_awan(tmp_path):
    t = TranskriptorAwanPalsu()
    h = _jalankan(tmp_path, t, rahasia=True)
    assert t.dipanggil_lokal and h["mesin_transkrip"]["mesin"] == "lokal"
    assert "Deepgram" not in nama_mesin_transkrip(h["mesin_transkrip"])


def test_rapat_lama_tanpa_catatan_tidak_ditebak():
    assert nama_mesin_transkrip(None) is None
    assert nama_mesin_transkrip({}) is None
    assert keterangan_proses({"status": "selesai", "langkah": "selesai", "pesan": "", "hasil": {}, "kemajuan": 1.0})["mesin_transkrip"] is None


@pytest.mark.parametrize("detik,teks", [(0, "0 detik"), (59, "59 detik"), (60, "1 menit"), (130, "2 menit 10 detik"), (3725, "62 menit 5 detik")])
def test_format_lama(detik, teks):
    assert format_lama(detik) == teks
