"""Tes sunting dan koreksi ringkasan: riwayat versi, perintah di jembatan, dan logika koreksi dengan AI tiruan."""

import time
from datetime import datetime

import pytest

from notula import glosarium, ringkasan
from notula.jembatan import Jembatan
from notula.penyimpanan import Penyimpanan, Segmen
from notula.ringkasan import kutipan_relevan, ringkas_perubahan

RINGKASAN_LAMA = """## Ringkasan
Kegiatan Pekan Raya dibahas untuk tanggal 6 Desember. Panitia akan mengirim undangan. [00:10]

## Poin Penting
- Kegiatan dilaksanakan pada 6 Desember [00:10]
- Anggaran disetujui [01:05]

## Tindak Lanjut
- Kirim undangan, PIC: Dania, tenggat: BELUM DITENTUKAN [00:30]"""

RINGKASAN_BARU = RINGKASAN_LAMA.replace("tanggal 6 Desember", "tanggal 29 November sampai 20 Desember").replace(
    "pada 6 Desember", "pada 29 November sampai 20 Desember")


@pytest.fixture(autouse=True)
def kamus_uji(tmp_path, monkeypatch):
    berkas = tmp_path / "kamus.txt"
    berkas.write_text("# kamus uji\nPekan Raya | |\n", encoding="utf-8")
    monkeypatch.setattr(glosarium, "FILE_GLOSARIUM", berkas)


class AIPalsu:
    """Menjawab koreksi dengan teks yang diatur tes, dan mencatat apa yang ditanyakan."""

    def __init__(self, jawaban=RINGKASAN_BARU, galat=None):
        self.jawaban, self.galat, self.pertanyaan, self.lokal_saja = jawaban, galat, [], False
        self.statistik = {}

    def periksa_siap(self):
        pass

    def hanya_lokal(self):
        self.lokal_saja = True

    def tanya(self, sistem, isi, json_saja=False, num_ctx=None, kemajuan=None, batal=None, aliran=None):
        self.pertanyaan.append((sistem, isi))
        if self.galat:
            raise self.galat
        if aliran:
            aliran(self.jawaban[:20])
        return self.jawaban


def buat_jembatan(tmp_path, ai):
    j = Jembatan(tmp_path / "uji.db", tmp_path / "rekaman", buat_ai=lambda: ai)
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    rapat = simpan.buat_rapat("Rapat Pekan Raya", datetime(2026, 11, 20, 10, 0))
    simpan.simpan_segmen(rapat.id, [
        Segmen(10.0, 14.0, "mikrofon", "Rangga", "Kita bahas Pekan Raya tanggal 6 Desember."),
        Segmen(30.0, 34.0, "sistem", "Dania", "Undangan saya kirim minggu ini."),
        Segmen(65.0, 70.0, "mikrofon", "Rangga", "Koreksi, kegiatannya mulai 29 November sampai 20 Desember."),
    ])
    simpan.simpan_ringkasan(rapat.id, "ringkasan-umum", RINGKASAN_LAMA, "qwen3.5:4b")
    simpan.tutup()
    return j, rapat.id


def tunggu_koreksi(j):
    for _ in range(200):
        if not j.status_koreksi_ringkasan()["aktif"]:
            return j.status_koreksi_ringkasan()
        time.sleep(0.02)
    raise AssertionError("koreksi tidak selesai")


# Penyimpanan: riwayat versi

@pytest.fixture
def simpan(tmp_path):
    s = Penyimpanan(tmp_path / "uji.db", tmp_path / "rekaman")
    yield s
    s.tutup()


def rapat_dengan_ringkasan(simpan):
    rapat = simpan.buat_rapat("Rapat uji")
    simpan.simpan_ringkasan(rapat.id, "ringkasan-umum", "## Ringkasan\nv1", "qwen3.5:4b")
    return rapat


def test_database_baru_punya_tabel_riwayat_dan_kolom_diubah(simpan):
    rapat = rapat_dengan_ringkasan(simpan)
    assert simpan.ambil_ringkasan(rapat.id, "ringkasan-umum")["diubah"] == ""
    assert simpan.daftar_riwayat_ringkasan(rapat.id, "ringkasan-umum") == []


def test_ubah_ringkasan_menyimpan_versi_lama_dan_mencatat_waktu(simpan):
    rapat = rapat_dengan_ringkasan(simpan)
    assert simpan.ubah_ringkasan(rapat.id, "ringkasan-umum", "## Ringkasan\nv2 disunting", "sebelum disunting") is True
    sekarang = simpan.ambil_ringkasan(rapat.id, "ringkasan-umum")
    assert sekarang["isi"] == "## Ringkasan\nv2 disunting" and sekarang["diubah"] != "" and sekarang["model"] == "qwen3.5:4b"
    riwayat = simpan.daftar_riwayat_ringkasan(rapat.id, "ringkasan-umum")
    assert [r["alasan"] for r in riwayat] == ["sebelum disunting"] and riwayat[0]["awal"] == "## Ringkasan v1"
    assert simpan.ambil_riwayat_ringkasan(rapat.id, "ringkasan-umum", riwayat[0]["id"])["isi"] == "## Ringkasan\nv1"


def test_isi_yang_sama_tidak_membuat_riwayat(simpan):
    rapat = rapat_dengan_ringkasan(simpan)
    assert simpan.ubah_ringkasan(rapat.id, "ringkasan-umum", "## Ringkasan\nv1", "sebelum disunting") is False
    assert simpan.daftar_riwayat_ringkasan(rapat.id, "ringkasan-umum") == []
    assert simpan.ubah_ringkasan(rapat.id, "notulen", "x", "sebelum disunting") is False, "ringkasan yang tidak ada"


def test_membuat_ulang_ringkasan_tidak_menghapus_suntingan_pemakai(simpan):
    rapat = rapat_dengan_ringkasan(simpan)
    simpan.ubah_ringkasan(rapat.id, "ringkasan-umum", "## Ringkasan\nHasil sunting saya", "sebelum disunting")
    simpan.simpan_ringkasan(rapat.id, "ringkasan-umum", "## Ringkasan\nv3 buatan AI", "qwen3.5:4b")
    sekarang = simpan.ambil_ringkasan(rapat.id, "ringkasan-umum")
    assert sekarang["diubah"] == "", "ringkasan baru dari AI dianggap asli lagi"
    isi_riwayat = [simpan.ambil_riwayat_ringkasan(rapat.id, "ringkasan-umum", r["id"])["isi"]
                   for r in simpan.daftar_riwayat_ringkasan(rapat.id, "ringkasan-umum")]
    assert "## Ringkasan\nHasil sunting saya" in isi_riwayat, "suntingan pemakai tersimpan di riwayat"


def test_pulihkan_ringkasan_dan_pemulihan_pun_masuk_riwayat(simpan):
    rapat = rapat_dengan_ringkasan(simpan)
    simpan.ubah_ringkasan(rapat.id, "ringkasan-umum", "## Ringkasan\nv2", "sebelum disunting")
    awal = simpan.daftar_riwayat_ringkasan(rapat.id, "ringkasan-umum")[0]["id"]
    assert simpan.pulihkan_ringkasan(rapat.id, "ringkasan-umum", awal) is True
    assert simpan.ambil_ringkasan(rapat.id, "ringkasan-umum")["isi"] == "## Ringkasan\nv1"
    assert [r["alasan"] for r in simpan.daftar_riwayat_ringkasan(rapat.id, "ringkasan-umum")][0] == "sebelum dikembalikan ke versi lama"
    assert simpan.pulihkan_ringkasan(rapat.id, "ringkasan-umum", 99999) is False


def test_riwayat_dibatasi_sepuluh_versi_dan_terpisah_per_template(simpan):
    rapat = rapat_dengan_ringkasan(simpan)
    simpan.simpan_ringkasan(rapat.id, "notulen", "# Notulen", "qwen3.5:4b")
    for i in range(15):
        simpan.ubah_ringkasan(rapat.id, "ringkasan-umum", f"## Ringkasan\nversi {i + 2}", "sebelum disunting")
    assert len(simpan.daftar_riwayat_ringkasan(rapat.id, "ringkasan-umum")) == 10
    assert simpan.daftar_riwayat_ringkasan(rapat.id, "notulen") == []
    paling_lama = simpan.daftar_riwayat_ringkasan(rapat.id, "ringkasan-umum")[-1]
    assert paling_lama["awal"] == "## Ringkasan versi 6", "yang paling lama dibuang lebih dulu"


def test_riwayat_ikut_terhapus_bersama_rapat(simpan):
    rapat = rapat_dengan_ringkasan(simpan)
    simpan.ubah_ringkasan(rapat.id, "ringkasan-umum", "## Ringkasan\nv2", "sebelum disunting")
    simpan.hapus_rapat(rapat.id)
    assert simpan.db.execute("SELECT COUNT(*) FROM ringkasan_riwayat").fetchone()[0] == 0


# Logika koreksi

def test_kutipan_relevan_memuat_kalimat_yang_menyebut_kata_kunci_beserta_tetangganya():
    segmen = [Segmen(float(i * 10), float(i * 10 + 5), "mikrofon", "Rangga", t) for i, t in enumerate(
        ["Selamat pagi.", "Kita mulai.", "Kegiatan 6 Desember.", "Ada pertanyaan?", "Tidak ada.", "Sampai 20 Desember ya.", "Terima kasih."])]
    kutipan = kutipan_relevan(segmen, "Kegiatan berlangsung sampai 20 Desember", konteks=1)
    assert "Sampai 20 Desember ya." in kutipan and "Kegiatan 6 Desember." in kutipan
    assert "Selamat pagi." not in kutipan, "bagian yang tidak berkaitan tidak dikirim"


def test_kutipan_tanpa_kecocokan_memakai_awal_dan_akhir_rapat():
    segmen = [Segmen(float(i), float(i + 1), "mikrofon", "Rangga", f"kalimat nomor {i}") for i in range(100)]
    kutipan = kutipan_relevan(segmen, "zzzz qqqq", maks=10)
    assert "kalimat nomor 0" in kutipan and "kalimat nomor 99" in kutipan and "kalimat nomor 50" not in kutipan


def test_ringkas_perubahan_hanya_baris_yang_berbeda():
    perubahan = ringkas_perubahan(RINGKASAN_LAMA, RINGKASAN_BARU)
    assert [p["jenis"] for p in perubahan] == ["ubah", "ubah"]
    assert "6 Desember" in perubahan[0]["sebelum"] and "20 Desember" in perubahan[0]["sesudah"]
    assert ringkas_perubahan("a\nb", "a\nb\nc") == [{"jenis": "tambah", "sebelum": "", "sesudah": "c"}]
    assert ringkas_perubahan("a\nb", "a") == [{"jenis": "hapus", "sebelum": "b", "sesudah": ""}]


def test_koreksi_ringkasan_membuang_pagar_kode_dan_memeriksa_hasil():
    from notula.template import ambil_template

    ai = AIPalsu(jawaban="```markdown\n" + RINGKASAN_BARU + "\n```")
    segmen = [Segmen(10.0, 14.0, "mikrofon", "Rangga", "tanggal 6 Desember"), Segmen(65.0, 70.0, "mikrofon", "Rangga", "sampai 20 Desember"),
              Segmen(30.0, 34.0, "mikrofon", "Rangga", "undangan"), Segmen(5.0, 9.0, "mikrofon", "Rangga", "anggaran")]
    teks, masalah, perubahan, baru = ringkasan.koreksi_ringkasan(
        ai, RINGKASAN_LAMA, "Kegiatan 29 November sampai 20 Desember", segmen, ambil_template("ringkasan-umum"), istilah=[])
    assert teks == RINGKASAN_BARU and len(perubahan) == 2
    sistem, isi = ai.pertanyaan[0]
    assert "Kegiatan 29 November sampai 20 Desember" in sistem and "HANYA bagian" in sistem
    assert "RINGKASAN SAAT INI" in isi and "sampai 20 Desember" in isi, "kutipan transkrip yang relevan ikut dikirim"


# Jembatan

def test_sunting_ringkasan_menyimpan_dan_melaporkan_status(tmp_path):
    j, rid = buat_jembatan(tmp_path, AIPalsu())
    hasil = j.sunting_ringkasan(rid, "ringkasan-umum", RINGKASAN_BARU)
    assert hasil["ok"] and hasil["berubah"] is True and hasil["diubah"] != "" and hasil["jumlah_riwayat"] == 1
    assert j.ambil_ringkasan(rid, "ringkasan-umum")["isi"] == RINGKASAN_BARU
    assert j.sunting_ringkasan(rid, "ringkasan-umum", RINGKASAN_BARU)["berubah"] is False, "tidak ada yang berubah"


def test_sunting_ditolak_bila_kosong_terlalu_panjang_atau_ringkasan_belum_ada(tmp_path):
    j, rid = buat_jembatan(tmp_path, AIPalsu())
    assert j.sunting_ringkasan(rid, "ringkasan-umum", "   \n ")["ok"] is False
    assert j.sunting_ringkasan(rid, "ringkasan-umum", "x" * 60001)["ok"] is False
    assert "belum dibuat" in j.sunting_ringkasan(rid, "notulen", "isi")["pesan"]
    assert j.ambil_ringkasan(rid, "ringkasan-umum")["isi"] == RINGKASAN_LAMA, "yang ditolak tidak mengubah apa pun"


def test_sunting_menjalankan_pemeriksa_lagi_pada_teks_baru(tmp_path):
    j, rid = buat_jembatan(tmp_path, AIPalsu())
    hasil = j.sunting_ringkasan(rid, "ringkasan-umum", "Cuma satu kalimat tanpa bagian wajib.")
    assert hasil["masalah"], "bagian wajib hilang, pemeriksa melaporkannya"


def test_riwayat_dan_kembalikan_lewat_jembatan(tmp_path):
    j, rid = buat_jembatan(tmp_path, AIPalsu())
    j.sunting_ringkasan(rid, "ringkasan-umum", RINGKASAN_BARU)
    riwayat = j.riwayat_ringkasan(rid, "ringkasan-umum")["riwayat"]
    assert [r["alasan"] for r in riwayat] == ["sebelum disunting"]
    hasil = j.kembalikan_ringkasan(rid, "ringkasan-umum", riwayat[0]["id"])
    assert hasil["ok"] and hasil["isi"] == RINGKASAN_LAMA and hasil["jumlah_riwayat"] == 2
    assert j.kembalikan_ringkasan(rid, "ringkasan-umum", 99999)["ok"] is False


def test_koreksi_ai_menghasilkan_usulan_yang_belum_tersimpan(tmp_path):
    ai = AIPalsu()
    j, rid = buat_jembatan(tmp_path, ai)
    assert j.mulai_koreksi_ringkasan(rid, "ringkasan-umum", "Kegiatan berlangsung 29 November sampai 20 Desember.") == {"ok": True}
    status = tunggu_koreksi(j)
    assert status["ada_usulan"] and status["galat"] == "" and len(status["perubahan"]) == 2
    assert j.ambil_ringkasan(rid, "ringkasan-umum")["isi"] == RINGKASAN_LAMA, "usulan belum disimpan sampai pemakai menerapkannya"


def test_menerapkan_usulan_menyimpan_dengan_riwayat_dan_alasan(tmp_path):
    j, rid = buat_jembatan(tmp_path, AIPalsu())
    j.mulai_koreksi_ringkasan(rid, "ringkasan-umum", "Kegiatan berlangsung 29 November sampai 20 Desember.")
    tunggu_koreksi(j)
    hasil = j.terapkan_koreksi_ringkasan(rid, "ringkasan-umum", "Kegiatan berlangsung 29 November sampai 20 Desember.")
    assert hasil["ok"] and hasil["isi"] == RINGKASAN_BARU and hasil["diubah"] != ""
    alasan = j.riwayat_ringkasan(rid, "ringkasan-umum")["riwayat"][0]["alasan"]
    assert alasan.startswith("sebelum koreksi AI: Kegiatan berlangsung")
    assert j.terapkan_koreksi_ringkasan(rid, "ringkasan-umum")["ok"] is False, "usulan hanya bisa diterapkan sekali"


def test_terapkan_tanpa_usulan_atau_untuk_rapat_lain_ditolak(tmp_path):
    j, rid = buat_jembatan(tmp_path, AIPalsu())
    assert j.terapkan_koreksi_ringkasan(rid, "ringkasan-umum")["ok"] is False
    j.mulai_koreksi_ringkasan(rid, "ringkasan-umum", "Kegiatan berlangsung 29 November sampai 20 Desember.")
    tunggu_koreksi(j)
    assert j.terapkan_koreksi_ringkasan(rid + 1, "ringkasan-umum")["ok"] is False
    assert j.terapkan_koreksi_ringkasan(rid, "notulen")["ok"] is False


def test_koreksi_ditolak_bila_terlalu_pendek_terlalu_panjang_atau_ringkasan_tidak_ada(tmp_path):
    j, rid = buat_jembatan(tmp_path, AIPalsu())
    assert "jelas" in j.mulai_koreksi_ringkasan(rid, "ringkasan-umum", "ganti")["pesan"]
    assert j.mulai_koreksi_ringkasan(rid, "ringkasan-umum", "kata " * 200)["ok"] is False
    assert "belum dibuat" in j.mulai_koreksi_ringkasan(rid, "notulen", "Kegiatan sampai 20 Desember.")["pesan"]


def test_koreksi_yang_menghasilkan_teks_terlalu_pendek_atau_tanpa_perubahan_tidak_dipakai(tmp_path):
    j, rid = buat_jembatan(tmp_path, AIPalsu(jawaban="## Ringkasan\nSingkat."))
    j.mulai_koreksi_ringkasan(rid, "ringkasan-umum", "Kegiatan berlangsung 29 November sampai 20 Desember.")
    status = tunggu_koreksi(j)
    assert not status["ada_usulan"] and "tidak lengkap" in status["galat"]
    j2, rid2 = buat_jembatan(tmp_path / "dua", AIPalsu(jawaban=RINGKASAN_LAMA))
    j2.mulai_koreksi_ringkasan(rid2, "ringkasan-umum", "Kegiatan berlangsung 29 November sampai 20 Desember.")
    status = tunggu_koreksi(j2)
    assert not status["ada_usulan"] and "tidak menemukan" in status["galat"]


def test_koreksi_gagal_dilaporkan_dengan_pesan_bukan_dilempar(tmp_path):
    j, rid = buat_jembatan(tmp_path, AIPalsu(galat=RuntimeError("koneksi putus")))
    j.mulai_koreksi_ringkasan(rid, "ringkasan-umum", "Kegiatan berlangsung 29 November sampai 20 Desember.")
    status = tunggu_koreksi(j)
    assert not status["ada_usulan"] and "gagal" in status["galat"] and "sunting manual" in status["galat"]
    assert j.ambil_ringkasan(rid, "ringkasan-umum")["isi"] == RINGKASAN_LAMA


def test_rapat_rahasia_dikoreksi_hanya_dengan_ai_lokal(tmp_path):
    ai = AIPalsu()
    j, rid = buat_jembatan(tmp_path, ai)
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    simpan.atur_rahasia(rid, True)
    simpan.tutup()
    j.mulai_koreksi_ringkasan(rid, "ringkasan-umum", "Kegiatan berlangsung 29 November sampai 20 Desember.")
    tunggu_koreksi(j)
    assert ai.lokal_saja is True


def test_koreksi_kedua_saat_yang_pertama_berjalan_ditolak_dan_batal_membuang_usulan(tmp_path):
    j, rid = buat_jembatan(tmp_path, AIPalsu())
    j.mulai_koreksi_ringkasan(rid, "ringkasan-umum", "Kegiatan berlangsung 29 November sampai 20 Desember.")
    tunggu_koreksi(j)
    assert j.status_koreksi_ringkasan()["ada_usulan"]
    assert j.batalkan_koreksi_ringkasan() is True
    assert not j.status_koreksi_ringkasan()["ada_usulan"], "usulan yang dibatalkan dibuang"
    assert j.terapkan_koreksi_ringkasan(rid, "ringkasan-umum")["ok"] is False


def test_aturan_koreksi_di_tengah_rapat_ada_di_semua_template():
    from notula.template import ATURAN_UMUM, daftar_template

    assert "versi TERAKHIR" in ATURAN_UMUM and "rentang" in ATURAN_UMUM.lower()
    assert all("versi TERAKHIR" in t.perintah() for t in daftar_template()), "setiap template ikut aturan ini"
    assert "koreksi" in ringkasan.PERINTAH_CATATAN_BAGIAN and "lengkap" in ringkasan.PERINTAH_CATATAN_BAGIAN
