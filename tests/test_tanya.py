"""Tanya rapat dan pencarian: pemilihan sumber, rujukan, dan aturan Rahasia. Semua rapat fiktif, AI palsu."""

import time
from datetime import datetime

import pytest

from notula import tanya
from notula.jembatan import Jembatan
from notula.penyedia import AIGabungan
from notula.penyimpanan import Penyimpanan, Segmen, pecah_kata_cari


class AIPalsu:
    model = "uji"

    def __init__(self, jawaban="Tiga juta rupiah [S1]."):
        self.jawaban, self.isi, self.statistik = jawaban, [], {}

    def periksa_siap(self):
        pass

    def tanya(self, sistem, isi, json_saja=False, num_ctx=None, kemajuan=None, batal=None, aliran=None):
        self.isi.append(isi)
        if isinstance(self.jawaban, Exception):
            raise self.jawaban
        if aliran:
            aliran(self.jawaban)
        return self.jawaban


def rapat(simpan, judul, kalimat, rahasia=False, ringkasan=""):
    r = simpan.buat_rapat(judul, datetime(2026, 12, 1, 9, len(simpan.daftar_rapat())))
    simpan.selesaikan_rekaman(r.id, 600)
    simpan.simpan_segmen(r.id, [Segmen(i * 60.0, i * 60.0 + 9, "sistem", "Rangga", t) for i, t in enumerate(kalimat)])
    if ringkasan:
        simpan.simpan_ringkasan(r.id, "notulen", ringkasan, "uji")
    if rahasia:
        simpan.atur_rahasia(r.id, True)
    return r.id


@pytest.fixture
def simpan(tmp_path):
    s = Penyimpanan(tmp_path / "u.db", tmp_path / "r")
    yield s
    s.tutup()


def jembatan(tmp_path, ai):
    return Jembatan(tmp_path / "u.db", tmp_path / "r", buat_ai=lambda: ai)


def tunggu(j):
    for _ in range(200):
        if not j.status_tanya()["aktif"]:
            return j.status_tanya()
        time.sleep(0.01)
    raise AssertionError("tanya tidak selesai")


# Pencarian

def test_cari_semua_kata_walau_urutan_dan_kalimatnya_berbeda(simpan):
    a = rapat(simpan, "Panitia", ["Konsumsi dibahas nanti.", "Soal anggaran sudah final.", "Anggaran untuk konsumsi tiga juta."])
    rapat(simpan, "Lain", ["Anggaran saja."])
    assert simpan.cari("anggaran konsumsi") == {a: (3, 120.0, "Anggaran untuk konsumsi tiga juta.")}
    assert simpan.cari('"konsumsi anggaran"') == {}
    assert list(simpan.cari('"untuk konsumsi"')) == [a]


def test_cari_juga_di_ringkasan_dan_judul(simpan, tmp_path):
    a = rapat(simpan, "Evaluasi Bazar", ["Halo."], ringkasan="## Keputusan\n- Sewa tenda ditunda")
    assert simpan.cari("tenda bazar") == {a: (0, None, "Sewa tenda ditunda")}
    assert jembatan(tmp_path, None).cari("tenda")[0]["waktu"] == ""


def test_pecah_kata_cari():
    assert pecah_kata_cari('Dana "Dana  Cadangan" dana 50%') == ["dana", "dana cadangan", "50%"]
    assert pecah_kata_cari('"') == [] and pecah_kata_cari(None) == []


def test_teks_rapat_yang_dihapus_tidak_tersisa_di_file_database(simpan, tmp_path):
    r = rapat(simpan, "Hapus", ["KALIMATUNIKSEKALI"], ringkasan="RINGKASUNIKSEKALI")
    simpan.hapus_rapat(r)
    isi = (tmp_path / "u.db").read_bytes()
    assert b"KALIMATUNIKSEKALI" not in isi and b"RINGKASUNIKSEKALI" not in isi


# Pemilihan sumber dan rujukan

def test_pilih_mendahulukan_potongan_yang_memuat_kata_langka():
    p = [tanya.Potongan(1, "R", i, t) for i, t in enumerate(["anggaran umum", "anggaran konsumsi panitia", "cuaca cerah"])]
    assert [x.detik for x in tanya.pilih("Berapa anggaran konsumsinya?", p)] == [1, 0]
    assert tanya.pilih("apa itu yang?", p) == [] and tanya.pilih("anggaran", []) == []


def test_rujukan_ke_sumber_yang_tidak_ada_dibuang():
    assert tanya.rapikan_rujukan("A [S1, S9]. B [S2][S7].", 2) == ("A [S1]. B [S2].", [1, 2])
    assert tanya.rapikan_rujukan("Tanpa sumber.", 3) == ("Tanpa sumber.", [])


def test_jawaban_tanpa_rujukan_ditandai_kecuali_tidak_ditemukan():
    s = [tanya.Potongan(1, "R", 0.0, "isi")]
    assert tanya.jawab(AIPalsu("Lima juta."), "x", s)["tanpa_rujukan"] is True
    assert tanya.jawab(AIPalsu("Tidak ditemukan di rapat"), "x", s)["tanpa_rujukan"] is False


def test_tanpa_sumber_ai_tidak_dipanggil():
    ai = AIPalsu()
    assert tanya.jawab(ai, "x", [])["jawaban"] == tanya.TIDAK_ADA and ai.isi == []


# Lewat Jembatan

def test_jawaban_membawa_sumber_dengan_waktu(simpan, tmp_path):
    a = rapat(simpan, "Panitia", ["Pembukaan."] * 3 + ["Anggaran konsumsi tiga juta."])
    j = jembatan(tmp_path, AIPalsu())
    assert j.mulai_tanya(a, "berapa anggaran konsumsi?")["ok"]
    h = tunggu(j)["hasil"]
    assert h["jawaban"] == "Tiga juta rupiah [S1]." and h["sumber"] == [{"nomor": 1, "rapat_id": a, "judul": "Panitia", "waktu": "00:00"}]


def test_ringkasan_selalu_ikut_untuk_satu_rapat(simpan, tmp_path):
    a = rapat(simpan, "Panitia", ["Oke, sepakat ya."], ringkasan="# Notulen\n\n## Keputusan\n- Lokasi di aula")
    ai = AIPalsu()
    j = jembatan(tmp_path, ai)
    j.mulai_tanya(a, "hasil akhirnya bagaimana?")
    tunggu(j)
    assert "Lokasi di aula" in ai.isi[0]


def test_rapat_rahasia_hanya_dijawab_ai_laptop(simpan, tmp_path):
    a = rapat(simpan, "Gaji", ["Anggaran gaji naik."], rahasia=True)
    awan, lokal = AIPalsu(), AIPalsu("Naik [S1].")
    j = jembatan(tmp_path, AIGabungan(awan, lokal))
    j.mulai_tanya(a, "anggaran gaji bagaimana?")
    h = tunggu(j)["hasil"]
    assert awan.isi == [] and len(lokal.isi) == 1 and h["awan"] is False


def test_semua_rapat_lewat_awan_melewati_rapat_rahasia(simpan, tmp_path):
    a = rapat(simpan, "Umum", ["Anggaran umum dibahas."])
    rapat(simpan, "Gaji", ["Anggaran KODERAHASIA naik."], rahasia=True)
    awan = AIPalsu("Dibahas [S1].")
    j = jembatan(tmp_path, AIGabungan(awan, AIPalsu()))
    j.mulai_tanya(a, "anggaran bagaimana?", True)
    h = tunggu(j)["hasil"]
    assert h["rahasia_dilewati"] == 1 and h["awan"] is True
    assert len(awan.isi) == 1 and "KODERAHASIA" not in awan.isi[0] and "Gaji" not in awan.isi[0]


def test_semua_rapat_dengan_ai_laptop_menyertakan_rahasia(simpan, tmp_path):
    a = rapat(simpan, "Umum", ["Cuaca."])
    rapat(simpan, "Gaji", ["Anggaran gaji naik."], rahasia=True)
    lokal = AIPalsu()
    j = jembatan(tmp_path, lokal)
    j.mulai_tanya(a, "anggaran gaji?", True)
    assert tunggu(j)["hasil"]["rahasia_dilewati"] == 0 and "gaji naik" in lokal.isi[0]


def test_isian_salah_dan_galat_ai_menjadi_pesan(simpan, tmp_path):
    a = rapat(simpan, "R", ["Anggaran."])
    j = jembatan(tmp_path, AIPalsu(RuntimeError("isi internal")))
    assert not j.mulai_tanya(a, " ? ")["ok"] and not j.mulai_tanya(a, "x" * 401)["ok"]
    j.mulai_tanya(a, "anggaran?")
    st = tunggu(j)
    assert st["hasil"] is None and "isi internal" not in st["galat"] and st["galat"]
