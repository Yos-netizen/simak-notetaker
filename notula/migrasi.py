"""Versi susunan database dan langkah memindahkannya ke versi terbaru.

Nomor versi disimpan di dalam file database (PRAGMA user_version). Database lama dari
Tahap 1 sampai 4 belum punya nomor (0). Setiap langkah hanya MENAMBAH tabel atau kolom,
tidak pernah mengubah atau menghapus data, sehingga tampilan lama tetap bisa membacanya.

Sebelum database yang sudah berisi rapat diubah, salinannya disimpan di folder cadangan.
Semua langkah dijalankan dalam satu transaksi: bila satu langkah gagal, database kembali
persis seperti sebelumnya.
"""

import sqlite3
from datetime import datetime
from pathlib import Path

VERSI_TERBARU = 7

# Template lama yang sudah digabung (sama dengan template.ALIAS)
ALIAS_TEMPLATE = {"notulen-lai": "notulen", "notulen-formal": "notulen"}

# Versi 1: susunan sampai Tahap 4 (termasuk kolom peserta di ringkasan)
SKEMA_V1 = [
    """CREATE TABLE IF NOT EXISTS rapat (
        id INTEGER PRIMARY KEY,
        judul TEXT NOT NULL,
        mulai TEXT NOT NULL,
        durasi_detik REAL,
        folder TEXT NOT NULL,
        status TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS segmen (
        id INTEGER PRIMARY KEY,
        rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
        mulai REAL NOT NULL,
        selesai REAL NOT NULL,
        sumber TEXT NOT NULL,
        pembicara TEXT NOT NULL,
        teks TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS segmen_per_rapat ON segmen(rapat_id, mulai)",
    """CREATE TABLE IF NOT EXISTS notulen (
        rapat_id INTEGER PRIMARY KEY REFERENCES rapat(id) ON DELETE CASCADE,
        isi TEXT NOT NULL,
        disimpan TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS ringkasan (
        rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
        template TEXT NOT NULL,
        isi TEXT NOT NULL,
        model TEXT NOT NULL,
        masalah TEXT NOT NULL,
        dibuat TEXT NOT NULL,
        peserta TEXT NOT NULL DEFAULT '[]',
        PRIMARY KEY (rapat_id, template)
    )""",
    """CREATE TABLE IF NOT EXISTS nama_pembicara (
        rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
        label TEXT NOT NULL,
        nama TEXT NOT NULL,
        PRIMARY KEY (rapat_id, label)
    )""",
]

# Versi 2 (Tahap 5b): momen saat merekam, bab rapat, centang tindak lanjut, dan tiga kolom rapat
SKEMA_V2 = [
    "ALTER TABLE rapat ADD COLUMN rahasia INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE rapat ADD COLUMN jenis TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE rapat ADD COLUMN asal TEXT NOT NULL DEFAULT 'rekam'",
    """CREATE TABLE momen (
        id INTEGER PRIMARY KEY,
        rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
        detik REAL NOT NULL,
        jenis TEXT NOT NULL CHECK (jenis IN ('tanda', 'catatan')),
        teks TEXT NOT NULL DEFAULT '',
        dibuat TEXT NOT NULL
    )""",
    "CREATE INDEX momen_per_rapat ON momen(rapat_id, detik)",
    """CREATE TABLE bab (
        id INTEGER PRIMARY KEY,
        rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
        mulai REAL NOT NULL,
        judul TEXT NOT NULL,
        ringkas TEXT NOT NULL DEFAULT ''
    )""",
    "CREATE INDEX bab_per_rapat ON bab(rapat_id, mulai)",
    """CREATE TABLE tugas_selesai (
        rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
        kunci TEXT NOT NULL,
        selesai TEXT NOT NULL,
        PRIMARY KEY (rapat_id, kunci)
    )""",
]


# Versi 3 (Tahap 5c): antrean kerja, satu baris per rapat berisi langkah yang sedang atau akan dikerjakan
SKEMA_V3 = [
    """CREATE TABLE antrean (
        rapat_id INTEGER PRIMARY KEY REFERENCES rapat(id) ON DELETE CASCADE,
        langkah TEXT NOT NULL,
        status TEXT NOT NULL,
        kemajuan REAL NOT NULL DEFAULT 0,
        pesan TEXT NOT NULL DEFAULT '',
        hasil TEXT NOT NULL DEFAULT '{}',
        antre_pada TEXT NOT NULL,
        diperbarui TEXT NOT NULL
    )""",
]


# Versi 4: sidik suara rata-rata tiap pembicara hasil pemisahan, untuk menyarankan nama di rapat berikutnya
SKEMA_V4 = [
    """CREATE TABLE sidik_pembicara (
        rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
        label TEXT NOT NULL,
        sidik BLOB NOT NULL,
        PRIMARY KEY (rapat_id, label)
    )""",
]


# Versi 5: catatan pemakaian AI per panggilan (hanya angka: tidak ada teks rapat). Rapat dihapus tidak menghapus
# catatannya, supaya total pemakaian dan biaya bulanan tetap benar.
SKEMA_V5 = [
    """CREATE TABLE pemakaian (
        id INTEGER PRIMARY KEY,
        rapat_id INTEGER REFERENCES rapat(id) ON DELETE SET NULL,
        dibuat TEXT NOT NULL,
        sumber TEXT NOT NULL CHECK (sumber IN ('lokal', 'awan')),
        layanan TEXT NOT NULL,
        model TEXT NOT NULL,
        token_masuk INTEGER NOT NULL DEFAULT 0,
        token_keluar INTEGER NOT NULL DEFAULT 0,
        detik REAL NOT NULL DEFAULT 0
    )""",
    "CREATE INDEX pemakaian_per_waktu ON pemakaian(dibuat)",
]


class DatabaseTerlaluBaru(Exception):
    """Database dibuat oleh versi Simak yang lebih baru; dibuka di sini bisa merusaknya."""


def versi(db):
    return db.execute("PRAGMA user_version").fetchone()[0]


SKEMA_V6 = [
    # Versi lama ringkasan yang tersimpan sebelum disunting, dikoreksi, atau dibuat ulang, supaya bisa dikembalikan
    """CREATE TABLE ringkasan_riwayat (
        id INTEGER PRIMARY KEY,
        rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
        template TEXT NOT NULL,
        isi TEXT NOT NULL,
        model TEXT NOT NULL,
        dibuat TEXT NOT NULL,
        diganti TEXT NOT NULL,
        alasan TEXT NOT NULL
    )""",
    "CREATE INDEX ringkasan_riwayat_per_rapat ON ringkasan_riwayat(rapat_id, template)",
    # Kapan terakhir disunting atau dikoreksi pemakai; kosong bila ringkasan masih asli buatan AI
    "ALTER TABLE ringkasan ADD COLUMN diubah TEXT NOT NULL DEFAULT ''",
]

SKEMA_V7 = [
    # Tebakan nama pembicara dari isi transkrip (disebut, dipersilakan bicara, memperkenalkan diri). Hanya tebakan:
    # nama baru dipasang bila pemakai menyetujuinya. status: baru, diabaikan
    """CREATE TABLE tebakan_nama (
        rapat_id INTEGER NOT NULL REFERENCES rapat(id) ON DELETE CASCADE,
        label TEXT NOT NULL,
        nama TEXT NOT NULL,
        sumber TEXT NOT NULL,
        bukti TEXT NOT NULL,
        waktu REAL NOT NULL,
        yakin REAL NOT NULL,
        status TEXT NOT NULL DEFAULT 'baru',
        PRIMARY KEY (rapat_id, label)
    )""",
]


def _ke_versi_1(db):
    for perintah in SKEMA_V1:
        db.execute(perintah)
    # Tabel ringkasan dari langkah 4d belum punya kolom peserta
    kolom = {b[1] for b in db.execute("PRAGMA table_info(ringkasan)")}
    if "peserta" not in kolom:
        db.execute("ALTER TABLE ringkasan ADD COLUMN peserta TEXT NOT NULL DEFAULT '[]'")
    alihkan_template_lama(db)


def alihkan_template_lama(db):
    """Ringkasan bertemplate lama dialihkan ke kode baru. Aman dijalankan berulang.

    OR IGNORE: bila rapat sudah punya ringkasan dengan kode baru, baris lama dibiarkan (tidak dihapus).
    """
    for lama, baru in ALIAS_TEMPLATE.items():
        db.execute("UPDATE OR IGNORE ringkasan SET template = ? WHERE template = ?", (baru, lama))


def _ke_versi_2(db):
    for perintah in SKEMA_V2:
        db.execute(perintah)


def _ke_versi_3(db):
    for perintah in SKEMA_V3:
        db.execute(perintah)


def _ke_versi_4(db):
    for perintah in SKEMA_V4:
        db.execute(perintah)


def _ke_versi_5(db):
    for perintah in SKEMA_V5:
        db.execute(perintah)


def _ke_versi_6(db):
    for perintah in SKEMA_V6:
        db.execute(perintah)


def _ke_versi_7(db):
    for perintah in SKEMA_V7:
        db.execute(perintah)


# LANGKAH[n] memindahkan database dari versi n-1 ke versi n
LANGKAH = {1: _ke_versi_1, 2: _ke_versi_2, 3: _ke_versi_3, 4: _ke_versi_4, 5: _ke_versi_5, 6: _ke_versi_6, 7: _ke_versi_7}


def ada_rapat(db):
    tabel = db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'rapat'").fetchone()
    return bool(tabel) and db.execute("SELECT COUNT(*) FROM rapat").fetchone()[0] > 0


def buat_cadangan(db, folder_cadangan, versi_lama, sekarang=None):
    """Salin seluruh database ke file baru memakai fasilitas cadangan SQLite (aman walau sedang terbuka)."""
    sekarang = sekarang or datetime.now()
    folder_cadangan = Path(folder_cadangan)
    folder_cadangan.mkdir(parents=True, exist_ok=True)
    path = folder_cadangan / f"notula-v{versi_lama}-{sekarang:%d-%m-%Y-%H%M}.db"
    if path.exists():
        path = folder_cadangan / f"notula-v{versi_lama}-{sekarang:%d-%m-%Y-%H%M%S}.db"
    tujuan = sqlite3.connect(path)
    try:
        db.backup(tujuan)
    finally:
        tujuan.close()
    return path


def jalankan(db, folder_cadangan=None, langkah=None, versi_tujuan=VERSI_TERBARU):
    """Pindahkan database ke `versi_tujuan`. Mengembalikan path cadangan, atau None bila tidak perlu.

    `langkah` bisa diganti dalam tes untuk mensimulasikan langkah yang gagal.
    """
    langkah = langkah or LANGKAH
    awal = versi(db)
    if awal > versi_tujuan:
        raise DatabaseTerlaluBaru(
            f"Database ini versi {awal}, sedangkan Simak ini hanya mengenal sampai versi {versi_tujuan}. "
            "Perbarui Simak sebelum membukanya.")
    if awal == versi_tujuan:
        return None

    cadangan = None
    if folder_cadangan is not None and ada_rapat(db):
        cadangan = buat_cadangan(db, folder_cadangan, awal)

    # Transaksi diatur sendiri: sqlite3 bawaan Python tidak membungkus perintah ALTER/CREATE
    semula = db.isolation_level
    db.isolation_level = None
    try:
        db.execute("BEGIN IMMEDIATE")
        try:
            for nomor in range(awal + 1, versi_tujuan + 1):
                langkah[nomor](db)
            db.execute(f"PRAGMA user_version = {int(versi_tujuan)}")
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
    finally:
        db.isolation_level = semula
    return cadangan
