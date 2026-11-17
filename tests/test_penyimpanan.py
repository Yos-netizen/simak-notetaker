from datetime import datetime

import pytest

from notula.penyimpanan import (
    STATUS_DIREKAM,
    STATUS_DITRANSKRIP,
    STATUS_MEREKAM,
    Bab,
    Penyimpanan,
    Segmen,
    kunci_tugas,
    nama_folder,
)


@pytest.fixture
def simpan(tmp_path):
    p = Penyimpanan(tmp_path / "notula.db", tmp_path / "rekaman")
    yield p
    p.tutup()


def test_buat_rapat_membuat_baris_dan_folder(simpan):
    rapat = simpan.buat_rapat("Rapat DPK", datetime(2026, 10, 23, 9, 30, 0))
    assert rapat.judul == "Rapat DPK"
    assert rapat.status == STATUS_MEREKAM
    assert rapat.folder.is_dir()
    assert rapat.folder.name == "2026-10-23_093000_Rapat-DPK"


def test_selesaikan_rekaman_mengisi_durasi(simpan):
    rapat = simpan.buat_rapat("Rapat DPK")
    simpan.selesaikan_rekaman(rapat.id, 125.5)
    hasil = simpan.ambil_rapat(rapat.id)
    assert hasil.durasi_detik == 125.5
    assert hasil.status == STATUS_DIREKAM


def test_daftar_rapat_terbaru_di_atas(simpan):
    simpan.buat_rapat("Lama", datetime(2026, 10, 1, 9, 0))
    simpan.buat_rapat("Baru", datetime(2026, 10, 23, 9, 0))
    simpan.buat_rapat("Tengah", datetime(2026, 10, 10, 9, 0))
    assert [r.judul for r in simpan.daftar_rapat()] == ["Baru", "Tengah", "Lama"]


def test_data_tetap_ada_setelah_dibuka_ulang(tmp_path):
    p = Penyimpanan(tmp_path / "notula.db", tmp_path / "rekaman")
    rapat = p.buat_rapat("Persiapan PRK")
    p.simpan_segmen(rapat.id, [Segmen(1.4, 6.4, "mikrofon", "Rangga", "Selamat siang.")])
    p.tutup()

    p2 = Penyimpanan(tmp_path / "notula.db", tmp_path / "rekaman")
    assert [r.judul for r in p2.daftar_rapat()] == ["Persiapan PRK"]
    assert p2.ambil_segmen(rapat.id)[0].teks == "Selamat siang."
    p2.tutup()


def test_segmen_urut_waktu_dan_status_ditranskrip(simpan):
    rapat = simpan.buat_rapat("Rapat")
    simpan.simpan_segmen(rapat.id, [
        Segmen(11.3, 15.3, "sistem", "Peserta online", "Undangan sudah dikirim."),
        Segmen(1.4, 6.4, "mikrofon", "Rangga", "Selamat siang."),
    ])
    assert [s.mulai for s in simpan.ambil_segmen(rapat.id)] == [1.4, 11.3]
    assert simpan.ambil_rapat(rapat.id).status == STATUS_DITRANSKRIP


def test_transkrip_ulang_mengganti_segmen_lama(simpan):
    rapat = simpan.buat_rapat("Rapat")
    simpan.simpan_segmen(rapat.id, [Segmen(0, 1, "mikrofon", "Rangga", "versi lama")])
    simpan.simpan_segmen(rapat.id, [Segmen(0, 1, "mikrofon", "Rangga", "versi baru")])
    assert [s.teks for s in simpan.ambil_segmen(rapat.id)] == ["versi baru"]


def test_segmen_tidak_tercampur_antar_rapat(simpan):
    a = simpan.buat_rapat("A", datetime(2026, 10, 1, 9, 0))
    b = simpan.buat_rapat("B", datetime(2026, 10, 2, 9, 0))
    simpan.simpan_segmen(a.id, [Segmen(0, 1, "mikrofon", "Rangga", "milik A")])
    simpan.simpan_segmen(b.id, [Segmen(0, 1, "mikrofon", "Rangga", "milik B")])
    assert [s.teks for s in simpan.ambil_segmen(a.id)] == ["milik A"]


def test_ganti_judul(simpan):
    rapat = simpan.buat_rapat("Rapat")
    simpan.ganti_judul(rapat.id, "Rapat Dana Sentosa")
    assert simpan.ambil_rapat(rapat.id).judul == "Rapat Dana Sentosa"


def rapat_dengan_pembicara(simpan):
    rapat = simpan.buat_rapat("Rapat PRK")
    simpan.simpan_segmen(rapat.id, [
        Segmen(1, 5, "mikrofon", "Pembicara 1", "Selamat siang."),
        Segmen(6, 9, "mikrofon", "Pembicara 2", "Undangan sudah dikirim."),
        Segmen(10, 12, "mikrofon", "Pembicara 1", "Bagus."),
        Segmen(13, 15, "sistem", "Peserta online", "Halo dari Zoom."),
    ])
    return rapat


def test_label_pembicara_urut_kemunculan(simpan):
    rapat = rapat_dengan_pembicara(simpan)
    assert simpan.label_pembicara(rapat.id) == ["Pembicara 1", "Pembicara 2", "Peserta online"]


def test_ganti_nama_tanpa_mengubah_label_asli(simpan):
    rapat = rapat_dengan_pembicara(simpan)
    simpan.atur_nama(rapat.id, "Pembicara 2", "Hendro")
    assert [s.pembicara for s in simpan.segmen_bernama(rapat.id)] == [
        "Pembicara 1", "Hendro", "Pembicara 1", "Peserta online"]
    assert [s.pembicara for s in simpan.ambil_segmen(rapat.id)][1] == "Pembicara 2"


def test_ganti_nama_lagi_menimpa_nama_lama(simpan):
    rapat = rapat_dengan_pembicara(simpan)
    simpan.atur_nama(rapat.id, "Pembicara 2", "Hendro")
    simpan.atur_nama(rapat.id, "Pembicara 2", "  Marlina   (Lina) ")
    assert simpan.daftar_nama(rapat.id) == {"Pembicara 2": "Marlina (Lina)"}


@pytest.mark.parametrize("nama_kosong", ["", "   ", None, "Pembicara 2"])
def test_nama_kosong_mengembalikan_label_asli(simpan, nama_kosong):
    rapat = rapat_dengan_pembicara(simpan)
    simpan.atur_nama(rapat.id, "Pembicara 2", "Hendro")
    simpan.atur_nama(rapat.id, "Pembicara 2", nama_kosong)
    assert simpan.daftar_nama(rapat.id) == {}
    assert simpan.segmen_bernama(rapat.id)[1].pembicara == "Pembicara 2"


def test_dua_label_boleh_bernama_sama(simpan):
    """Suara satu orang kadang terpecah jadi dua kelompok; memberi nama sama menyatukannya."""
    rapat = rapat_dengan_pembicara(simpan)
    simpan.atur_nama(rapat.id, "Pembicara 1", "Rangga")
    simpan.atur_nama(rapat.id, "Pembicara 2", "Rangga")
    assert {s.pembicara for s in simpan.segmen_bernama(rapat.id) if s.sumber == "mikrofon"} == {"Rangga"}


def test_nama_tetap_ada_setelah_pemisahan_ulang(simpan):
    """Pemisahan ulang menulis ulang segmen; nama untuk label yang masih ada tidak boleh hilang."""
    rapat = rapat_dengan_pembicara(simpan)
    simpan.atur_nama(rapat.id, "Pembicara 2", "Hendro")
    simpan.simpan_segmen(rapat.id, simpan.ambil_segmen(rapat.id))
    assert simpan.segmen_bernama(rapat.id)[1].pembicara == "Hendro"


def test_nama_tidak_tercampur_antar_rapat(simpan):
    a = rapat_dengan_pembicara(simpan)
    simpan.ganti_judul(a.id, "A")
    b = simpan.buat_rapat("B", datetime(2026, 1, 1, 9, 0))
    simpan.simpan_segmen(b.id, [Segmen(1, 2, "mikrofon", "Pembicara 2", "x")])
    simpan.atur_nama(a.id, "Pembicara 2", "Hendro")
    assert simpan.segmen_bernama(b.id)[0].pembicara == "Pembicara 2"


def test_simpan_dan_timpa_notulen(simpan):
    rapat = simpan.buat_rapat("Rapat PRK")
    assert simpan.ambil_notulen(rapat.id) is None
    simpan.simpan_notulen(rapat.id, "# Notulen versi 1")
    simpan.simpan_notulen(rapat.id, "# Notulen versi 2")
    assert simpan.ambil_notulen(rapat.id) == "# Notulen versi 2"


def test_ringkasan_per_template(simpan):
    rapat = simpan.buat_rapat("Rapat PRK")
    simpan.simpan_ringkasan(rapat.id, "ringkasan-umum", "## Ringkasan\nv1", "qwen3.5:4b")
    simpan.simpan_ringkasan(rapat.id, "notulen", "# Notulen", "tempel", ["PIC kosong: x"])
    simpan.simpan_ringkasan(rapat.id, "ringkasan-umum", "## Ringkasan\nv2", "qwen3.5:4b")
    assert simpan.ambil_ringkasan(rapat.id, "ringkasan-umum") == {
        "isi": "## Ringkasan\nv2", "model": "qwen3.5:4b", "masalah": [], "peserta": [], "diubah": ""}
    assert simpan.ambil_ringkasan(rapat.id, "notulen")["masalah"] == ["PIC kosong: x"]
    assert set(simpan.daftar_ringkasan(rapat.id)) == {"ringkasan-umum", "notulen"}
    assert simpan.ambil_ringkasan(rapat.id, "rapat-proyek") is None


def test_ringkasan_template_lama_dialihkan_ke_notulen(tmp_path):
    p = Penyimpanan(tmp_path / "notula.db", tmp_path / "rekaman")
    a = p.buat_rapat("A", datetime(2026, 10, 1, 9, 0))
    b = p.buat_rapat("B", datetime(2026, 10, 2, 9, 0))
    for rid, kode in ((a.id, "notulen-lai"), (b.id, "notulen-formal"), (b.id, "notulen")):
        p.db.execute("INSERT INTO ringkasan (rapat_id, template, isi, model, masalah, dibuat) "
                     "VALUES (?, ?, ?, 'x', '[]', '2026-10-24')", (rid, kode, f"isi {kode}"))
    p.db.commit()
    p.tutup()
    p2 = Penyimpanan(tmp_path / "notula.db", tmp_path / "rekaman")
    assert p2.ambil_ringkasan(a.id, "notulen")["isi"] == "isi notulen-lai"
    # Rapat B sudah punya 'notulen': yang baru dipertahankan, baris lama tidak dihapus
    assert p2.ambil_ringkasan(b.id, "notulen")["isi"] == "isi notulen"
    assert p2.ambil_ringkasan(b.id, "notulen-formal")["isi"] == "isi notulen-formal"
    p2.tutup()


def test_ringkasan_mencatat_nama_peserta_saat_dibuat(simpan):
    rapat = rapat_dengan_pembicara(simpan)
    simpan.atur_nama(rapat.id, "Pembicara 2", "Hendro")
    simpan.simpan_ringkasan(rapat.id, "ringkasan-umum", "isi", "qwen3.5:4b")
    assert simpan.ambil_ringkasan(rapat.id, "ringkasan-umum")["peserta"] == ["Pembicara 1", "Hendro", "Peserta online"]


def test_tabel_ringkasan_lama_tanpa_kolom_peserta_dibuka_aman(tmp_path):
    import sqlite3

    db = sqlite3.connect(tmp_path / "lama.db")
    db.executescript("""
        CREATE TABLE rapat (id INTEGER PRIMARY KEY, judul TEXT NOT NULL, mulai TEXT NOT NULL,
            durasi_detik REAL, folder TEXT NOT NULL, status TEXT NOT NULL);
        CREATE TABLE ringkasan (rapat_id INTEGER NOT NULL, template TEXT NOT NULL, isi TEXT NOT NULL,
            model TEXT NOT NULL, masalah TEXT NOT NULL, dibuat TEXT NOT NULL, PRIMARY KEY (rapat_id, template));
        INSERT INTO rapat VALUES (1, 'Rapat', '2026-10-24T09:00:00', 60, 'x', 'ditranskrip');
        INSERT INTO ringkasan VALUES (1, 'ringkasan-umum', 'isi lama', 'qwen3.5:4b', '[]', '2026-10-24T09:05:00');
    """)
    db.close()
    p = Penyimpanan(tmp_path / "lama.db", tmp_path / "rekaman")
    assert p.ambil_ringkasan(1, "ringkasan-umum") == {
        "isi": "isi lama", "model": "qwen3.5:4b", "masalah": [], "peserta": [], "diubah": ""}
    p.tutup()


def test_semua_teks_untuk_frekuensi_kamus(simpan):
    a = simpan.buat_rapat("A", datetime(2026, 10, 1, 9, 0))
    b = simpan.buat_rapat("B", datetime(2026, 10, 2, 9, 0))
    simpan.simpan_segmen(a.id, [Segmen(0, 1, "mikrofon", "Rangga", "Dana Sentosa")])
    simpan.simpan_segmen(b.id, [Segmen(0, 1, "mikrofon", "Rangga", "PRK")])
    assert set(simpan.semua_teks().split("\n")) == {"Dana Sentosa", "PRK"}


def test_notulen_tetap_ada_setelah_dibuka_ulang(tmp_path):
    p = Penyimpanan(tmp_path / "notula.db", tmp_path / "rekaman")
    rapat = p.buat_rapat("Rapat PRK")
    p.simpan_notulen(rapat.id, "# Notulen: Rapat PRK")
    p.tutup()
    p2 = Penyimpanan(tmp_path / "notula.db", tmp_path / "rekaman")
    assert p2.ambil_notulen(rapat.id) == "# Notulen: Rapat PRK"
    p2.tutup()


def test_database_lama_tanpa_tabel_nama_tetap_bisa_dibuka(tmp_path):
    """Database dari Tahap 2 belum punya tabel nama_pembicara; membukanya harus menambahkan tabel itu."""
    import sqlite3

    db = sqlite3.connect(tmp_path / "lama.db")
    db.executescript("""
        CREATE TABLE rapat (id INTEGER PRIMARY KEY, judul TEXT NOT NULL, mulai TEXT NOT NULL,
            durasi_detik REAL, folder TEXT NOT NULL, status TEXT NOT NULL);
        CREATE TABLE segmen (id INTEGER PRIMARY KEY, rapat_id INTEGER NOT NULL, mulai REAL NOT NULL,
            selesai REAL NOT NULL, sumber TEXT NOT NULL, pembicara TEXT NOT NULL, teks TEXT NOT NULL);
        INSERT INTO rapat VALUES (1, 'Rapat lama', '2026-10-23T15:35:05', 69, 'x', 'ditranskrip');
        INSERT INTO segmen VALUES (1, 1, 0, 1, 'mikrofon', 'Rangga', 'halo');
    """)
    db.close()
    p = Penyimpanan(tmp_path / "lama.db", tmp_path / "rekaman")
    p.atur_nama(1, "Rangga", "Rangga Saba")
    assert p.segmen_bernama(1)[0].pembicara == "Rangga Saba"
    p.tutup()


@pytest.mark.parametrize("judul, harapan", [
    ("Rapat KRP / Dana Sentosa: Q4?", "Rapat-KRP-Dana-Sentosa-Q4"),
    ("   ", "Rapat"),
    ("Rapat ke-2 (lanjutan)", "Rapat-ke-2-lanjutan"),
])
def test_nama_folder_aman_untuk_windows(judul, harapan):
    assert nama_folder(judul, datetime(2026, 10, 23, 9, 0, 0)) == f"2026-10-23_090000_{harapan}"


# Rahasia, jenis, asal, momen, bab, centang tugas

def test_rapat_baru_bawaan_tidak_rahasia_dan_bisa_diubah(simpan):
    r = simpan.buat_rapat("Rapat DPK")
    assert (r.rahasia, r.jenis, r.asal) == (False, "", "rekam")
    simpan.atur_rahasia(r.id, True)
    simpan.atur_jenis(r.id, "online")
    r = simpan.ambil_rapat(r.id)
    assert (r.rahasia, r.jenis) == (True, "online")
    simpan.atur_rahasia(r.id, False)
    assert simpan.ambil_rapat(r.id).rahasia is False


def test_rapat_impor_dan_nilai_tidak_dikenal_ditolak(simpan):
    assert simpan.buat_rapat("Impor Fathom", asal="impor").asal == "impor"
    r = simpan.buat_rapat("Rapat")
    with pytest.raises(ValueError):
        simpan.atur_jenis(r.id, "rapat kerja")
    with pytest.raises(ValueError):
        simpan.buat_rapat("X", asal="unggah")


def test_momen_urut_menurut_waktu_dan_bisa_dihapus(simpan):
    r = simpan.buat_rapat("Rapat")
    a = simpan.tambah_momen(r.id, 47.5, "tanda")
    simpan.tambah_momen(r.id, 12.0, "catatan", "  Dania   kirim data  Jumat ")
    simpan.tambah_momen(r.id, -3, "tanda")
    momen = simpan.ambil_momen(r.id)
    assert [(m.detik, m.jenis, m.teks) for m in momen] == [
        (0.0, "tanda", ""), (12.0, "catatan", "Dania kirim data Jumat"), (47.5, "tanda", "")]
    simpan.hapus_momen(a)
    assert [m.detik for m in simpan.ambil_momen(r.id)] == [0.0, 12.0]
    with pytest.raises(ValueError):
        simpan.tambah_momen(r.id, 1, "penting")


def test_bab_diganti_seluruhnya_saat_disimpan_ulang(simpan):
    r = simpan.buat_rapat("Rapat")
    simpan.simpan_bab(r.id, [Bab(42, "Konsumsi"), Bab(1, "Undangan", "30 konfirmasi")])
    assert [b.judul for b in simpan.ambil_bab(r.id)] == ["Undangan", "Konsumsi"]
    simpan.simpan_bab(r.id, [Bab(20, "Materi Dana Sentosa")])
    assert simpan.ambil_bab(r.id) == [Bab(20.0, "Materi Dana Sentosa", "")]


def test_kunci_tugas_tahan_terhadap_waktu_spasi_dan_huruf_besar():
    assert kunci_tugas("Kirim data keuangan [00:34].") == "kirim data keuangan"
    assert kunci_tugas("  KIRIM   data keuangan ") == kunci_tugas("Kirim data keuangan [01:02:03]")
    assert kunci_tugas("[00:34]") == ""


def test_centang_tugas_bertahan_dan_bisa_dibatalkan(simpan):
    r = simpan.buat_rapat("Rapat")
    simpan.tandai_tugas(r.id, "Kirim data keuangan [00:34]")
    simpan.tandai_tugas(r.id, "Kirim data keuangan [00:34]")  # dua kali tetap satu
    # Ringkasan dibuat ulang dengan rujukan waktu berbeda: centang tetap dikenali
    assert kunci_tugas("Kirim data keuangan [00:36]") in simpan.tugas_selesai(r.id)
    simpan.tandai_tugas(r.id, "kirim data keuangan", selesai=False)
    assert simpan.tugas_selesai(r.id) == set()
    with pytest.raises(ValueError):
        simpan.tandai_tugas(r.id, "  [00:10] ")


def test_hapus_rapat_kosong_membuang_opus_yang_hanya_berisi_kepala_file(simpan):
    rapat = simpan.buat_rapat("Gagal mulai")
    (rapat.folder / "mikrofon.ogg").write_bytes(b"OggS" + b"\x00" * 600)  # sekitar ukuran kepala Opus tanpa audio
    assert simpan.hapus_rapat_kosong(rapat.id) is True
    assert not rapat.folder.exists()


def test_hapus_rapat_kosong_tidak_membuang_opus_yang_berisi_suara(simpan):
    rapat = simpan.buat_rapat("Sempat merekam")
    (rapat.folder / "mikrofon.ogg").write_bytes(b"OggS" + b"\x00" * 50_000)
    assert simpan.hapus_rapat_kosong(rapat.id) is True
    assert (rapat.folder / "mikrofon.ogg").exists(), "audio yang ada isinya tidak dibuang"
