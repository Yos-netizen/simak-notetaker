"""Tebakan nama: penyimpanan, antrean, dan jembatan. Nama dan kalimat fiktif."""

from datetime import datetime

import pytest

from notula.jembatan import Jembatan
from notula.penyimpanan import Penyimpanan, Segmen


@pytest.fixture
def lingkungan(tmp_path):
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    rapat = simpan.buat_rapat("Rapat uji", datetime(2026, 12, 5, 9, 0))
    simpan.selesaikan_rekaman(rapat.id, 90.0)
    simpan.simpan_segmen(rapat.id, [
        Segmen(0.0, 4.0, "sistem", "Pembicara 1", "Baik, silakan Pak Rangga."),
        Segmen(5.0, 30.0, "sistem", "Pembicara 2", "Terima kasih. Laporan sudah selesai."),
        Segmen(31.0, 35.0, "sistem", "Pembicara 1", "Bagaimana menurut Bu Dania?"),
        Segmen(36.0, 60.0, "sistem", "Pembicara 3", "Menurut saya cukup."),
    ])
    simpan.tutup()
    return db, folder, rapat.id


def test_migrasi_membuat_tabel_dan_cascade(lingkungan):
    db, folder, rid = lingkungan
    s = Penyimpanan(db, folder)
    assert s.tebak_nama(rid) == 2
    s.db.execute("PRAGMA foreign_keys = ON")
    with s.db:
        s.db.execute("DELETE FROM rapat WHERE id = ?", (rid,))
    assert s.db.execute("SELECT COUNT(*) FROM tebakan_nama").fetchone()[0] == 0
    s.tutup()


def test_tebakan_tersimpan_dengan_bukti(lingkungan):
    db, folder, rid = lingkungan
    s = Penyimpanan(db, folder)
    s.tebak_nama(rid)
    t = s.ambil_tebakan(rid)
    assert t["Pembicara 2"]["nama"] == "Pak Rangga" and "silakan Pak Rangga" in t["Pembicara 2"]["bukti"]
    assert t["Pembicara 3"]["nama"] == "Bu Dania"
    s.tutup()


def test_nama_yang_sudah_dipasang_menyembunyikan_tebakan(lingkungan):
    db, folder, rid = lingkungan
    s = Penyimpanan(db, folder)
    s.tebak_nama(rid)
    s.atur_nama(rid, "Pembicara 2", "Rangga Putra")
    assert "Pembicara 2" not in s.ambil_tebakan(rid)
    s.tebak_nama(rid)  # tebak ulang tidak menimpa nama yang sudah diisi pengguna
    assert s.daftar_nama(rid)["Pembicara 2"] == "Rangga Putra" and "Pembicara 2" not in s.ambil_tebakan(rid)
    s.tutup()


def test_abaikan_bertahan_saat_tebak_ulang_tetapi_tidak_bila_namanya_lain(lingkungan):
    db, folder, rid = lingkungan
    s = Penyimpanan(db, folder)
    s.tebak_nama(rid)
    s.abaikan_tebakan(rid, "Pembicara 2")
    assert "Pembicara 2" not in s.ambil_tebakan(rid)
    s.tebak_nama(rid)
    assert "Pembicara 2" not in s.ambil_tebakan(rid), "yang diabaikan tidak muncul lagi"
    s.simpan_segmen(rid, [Segmen(0.0, 4.0, "sistem", "Pembicara 1", "Baik, silakan Pak Todo."),
                          Segmen(5.0, 30.0, "sistem", "Pembicara 2", "Terima kasih.")])
    s.tebak_nama(rid)
    assert s.ambil_tebakan(rid)["Pembicara 2"]["nama"] == "Pak Todo", "nama lain boleh muncul"
    s.tutup()


def test_nama_dari_rapat_lain_dipakai_sebagai_pengenal(lingkungan):
    db, folder, rid = lingkungan
    s = Penyimpanan(db, folder)
    lain = s.buat_rapat("Rapat lain", datetime(2026, 12, 4, 9, 0))
    s.simpan_segmen(lain.id, [Segmen(0.0, 4.0, "sistem", "Pembicara 1", "Halo.")])
    s.atur_nama(lain.id, "Pembicara 1", "Wulan")
    s.simpan_segmen(rid, [Segmen(0.0, 4.0, "sistem", "Pembicara 1", "Silakan Wulan."),
                          Segmen(5.0, 30.0, "sistem", "Pembicara 2", "Terima kasih.")])
    s.tebak_nama(rid)
    assert s.ambil_tebakan(rid)["Pembicara 2"]["nama"] == "Wulan"
    s.tutup()


def test_jembatan_mengirim_tebakan_dan_bisa_diabaikan_atau_diulang(lingkungan):
    db, folder, rid = lingkungan
    j = Jembatan(db, folder)
    r = j.tebak_nama(rid)
    p = {x["label"]: x for x in r["peserta"]}
    assert p["Pembicara 2"]["tebakan"]["nama"] == "Pak Rangga" and p["Pembicara 2"]["tebakan"]["jam"] == "00:00"
    assert p["Pembicara 1"]["tebakan"] is None
    r = j.abaikan_tebakan(rid, "Pembicara 2")
    assert {x["label"]: x for x in r["peserta"]}["Pembicara 2"]["tebakan"] is None
    r = j.atur_nama(rid, "Pembicara 3", "Dania Putri")
    assert {x["label"]: x for x in r["peserta"]}["Pembicara 3"]["tebakan"] is None


def test_antrean_langkah_pisah_menebak_dan_galatnya_tidak_menggagalkan(lingkungan, monkeypatch):
    from notula.antrean import Antrean

    db, folder, rid = lingkungan

    class Pemisah:
        def pisahkan_rapat(self, *a, **k):
            pass

    antrean = Antrean(db, folder, lambda: None, lambda: Pemisah(), lambda: None)
    antrean.tambah(rid)
    s = Penyimpanan(db, folder)
    antrean._langkah_pisah(s, rid)
    assert len(s.ambil_tebakan(rid)) == 2

    def rusak(self, rapat_id):
        raise RuntimeError("galat tiruan")

    monkeypatch.setattr(Penyimpanan, "tebak_nama", rusak)
    antrean._langkah_pisah(s, rid)  # tidak melempar
    s.tutup()
