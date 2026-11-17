"""Tes catatan pemakaian AI (B5): migrasi v5, pembungkus, simpan lewat antrean, ringkasan bulanan, kecepatan nyata."""

import sqlite3
from datetime import datetime

from notula import migrasi
from notula.pemakaian import PencatatPemakaian, bungkus
from notula.penyimpanan import Penyimpanan
from tests.test_antrean import AIPalsu, lingkungan  # noqa: F401  (fixture dipakai ulang)


class AILokalPalsu:
    model = "model-uji:4b"

    def __init__(self, stat):
        self.statistik, self._stat = {}, stat

    def tanya(self, sistem, isi, **kw):
        self.statistik = dict(self._stat)
        return "jawaban"


class GabunganPalsu:
    """Mirip AIGabungan: punya memakai_awan; _awan None berarti sudah jatuh ke laptop."""

    def __init__(self, awan, lokal, gagal=False):
        self._awan, self._lokal, self._gagal = awan, lokal, gagal
        self.statistik = {}

    @property
    def memakai_awan(self):
        return self._awan is not None

    def tanya(self, *a, **k):
        if self._awan is not None and self._gagal:
            self._awan = None
        sumber = self._awan or self._lokal
        self.statistik = dict(sumber._stat)
        return "x"


class AwanPalsu:
    kode, model_nama = "deepseek", "nama-model-uji"

    def __init__(self, stat):
        self._stat = stat


def test_migrasi_v5_menambah_tabel_tanpa_menyentuh_data(tmp_path):
    db = tmp_path / "a.db"
    p = Penyimpanan(db, tmp_path / "r")
    assert migrasi.versi(p.db) == migrasi.VERSI_TERBARU
    kolom = [b[1] for b in p.db.execute("PRAGMA table_info(pemakaian)")]
    assert kolom == ["id", "rapat_id", "dibuat", "sumber", "layanan", "model", "token_masuk", "token_keluar", "detik"]
    p.tutup()


def test_pembungkus_mencatat_lokal_dan_meneruskan_atribut():
    ai = bungkus(AILokalPalsu({"token_masuk": 900, "token_keluar": 300, "detik": 30.0}))
    assert bungkus(ai) is ai and ai.model == "model-uji:4b"
    assert ai.tanya("s", "i") == "jawaban"
    assert ai.kosongkan() == [{"sumber": "lokal", "layanan": "lokal", "model": "model-uji:4b",
                               "token_masuk": 900, "token_keluar": 300, "detik": 30.0}]
    assert ai.kosongkan() == [], "setelah diambil, catatan mulai dari nol"


def test_pembungkus_membedakan_awan_dan_jatuh_ke_laptop():
    awan, lokal = AwanPalsu({"token_masuk": 10, "token_keluar": 5, "detik": 1.0}), AILokalPalsu({"token_masuk": 7, "token_keluar": 3, "detik": 2.0})
    ok = PencatatPemakaian(GabunganPalsu(awan, lokal))
    ok.tanya()
    assert (ok.kosongkan()[0]["sumber"], ok._ai._awan.kode) == ("awan", "deepseek")
    jatuh = PencatatPemakaian(GabunganPalsu(awan, lokal, gagal=True))
    jatuh.tanya()
    c = jatuh.kosongkan()[0]
    assert (c["sumber"], c["layanan"], c["token_masuk"]) == ("lokal", "lokal", 7), "yang dicatat yang benar-benar menjawab"
    assert "model_nama" not in c and c["model"] == "model-uji:4b"


def test_catatan_awan_memakai_nama_model_bukan_label_internal():
    awan = AwanPalsu({"token_masuk": 1, "token_keluar": 1, "detik": 1.0})
    c = PencatatPemakaian(GabunganPalsu(awan, AILokalPalsu({})))
    c.tanya()
    assert c.kosongkan()[0]["model"] == "nama-model-uji"


def test_pembungkus_tahan_ai_tanpa_statistik():
    class Polos:
        model = "m"

        def tanya(self, *a, **k):
            return "ok"

    p = PencatatPemakaian(Polos())
    p.tanya()
    assert p.kosongkan()[0]["token_masuk"] == 0


def test_antrean_mencatat_pemakaian_ringkasan(lingkungan):  # noqa: F811
    antrean = lingkungan.buat()
    antrean.tambah(lingkungan.rapat)
    antrean.kerjakan_satu()
    s = lingkungan.buka()
    try:
        baris = s.db.execute("SELECT rapat_id, sumber, layanan, model, detik FROM pemakaian").fetchall()
    finally:
        s.tutup()
    assert len(baris) >= 3, "saran template, ringkasan, bab, istilah masing-masing satu panggilan"
    assert all(b[0] == lingkungan.rapat and b[1] == "lokal" and b[3] == "palsu" and b[4] == 2.0 for b in baris)


def test_ringkasan_bulanan_dan_kecepatan_nyata(tmp_path):
    p = Penyimpanan(tmp_path / "a.db", tmp_path / "r")
    lokal = {"sumber": "lokal", "layanan": "lokal", "model": "m:4b", "token_masuk": 1000, "token_keluar": 200, "detik": 20.0}
    p.catat_pemakaian(None, [lokal, lokal])
    assert p.kecepatan_lokal() is None, "kurang dari tiga panggilan: belum cukup data"
    p.catat_pemakaian(None, [dict(lokal, token_keluar=400, detik=20.0), {"sumber": "awan", "layanan": "gemini", "model": "g", "token_masuk": 5000}])
    r = p.ringkas_pemakaian()
    lok = next(x for x in r if x["sumber"] == "lokal")
    assert lok["panggilan"] == 3 and lok["token_masuk"] == 3000 and lok["token_keluar"] == 800
    assert lok["token_per_detik"] == round(800 / 60, 1)
    assert p.kecepatan_lokal() == 10.0, "median dari 10, 10, 20 token per detik"
    assert p.ringkas_pemakaian("2000-01") == []
    p.tutup()


def test_hapus_rapat_tidak_menghapus_catatan_pemakaian(tmp_path):
    p = Penyimpanan(tmp_path / "a.db", tmp_path / "r")
    rapat = p.buat_rapat("Rapat Uji", datetime(2026, 11, 1, 9, 0))
    p.catat_pemakaian(rapat.id, [{"sumber": "awan", "layanan": "gemini", "model": "g", "token_masuk": 10, "token_keluar": 5, "detik": 1}])
    p.db.execute("PRAGMA foreign_keys = ON")
    with p.db:
        p.db.execute("DELETE FROM rapat WHERE id = ?", (rapat.id,))
    assert p.db.execute("SELECT rapat_id, token_masuk FROM pemakaian").fetchall() == [(None, 10)]
    p.tutup()
