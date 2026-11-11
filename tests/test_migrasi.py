"""Tes perpindahan versi database (Tahap 5b): data lama utuh, cadangan dibuat, gagal berarti tidak berubah."""

import sqlite3
from datetime import datetime

import pytest

from notula import migrasi
from notula.migrasi import VERSI_TERBARU, DatabaseTerlaluBaru
from notula.penyimpanan import Bab, Penyimpanan

# Susunan database seperti dibuat Tahap 1 sampai 4c (belum ada nomor versi dan kolom peserta)
SKEMA_LAMA = """
CREATE TABLE rapat (id INTEGER PRIMARY KEY, judul TEXT NOT NULL, mulai TEXT NOT NULL,
    durasi_detik REAL, folder TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE segmen (id INTEGER PRIMARY KEY, rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
    mulai REAL NOT NULL, selesai REAL NOT NULL, sumber TEXT NOT NULL, pembicara TEXT NOT NULL, teks TEXT NOT NULL);
CREATE TABLE notulen (rapat_id INTEGER PRIMARY KEY REFERENCES rapat(id) ON DELETE CASCADE,
    isi TEXT NOT NULL, disimpan TEXT NOT NULL);
CREATE TABLE ringkasan (rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE, template TEXT NOT NULL,
    isi TEXT NOT NULL, model TEXT NOT NULL, masalah TEXT NOT NULL, dibuat TEXT NOT NULL, PRIMARY KEY (rapat_id, template));
CREATE TABLE nama_pembicara (rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
    label TEXT NOT NULL, nama TEXT NOT NULL, PRIMARY KEY (rapat_id, label));
INSERT INTO rapat VALUES (1, 'Persiapan PRK', '2026-10-23T09:30:00', 90.0, '2026-10-23_093000_Persiapan-PRK', 'ditranskrip');
INSERT INTO segmen (rapat_id, mulai, selesai, sumber, pembicara, teks) VALUES
    (1, 1.0, 5.0, 'mikrofon', 'Pengguna 1', 'Selamat siang.'),
    (1, 11.0, 15.0, 'sistem', 'Peserta online', 'Undangan sudah dikirim.');
INSERT INTO ringkasan VALUES (1, 'notulen-lai', '## Keputusan\n1. Konsumsi ditunda [00:11]', 'qwen3.5:4b', '[]', '2026-10-24');
INSERT INTO nama_pembicara VALUES (1, 'Peserta online', 'Hendro');
"""


@pytest.fixture
def db_lama(tmp_path):
    path = tmp_path / "data" / "notula.db"
    path.parent.mkdir()
    db = sqlite3.connect(path)
    db.executescript(SKEMA_LAMA)
    db.close()
    return path


def hitung(path, tabel):
    db = sqlite3.connect(path)
    try:
        return db.execute(f"SELECT COUNT(*) FROM {tabel}").fetchone()[0]
    finally:
        db.close()


def versi_file(path):
    db = sqlite3.connect(path)
    try:
        return migrasi.versi(db)
    finally:
        db.close()


def kolom(path, tabel):
    db = sqlite3.connect(path)
    try:
        return [b[1] for b in db.execute(f"PRAGMA table_info({tabel})")]
    finally:
        db.close()


def test_database_lama_pindah_ke_versi_terbaru_dengan_data_utuh(db_lama, tmp_path):
    p = Penyimpanan(db_lama, tmp_path / "rekaman")
    assert migrasi.versi(p.db) == VERSI_TERBARU == 5
    r = p.ambil_rapat(1)
    assert (r.judul, r.durasi_detik, r.status) == ("Persiapan PRK", 90.0, "ditranskrip")
    assert (r.rahasia, r.jenis, r.asal) == (False, "", "rekam")
    assert [s.teks for s in p.segmen_bernama(1)] == ["Selamat siang.", "Undangan sudah dikirim."]
    assert p.segmen_bernama(1)[1].pembicara == "Hendro"
    # Template lama dialihkan, kolom peserta ditambahkan
    assert p.ambil_ringkasan(1, "notulen")["isi"].startswith("## Keputusan")
    assert p.ambil_ringkasan(1, "notulen")["peserta"] == []
    assert p.ambil_momen(1) == [] and p.ambil_bab(1) == [] and p.tugas_selesai(1) == set()
    p.tutup()


def test_cadangan_dibuat_sebelum_diubah_dan_berisi_versi_lama(db_lama, tmp_path):
    p = Penyimpanan(db_lama, tmp_path / "rekaman")
    cadangan = p.cadangan
    p.tutup()
    assert cadangan is not None and cadangan.parent == db_lama.parent / "cadangan"
    assert cadangan.name.startswith("notula-v0-") and cadangan.suffix == ".db"
    # Cadangan adalah salinan persis sebelum diubah: versi 0, tanpa kolom baru, data sama
    assert versi_file(cadangan) == 0
    assert "rahasia" not in kolom(cadangan, "rapat")
    assert (hitung(cadangan, "rapat"), hitung(cadangan, "segmen"), hitung(cadangan, "ringkasan")) == (1, 2, 1)


def test_dibuka_dua_kali_tidak_membuat_cadangan_kedua(db_lama, tmp_path):
    Penyimpanan(db_lama, tmp_path / "rekaman").tutup()
    p = Penyimpanan(db_lama, tmp_path / "rekaman")
    assert p.cadangan is None
    p.tutup()
    assert len(list((db_lama.parent / "cadangan").iterdir())) == 1
    assert hitung(db_lama, "segmen") == 2


def test_database_baru_kosong_tanpa_cadangan(tmp_path):
    p = Penyimpanan(tmp_path / "baru" / "notula.db", tmp_path / "rekaman")
    assert migrasi.versi(p.db) == VERSI_TERBARU and p.cadangan is None
    p.tutup()
    assert not (tmp_path / "baru" / "cadangan").exists()


def test_langkah_gagal_di_tengah_jalan_database_tetap_seperti_semula(db_lama, tmp_path):
    def langkah_rusak(db):
        db.execute("ALTER TABLE rapat ADD COLUMN rahasia INTEGER NOT NULL DEFAULT 0")
        raise RuntimeError("listrik padam (simulasi)")

    db = sqlite3.connect(db_lama)
    langkah = {1: migrasi.LANGKAH[1], 2: langkah_rusak}
    with pytest.raises(RuntimeError, match="simulasi"):
        migrasi.jalankan(db, folder_cadangan=tmp_path / "cadangan", langkah=langkah)
    db.close()
    # Tidak ada yang berubah: versi masih 0, kolom dan kolom peserta belum ditambah, data utuh
    assert versi_file(db_lama) == 0
    assert "rahasia" not in kolom(db_lama, "rapat")
    assert "peserta" not in kolom(db_lama, "ringkasan")
    assert (hitung(db_lama, "rapat"), hitung(db_lama, "segmen")) == (1, 2)
    # Cadangan tetap ada untuk berjaga-jaga
    assert len(list((tmp_path / "cadangan").iterdir())) == 1
    # Setelah gagal, membuka biasa tetap berhasil memindahkan versi
    p = Penyimpanan(db_lama, tmp_path / "rekaman")
    assert migrasi.versi(p.db) == VERSI_TERBARU
    p.tutup()


def test_database_dari_versi_masa_depan_ditolak_tanpa_diubah(db_lama, tmp_path):
    db = sqlite3.connect(db_lama)
    db.execute(f"PRAGMA user_version = {VERSI_TERBARU + 1}")
    db.close()
    with pytest.raises(DatabaseTerlaluBaru, match="Perbarui Simak"):
        Penyimpanan(db_lama, tmp_path / "rekaman")
    assert versi_file(db_lama) == VERSI_TERBARU + 1
    assert "rahasia" not in kolom(db_lama, "rapat")
    assert not (db_lama.parent / "cadangan").exists()


def test_cara_tampilan_lama_membaca_dan_menulis_tetap_jalan(db_lama, tmp_path):
    Penyimpanan(db_lama, tmp_path / "rekaman").tutup()
    db = sqlite3.connect(db_lama)
    # Tampilan lama memakai daftar kolom tetap dan INSERT tanpa kolom baru
    assert db.execute("SELECT id, judul, mulai, durasi_detik, folder, status FROM rapat").fetchall()[0][1] == "Persiapan PRK"
    db.execute("INSERT INTO rapat (judul, mulai, folder, status) VALUES ('Lama', '2026-10-25T10:00:00', 'x', 'merekam')")
    db.commit()
    db.close()
    p = Penyimpanan(db_lama, tmp_path / "rekaman")
    baru = [r for r in p.daftar_rapat() if r.judul == "Lama"][0]
    assert (baru.rahasia, baru.jenis, baru.asal) == (False, "", "rekam")
    p.tutup()


def test_menghapus_rapat_ikut_menghapus_momen_bab_dan_centang(db_lama, tmp_path):
    p = Penyimpanan(db_lama, tmp_path / "rekaman")
    p.tambah_momen(1, 12.0, "tanda")
    p.simpan_bab(1, [Bab(1.0, "Undangan")])
    p.tandai_tugas(1, "Kirim data keuangan")
    with p.db:
        p.db.execute("DELETE FROM rapat WHERE id = 1")
    for tabel in ("momen", "bab", "tugas_selesai", "segmen", "ringkasan"):
        assert p.db.execute(f"SELECT COUNT(*) FROM {tabel}").fetchone()[0] == 0, tabel
    p.tutup()


def test_nama_cadangan_kembar_tidak_menimpa(db_lama, tmp_path):
    db = sqlite3.connect(db_lama)
    jam = datetime(2026, 10, 24, 12, 15)
    a = migrasi.buat_cadangan(db, tmp_path / "c", 0, jam)
    b = migrasi.buat_cadangan(db, tmp_path / "c", 0, jam)
    db.close()
    assert a != b and a.exists() and b.exists()
    assert a.name == "notula-v0-24-10-2026-1215.db"
