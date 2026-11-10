import shutil

import numpy as np
import pytest

from notula import lokasi
from notula.pembicara import (
    JENIS_CAMPURAN,
    JENIS_ONLINE,
    JENIS_TATAP_MUKA,
    MODEL_SIDIK_SUARA,
    PemisahPembicara,
    _siluet,
    kelompokkan,
)
from notula.penyimpanan import Penyimpanan, Segmen
from notula.perekam import NAMA_MIKROFON, NAMA_SISTEM

# Rekaman naskah dua pembicara dari uji 1c (Rangga dan rekan bergantian), hanya ada di laptop Rangga
REKAMAN_BDA = lokasi.AKAR / "rekaman" / "uji" / "Uji-Mikrofon-23-10-2026_134904.wav"
# Waktu kalimat dari transkrip Whisper rekaman itu, dengan pembicara sebenarnya dari naskah
KALIMAT_BDA = [
    (1.4, 6.4, "Y"), (6.4, 11.3, "Y"), (11.3, 15.3, "R"), (15.3, 20.6, "R"), (20.6, 28.6, "Y"),
    (28.6, 34.6, "R"), (34.6, 42.6, "Y"), (42.6, 47.6, "R"), (47.6, 54.9, "Y"), (54.9, 58.9, "R"),
]
perlu_bda = pytest.mark.skipif(not (REKAMAN_BDA.exists() and MODEL_SIDIK_SUARA.exists()),
                               reason="rekaman uji 1c atau model sidik suara tidak ada")


def vektor(*arah, derau=0.05, seed=0):
    rng = np.random.default_rng(seed)
    hasil = []
    for a in arah:
        v = np.zeros(8)
        v[a] = 1.0
        v += rng.normal(0, derau, 8)
        hasil.append(v / np.linalg.norm(v))
    return hasil


def test_kelompokkan_dua_suara_jelas():
    assert kelompokkan(vektor(0, 0, 1, 0, 1, 1)) == [0, 0, 1, 0, 1, 1]


def test_kelompokkan_nomor_menurut_kemunculan_pertama():
    assert kelompokkan(vektor(3, 3, 5)) == [0, 0, 1]


def test_kelompokkan_jumlah_dipaksa():
    """Tiga suara tetapi diminta dua kelompok: dua yang paling mirip harus bergabung."""
    sidik = vektor(0, 1, 2)
    sidik[2] = (sidik[1] * 0.9 + sidik[2] * 0.1)
    sidik[2] /= np.linalg.norm(sidik[2])
    assert kelompokkan(sidik, jumlah=2) == [0, 1, 1]


def test_kelompokkan_satu_orang_tetap_satu():
    assert kelompokkan(vektor(4, 4, 4, 4)) == [0, 0, 0, 0]


def test_kelompokkan_kosong():
    assert kelompokkan([]) == []


def test_siluet_satu_kelompok_tidak_gagal():
    # Rapat 77 menit (25-10-2026): calon pemisahan melebur jadi satu kelompok dan siluet berhenti dengan galat
    S = np.eye(3)
    assert _siluet(S, [0, 0, 0]) == -1.0
    assert _siluet(S, [0, 1, 1]) > -1.0


def benar_sampai_tukar_label(label, harapan):
    """Persentase label benar; nomor pembicara boleh tertukar (Pembicara 1 bisa siapa saja)."""
    nama = sorted(set(label))
    terbaik = 0
    for a in nama:
        peta = {a: "Y", **{b: "R" for b in nama if b != a}}
        terbaik = max(terbaik, sum(peta[l] == h for l, h in zip(label, harapan)))
    return terbaik / len(harapan)


def segmen_bda(sumber="mikrofon"):
    return [Segmen(m, s, sumber, "Rangga", f"kalimat {i}") for i, (m, s, _) in enumerate(KALIMAT_BDA)]


@perlu_bda
@pytest.mark.parametrize("jumlah", [2, -1])
def test_rekaman_bda_terpisah_benar(jumlah):
    label = PemisahPembicara().label_jalur(REKAMAN_BDA, segmen_bda(), jumlah)
    assert benar_sampai_tukar_label(label, [h for _, _, h in KALIMAT_BDA]) == 1.0
    assert len(set(label)) == 2
    assert label[0] == "Pembicara 1", "pembicara pertama yang bicara diberi nomor 1"


@perlu_bda
def test_kalimat_pendek_tetap_dapat_label():
    segmen = segmen_bda()
    segmen.insert(3, Segmen(15.3, 15.9, "mikrofon", "Rangga", "Ya."))  # 0,6 detik, suara rekan
    label = PemisahPembicara().label_jalur(REKAMAN_BDA, segmen, 2)
    assert all(l.startswith("Pembicara ") for l in label)
    assert label[3] == label[2], "kalimat pendek rekan harus ikut kelompok rekan"


REKAMAN_SATU_ORANG = lokasi.AKAR / "rekaman" / "uji" / "Uji-Mikrofon-23-10-2026_133240.wav"
KALIMAT_SATU_ORANG = [(2, 9), (9, 18), (18, 23), (23, 28), (28, 30), (30, 34), (34, 36)]


@pytest.mark.skipif(not (REKAMAN_SATU_ORANG.exists() and MODEL_SIDIK_SUARA.exists()),
                    reason="rekaman uji 1b atau model sidik suara tidak ada")
def test_satu_orang_tidak_dipecah_saat_ditebak():
    """Uji 24-10-2026: pemusatan sidik suara sempat memecah rekaman satu orang menjadi 3 pembicara."""
    segmen = [Segmen(m, s, "mikrofon", "Rangga", "") for m, s in KALIMAT_SATU_ORANG]
    assert set(PemisahPembicara().label_jalur(REKAMAN_SATU_ORANG, segmen, -1)) == {"Pembicara 1"}


def test_kelompok_sangat_kecil_tidak_memakan_kursi():
    """Uji 24-10-2026 (Zoom, 4 orang): dua dari empat kursi terbuang untuk potongan 1 sampai 2 detik."""
    sidik = vektor(0, 0, 0, 1, 1, 1, 2, 2, 2, 7, seed=3)
    durasi = [10] * 9 + [0.5]  # sidik ke-10 aneh tetapi sangat pendek
    nomor = kelompokkan(sidik, jumlah=3, durasi=durasi)
    assert nomor[:9] == [0, 0, 0, 1, 1, 1, 2, 2, 2]
    assert nomor[9] in (0, 1, 2)


FOLDER_FATHOM = lokasi.AKAR / "rekaman" / "FATHOM"


@pytest.mark.skipif(not (FOLDER_FATHOM / "potongan-10-menit.segmen.json").exists(),
                    reason="rekaman Fathom uji 3d hanya ada di laptop Rangga")
def test_rapat_zoom_fathom_minimal_75_persen():
    """Rapat Zoom 4 orang, kunci jawaban dari nama pembicara Fathom. Sebelum perbaikan: 62%."""
    import json
    import sys

    sys.path.insert(0, str(lokasi.AKAR / "uji"))
    from uji_fathom import baca_fathom, ketepatan, nama_terbanyak

    fathom = [g for g in baca_fathom(FOLDER_FATHOM / "transcript.txt") if g[0] < 600]
    segmen = [Segmen(**s) for s in json.loads((FOLDER_FATHOM / "potongan-10-menit.segmen.json").read_text("utf-8"))]
    label = PemisahPembicara().label_jalur(FOLDER_FATHOM / "potongan-10-menit.wav", segmen, 4)
    asli = [nama_terbanyak(s.mulai, s.selesai, fathom) for s in segmen]
    satu_ke_satu, _ = ketepatan(label, asli, [s.selesai - s.mulai for s in segmen])
    assert satu_ke_satu >= 0.75


@pytest.fixture
def rapat_bda(tmp_path):
    simpan = Penyimpanan(tmp_path / "notula.db", tmp_path / "rekaman")
    rapat = simpan.buat_rapat("Persiapan PRK")
    shutil.copy(REKAMAN_BDA, rapat.folder / NAMA_MIKROFON)
    shutil.copy(REKAMAN_BDA, rapat.folder / NAMA_SISTEM)
    yield simpan, rapat
    simpan.tutup()


@perlu_bda
def test_rapat_tatap_muka_memisah_jalur_mikrofon(rapat_bda):
    simpan, rapat = rapat_bda
    simpan.simpan_segmen(rapat.id, segmen_bda("mikrofon") + [Segmen(60, 62, "sistem", "Peserta online", "x")])
    hasil = PemisahPembicara().pisahkan_rapat(simpan, rapat.id, JENIS_TATAP_MUKA, jumlah=2)
    mik = [s.pembicara for s in hasil if s.sumber == "mikrofon"]
    assert benar_sampai_tukar_label(mik, [h for _, _, h in KALIMAT_BDA]) == 1.0
    assert [s.pembicara for s in hasil if s.sumber == "sistem"] == ["Peserta online"]
    assert [s.pembicara for s in simpan.ambil_segmen(rapat.id)] == [s.pembicara for s in hasil]


@perlu_bda
def test_rapat_online_hanya_memisah_jalur_sistem(rapat_bda):
    simpan, rapat = rapat_bda
    simpan.simpan_segmen(rapat.id, segmen_bda("sistem") + [Segmen(60, 62, "mikrofon", "Rangga", "x")])
    hasil = PemisahPembicara().pisahkan_rapat(simpan, rapat.id, JENIS_ONLINE, jumlah=2)
    assert [s.pembicara for s in hasil if s.sumber == "mikrofon"] == ["Pengguna 1"]
    assert {s.pembicara for s in hasil if s.sumber == "sistem"} == {"Pembicara 1", "Pembicara 2"}


@perlu_bda
def test_rapat_campuran_nomor_berlanjut_antar_jalur(rapat_bda):
    simpan, rapat = rapat_bda
    simpan.simpan_segmen(rapat.id, segmen_bda("mikrofon") + segmen_bda("sistem"))
    hasil = PemisahPembicara().pisahkan_rapat(simpan, rapat.id, JENIS_CAMPURAN)
    mik = {s.pembicara for s in hasil if s.sumber == "mikrofon"}
    sis = {s.pembicara for s in hasil if s.sumber == "sistem"}
    assert mik == {"Pembicara 1", "Pembicara 2"} and sis == {"Pembicara 3", "Pembicara 4"}


@perlu_bda
def test_pisah_ulang_dengan_jenis_lain_mengembalikan_label_bawaan(rapat_bda):
    simpan, rapat = rapat_bda
    simpan.simpan_segmen(rapat.id, segmen_bda("mikrofon"))
    pemisah = PemisahPembicara()
    pemisah.pisahkan_rapat(simpan, rapat.id, JENIS_TATAP_MUKA, jumlah=2)
    hasil = pemisah.pisahkan_rapat(simpan, rapat.id, JENIS_ONLINE)
    assert {s.pembicara for s in hasil} == {"Pengguna 1"}
