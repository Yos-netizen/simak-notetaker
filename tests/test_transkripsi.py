import shutil
import wave

import pytest

from notula import lokasi
from notula.penyimpanan import Penyimpanan, Segmen
from notula.perekam import NAMA_MIKROFON, NAMA_SISTEM
from notula.transkripsi import (
    LABEL_SISTEM,
    MODEL_BAWAAN,
    Dibatalkan,
    Transkriptor,
    buang_gema,
    gabung,
    jam,
    teks_berlabel,
)

ADA_MODEL = (lokasi.MODEL / f"faster-whisper-{MODEL_BAWAAN}" / "model.bin").exists()
CONTOH_EN = lokasi.MODEL / "diarization" / "contoh-dua-pembicara-en.wav"
perlu_model = pytest.mark.skipif(not (ADA_MODEL and CONTOH_EN.exists()), reason="model Whisper atau audio contoh belum ada")


def seg(mulai, selesai, sumber, teks):
    return Segmen(mulai, selesai, sumber, "Rangga" if sumber == "mikrofon" else LABEL_SISTEM, teks)


@pytest.mark.parametrize("detik, harapan", [(0, "00:00"), (65.9, "01:05"), (3600, "01:00:00"), (3725, "01:02:05")])
def test_format_jam(detik, harapan):
    assert jam(detik) == harapan


def test_gabung_urut_menurut_waktu():
    mik = [seg(0, 2, "mikrofon", "Selamat siang."), seg(10, 12, "mikrofon", "Baik.")]
    sis = [seg(4, 8, "sistem", "Undangan sudah dikirim.")]
    assert [s.teks for s in gabung(mik, sis)] == ["Selamat siang.", "Undangan sudah dikirim.", "Baik."]


def test_gema_speaker_dibuang_dari_jalur_mikrofon():
    sis = [seg(4.0, 8.0, "sistem", "Undangan untuk gereja dan mitra sudah dikirim minggu lalu.")]
    mik = [
        seg(4.2, 8.1, "mikrofon", "undangan untuk gereja dan mitra sudah dikirim"),  # gema dari speaker
        seg(9.0, 11.0, "mikrofon", "Bagus, terima kasih."),  # ucapan Rangga sendiri
    ]
    assert [s.teks for s in buang_gema(mik, sis)] == ["Bagus, terima kasih."]


def test_ucapan_bersamaan_yang_berbeda_tidak_dibuang():
    """Rangga menyela peserta: waktunya bertumpuk, tetapi isinya beda, jadi harus tetap ada."""
    sis = [seg(4.0, 8.0, "sistem", "Undangan untuk gereja dan mitra sudah dikirim minggu lalu.")]
    mik = [seg(6.0, 7.0, "mikrofon", "Berapa yang konfirmasi?")]
    assert buang_gema(mik, sis) == mik


def test_teks_berlabel_untuk_paket_notulen():
    teks = teks_berlabel([seg(1.4, 6.4, "mikrofon", "Selamat siang."), seg(71, 75, "sistem", "Siap.")])
    assert teks == "[00:01] Rangga: Selamat siang.\n[01:11] Peserta online: Siap.\n"


class ModelPalsu:
    """Mencatat pengaturan yang dikirim ke Whisper, tanpa mentranskrip sungguhan."""

    def __init__(self):
        self.opsi = None

    def transcribe(self, path, **opsi):
        self.opsi = opsi

        class Info:
            duration = 1.0

        return iter([]), Info()


def transkriptor_palsu(**kwargs):
    t = Transkriptor(**kwargs)
    t._model = ModelPalsu()
    return t


def test_kata_petunjuk_diambil_dari_glosarium():
    t = transkriptor_palsu()
    t.transkrip_jalur("x.wav", "mikrofon", "Rangga")
    assert "Golf YKN" in t._model.opsi["hotwords"]
    assert "Marlina Lina" in t._model.opsi["hotwords"], "tanda kurung dibuang dari petunjuk"


def test_kata_petunjuk_bisa_dimatikan():
    t = transkriptor_palsu(petunjuk="")
    t.transkrip_jalur("x.wav", "mikrofon", "Rangga")
    assert t._model.opsi["hotwords"] is None


def test_bahasa_dan_penyaring_hening_tetap_dipakai():
    t = transkriptor_palsu()
    t.transkrip_jalur("x.wav", "mikrofon", "Rangga")
    assert t._model.opsi["language"] == "id" and t._model.opsi["vad_filter"] is True


def buat_rapat_contoh(tmp_path, sistem=True, mikrofon=True):
    simpan = Penyimpanan(tmp_path / "notula.db", tmp_path / "rekaman")
    rapat = simpan.buat_rapat("Uji transkripsi")
    if sistem:
        shutil.copy(CONTOH_EN, rapat.folder / NAMA_SISTEM)
    if mikrofon:
        with wave.open(str(CONTOH_EN)) as asal, wave.open(str(rapat.folder / NAMA_MIKROFON), "wb") as w:
            w.setparams(asal.getparams())
            w.writeframes(b"\x00\x00" * asal.getnframes())  # mikrofon hening
    return simpan, rapat


@perlu_model
def test_transkrip_rapat_dua_jalur(tmp_path):
    simpan, rapat = buat_rapat_contoh(tmp_path)
    kemajuan = []
    segmen = Transkriptor(bahasa="en").transkrip_rapat(simpan, rapat.id, kemajuan=kemajuan.append)

    assert segmen, "audio contoh berisi ucapan, transkrip tidak boleh kosong"
    assert all(s.pembicara == LABEL_SISTEM for s in segmen), "jalur mikrofon hening tidak boleh menghasilkan teks"
    assert [s.mulai for s in segmen] == sorted(s.mulai for s in segmen)
    assert kemajuan[-1] == 1.0 and kemajuan == sorted(kemajuan)
    assert simpan.ambil_rapat(rapat.id).status == "ditranskrip"
    assert len(simpan.ambil_segmen(rapat.id)) == len(segmen)
    simpan.tutup()


@perlu_model
def test_rapat_tanpa_file_mikrofon_tetap_bisa(tmp_path):
    simpan, rapat = buat_rapat_contoh(tmp_path, mikrofon=False)
    assert Transkriptor(bahasa="en").transkrip_rapat(simpan, rapat.id)
    simpan.tutup()


@perlu_model
def test_transkripsi_bisa_dibatalkan(tmp_path):
    simpan, rapat = buat_rapat_contoh(tmp_path, mikrofon=False)
    with pytest.raises(Dibatalkan):
        Transkriptor(bahasa="en").transkrip_rapat(simpan, rapat.id, batal=lambda: True)
    assert simpan.ambil_segmen(rapat.id) == [], "rapat yang dibatalkan tidak boleh punya transkrip setengah jadi"
    simpan.tutup()
