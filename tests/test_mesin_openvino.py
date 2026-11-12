"""Tes mesin transkrip OpenVINO tanpa perangkat dan tanpa paket aslinya: semua bagian yang berat memakai tiruan."""

import sys
import types

import numpy as np
import pytest

from notula import mesin_openvino, pengaturan
from notula.mesin_openvino import HasilSegmen, MesinOpenVINO, kelompokkan_ucapan
from notula.transkripsi import Dibatalkan, Transkriptor


# Pengelompokan ucapan

def test_ucapan_berdekatan_digabung_selama_tidak_melewati_batas():
    hasil = kelompokkan_ucapan([(1.0, 5.0), (6.0, 10.0), (11.0, 15.0)], bantal=0.0)
    assert hasil == [(1.0, 15.0)]


def test_ucapan_berjauhan_dipisah():
    hasil = kelompokkan_ucapan([(1.0, 5.0), (20.0, 25.0)], bantal=0.0)
    assert hasil == [(1.0, 5.0), (20.0, 25.0)]


def test_kelompok_dibatasi_agar_muat_jendela_whisper():
    potongan = [(i * 10.0, i * 10.0 + 9.0) for i in range(6)]  # enam ucapan 9 dtk dengan jeda 1 dtk: total 59 dtk
    hasil = kelompokkan_ucapan(potongan, batas=28.0, bantal=0.0)
    assert all(b - a <= 28.0 for a, b in hasil) and len(hasil) >= 3
    assert hasil[0][0] == 0.0 and hasil[-1][1] == 59.0, "tidak ada bagian ucapan yang tertinggal"


def test_ucapan_tunggal_yang_terlalu_panjang_dibelah():
    hasil = kelompokkan_ucapan([(0.0, 70.0)], batas=28.0, bantal=0.0)
    assert hasil == [(0.0, 28.0), (28.0, 56.0), (56.0, 70.0)]


def test_bantal_ditambah_tetapi_tidak_keluar_dari_rekaman():
    hasil = kelompokkan_ucapan([(0.1, 2.0), (9.9, 10.0)], bantal=0.2, total=10.0)
    assert hasil == [pytest.approx((0.0, 2.2)), pytest.approx((9.7, 10.0))]


def test_tanpa_ucapan_tidak_ada_kelompok():
    assert kelompokkan_ucapan([]) == []


# Mesin dengan paket tiruan

class PipaPalsu:
    dibuat = []

    def __init__(self, folder, perangkat):
        self.folder, self.perangkat, self.panggilan = folder, perangkat, []
        PipaPalsu.dibuat.append(self)

    def generate(self, sampel, **opsi):
        self.panggilan.append((len(sampel), opsi))
        # Satu potongan berisi dua kalimat, waktunya relatif terhadap potongan
        hasil = types.SimpleNamespace()
        hasil.chunks = [types.SimpleNamespace(start_ts=0.0, end_ts=2.0, text=" Selamat siang. "),
                        types.SimpleNamespace(start_ts=2.5, end_ts=4.0, text=" "), types.SimpleNamespace(start_ts=4.5, end_ts=6.0, text="Baik.")]
        return hasil


@pytest.fixture
def paket_palsu(monkeypatch):
    PipaPalsu.dibuat = []
    modul = types.ModuleType("openvino_genai")
    modul.WhisperPipeline = PipaPalsu
    monkeypatch.setitem(sys.modules, "openvino_genai", modul)
    monkeypatch.setattr("faster_whisper.audio.decode_audio", lambda path, sampling_rate: np.zeros(100 * 16000, dtype=np.float32))
    monkeypatch.setattr(mesin_openvino, "potong_ucapan", lambda audio: [(1.0, 8.0), (50.0, 56.0)])
    return PipaPalsu


def test_waktu_segmen_digeser_ke_waktu_rekaman_dan_kalimat_kosong_dibuang(paket_palsu):
    mesin = MesinOpenVINO("model", "GPU")
    hasil = mesin.transkrip("a.wav")
    # Potongan 1 mulai di 0,8 (1,0 dikurangi bantal 0,2); potongan 2 mulai di 49,8
    assert [(round(s.mulai, 1), s.teks) for s in hasil] == [(0.8, "Selamat siang."), (5.3, "Baik."), (49.8, "Selamat siang."), (54.3, "Baik.")]
    assert all(isinstance(s, HasilSegmen) for s in hasil)
    assert hasil[-1].selesai == pytest.approx(55.8)


def test_hanya_potongan_ucapan_yang_dikirim_ke_mesin(paket_palsu):
    MesinOpenVINO("model", "GPU").transkrip("a.wav")
    pipa = paket_palsu.dibuat[0]
    assert len(pipa.panggilan) == 2
    total_dikirim = sum(n for n, _ in pipa.panggilan) / 16000
    assert total_dikirim < 14.0, "100 detik rekaman, tetapi hanya sekitar 14 detik ucapan yang dikerjakan"


def test_opsi_whisper_beam_satu_bahasa_indonesia_dan_waktu(paket_palsu):
    MesinOpenVINO("model", "GPU", bahasa="id").transkrip("a.wav", petunjuk="Dania, Rangga")
    opsi = paket_palsu.dibuat[0].panggilan[0][1]
    assert opsi["num_beams"] == 1 and opsi["language"] == "<|id|>" and opsi["return_timestamps"] is True
    assert opsi["hotwords"] == "Dania, Rangga"


def test_tanpa_petunjuk_opsi_hotwords_tidak_dikirim(paket_palsu):
    MesinOpenVINO("model", "GPU").transkrip("a.wav")
    assert "hotwords" not in paket_palsu.dibuat[0].panggilan[0][1]


def test_pipa_dimuat_sekali_dan_di_perangkat_yang_diminta(paket_palsu):
    mesin = MesinOpenVINO("model", "NPU")
    mesin.transkrip("a.wav")
    mesin.transkrip("b.wav")
    assert len(paket_palsu.dibuat) == 1 and paket_palsu.dibuat[0].perangkat == "NPU"


def test_kemajuan_naik_sampai_satu_dan_pembatalan_dihormati(paket_palsu):
    laporan = []
    MesinOpenVINO("model", "GPU").transkrip("a.wav", kemajuan=laporan.append)
    assert laporan[0] == 0.5 and laporan[-1] == 1.0
    with pytest.raises(Dibatalkan):
        MesinOpenVINO("model", "GPU").transkrip("a.wav", batal=lambda: True)


def test_rekaman_tanpa_ucapan_menghasilkan_daftar_kosong(paket_palsu, monkeypatch):
    monkeypatch.setattr(mesin_openvino, "potong_ucapan", lambda audio: [])
    assert MesinOpenVINO("model", "GPU").transkrip("a.wav") == []


# Deteksi

def test_paket_tidak_ada_berarti_tidak_ada_perangkat(monkeypatch):
    monkeypatch.setattr(mesin_openvino, "paket_terpasang", lambda: False)
    assert mesin_openvino.perangkat_tersedia() == []


def test_model_terpasang_butuh_encoder_dan_decoder(tmp_path):
    assert not mesin_openvino.model_terpasang(tmp_path)
    (tmp_path / "openvino_encoder_model.xml").write_text("x")
    assert not mesin_openvino.model_terpasang(tmp_path)
    (tmp_path / "openvino_decoder_model.xml").write_text("x")
    assert mesin_openvino.model_terpasang(tmp_path)


# Pemilihan mesin di Transkriptor

class SegmenPalsu:
    def __init__(self, mulai, selesai, teks):
        self.start, self.end, self.text = mulai, selesai, teks
        self.no_speech_prob, self.avg_logprob = 0.0, 0.0


class ModelCpuPalsu:
    """Pengganti faster-whisper: dipakai untuk memastikan jalur CPU dipakai atau tidak."""

    def __init__(self):
        self.dipanggil = 0

    def transcribe(self, path, **opsi):
        self.dipanggil += 1
        return iter([SegmenPalsu(0.0, 2.0, "Dari CPU.")]), types.SimpleNamespace(duration=2.0)


def buat_transkriptor(monkeypatch, pilihan, mesin=None, siap=True):
    monkeypatch.setattr(pengaturan, "baca", lambda path=None: {"mesin_transkrip": pilihan} if pilihan else {})
    monkeypatch.setattr(mesin_openvino, "paket_terpasang", lambda: siap)
    monkeypatch.setattr(mesin_openvino, "model_terpasang", lambda folder: siap)
    monkeypatch.setattr(mesin_openvino, "perangkat_tersedia", lambda: ["CPU", "GPU"])
    if mesin is not None:
        monkeypatch.setattr(mesin_openvino, "MesinOpenVINO", lambda folder, perangkat, bahasa: mesin(perangkat))
    t = Transkriptor(petunjuk="")
    t._model = ModelCpuPalsu()
    return t


class MesinSukses:
    def __init__(self, perangkat):
        self.perangkat = perangkat

    def transkrip(self, path, petunjuk=None, kemajuan=None, batal=None):
        return [HasilSegmen(1.0, 3.0, "Dari GPU.")]


class MesinGagal(MesinSukses):
    def transkrip(self, path, petunjuk=None, kemajuan=None, batal=None):
        raise RuntimeError("perangkat hilang")


def test_bawaan_tetap_cpu_dan_mesin_cepat_tidak_disentuh(monkeypatch):
    t = buat_transkriptor(monkeypatch, pilihan=None, mesin=MesinGagal)
    hasil = t.transkrip_jalur("a.wav", "mikrofon", "Rangga")
    assert [s.teks for s in hasil] == ["Dari CPU."] and t.mesin_aktif == "cpu" and t.catatan_mesin == ""


def test_pilihan_gpu_memakai_mesin_cepat_dan_memberi_label_jalur(monkeypatch):
    t = buat_transkriptor(monkeypatch, "openvino-gpu", mesin=MesinSukses)
    hasil = t.transkrip_jalur("a.wav", "sistem", "Peserta online")
    assert [(s.mulai, s.selesai, s.sumber, s.pembicara, s.teks) for s in hasil] == [(1.0, 3.0, "sistem", "Peserta online", "Dari GPU.")]
    assert t.mesin_aktif == "openvino-gpu" and t._model.dipanggil == 0, "CPU tidak ikut bekerja"


def test_mesin_cepat_gagal_jatuh_ke_cpu_dengan_pesan(monkeypatch):
    t = buat_transkriptor(monkeypatch, "openvino-gpu", mesin=MesinGagal)
    hasil = t.transkrip_jalur("a.wav", "mikrofon", "Rangga")
    assert [s.teks for s in hasil] == ["Dari CPU."] and t.mesin_aktif == "cpu"
    assert "gagal" in t.catatan_mesin and "RuntimeError" in t.catatan_mesin


def test_mesin_cepat_belum_siap_jatuh_ke_cpu_dengan_pesan(monkeypatch):
    t = buat_transkriptor(monkeypatch, "openvino-gpu", mesin=MesinSukses, siap=False)
    hasil = t.transkrip_jalur("a.wav", "mikrofon", "Rangga")
    assert [s.teks for s in hasil] == ["Dari CPU."] and "belum siap" in t.catatan_mesin


def test_perangkat_yang_tidak_ada_jatuh_ke_cpu(monkeypatch):
    t = buat_transkriptor(monkeypatch, "openvino-gpu", mesin=MesinSukses)
    monkeypatch.setattr(mesin_openvino, "perangkat_tersedia", lambda: ["CPU"])  # tanpa GPU
    t._perangkat_ov = None
    assert [s.teks for s in t.transkrip_jalur("a.wav", "mikrofon", "Rangga")] == ["Dari CPU."]


def test_pembatalan_tidak_dianggap_kegagalan_mesin(monkeypatch):
    class MesinDibatalkan(MesinSukses):
        def transkrip(self, *a, **k):
            raise Dibatalkan()

    t = buat_transkriptor(monkeypatch, "openvino-gpu", mesin=MesinDibatalkan)
    with pytest.raises(Dibatalkan):
        t.transkrip_jalur("a.wav", "mikrofon", "Rangga")
    assert t._model.dipanggil == 0, "batal berarti berhenti, bukan mencoba CPU"


def test_pilihan_asal_diabaikan_dan_cpu_dipakai(monkeypatch):
    t = buat_transkriptor(monkeypatch, "mesin-ajaib", mesin=MesinGagal)
    assert [s.teks for s in t.transkrip_jalur("a.wav", "mikrofon", "Rangga")] == ["Dari CPU."]
