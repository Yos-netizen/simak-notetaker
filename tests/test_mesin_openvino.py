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

def test_paket_hanya_dianggap_ada_bila_benar_benar_bisa_dimuat(monkeypatch):
    """Kode Python paket bisa ikut terbungkus tanpa DLL-nya: berkasnya ada, tetapi dimuat gagal."""
    monkeypatch.setattr(mesin_openvino, "_paket_ada", None)
    monkeypatch.setattr(mesin_openvino.importlib.util, "find_spec", lambda nama: object())
    rusak = types.ModuleType("openvino_genai")

    def gagal_muat(nama, *a, **k):
        raise ImportError("DLL tidak ada")

    monkeypatch.setitem(sys.modules, "openvino", None)  # None di sys.modules membuat impor gagal dengan ImportError
    assert mesin_openvino.paket_terpasang() is False
    monkeypatch.setattr(mesin_openvino, "_paket_ada", None)
    monkeypatch.setitem(sys.modules, "openvino", types.ModuleType("openvino"))
    monkeypatch.setitem(sys.modules, "openvino_genai", rusak)
    assert mesin_openvino.paket_terpasang() is True
    monkeypatch.setattr(mesin_openvino, "_paket_ada", None)  # kembalikan supaya tes lain memeriksa ulang


def test_paket_tanpa_pustaka_yang_menghentikan_program_dianggap_tidak_ada(monkeypatch, tmp_path):
    """Di Simak edisi Standar kode Python OpenVINO ikut terbungkus, tetapi memuatnya memanggil sys.exit. Aplikasi tidak boleh ikut mati."""
    (tmp_path / "openvino").mkdir()
    (tmp_path / "openvino" / "__init__.py").write_text("import sys\nsys.exit('Error: Please set the OPENVINO_LIB_PATHS environment variable.')\n")
    (tmp_path / "openvino_genai").mkdir()
    (tmp_path / "openvino_genai" / "__init__.py").write_text("")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "openvino", raising=False)
    monkeypatch.delitem(sys.modules, "openvino_genai", raising=False)
    monkeypatch.setattr(mesin_openvino, "_paket_ada", None)
    try:
        assert mesin_openvino.paket_terpasang() is False
        assert mesin_openvino.perangkat_tersedia() == [] and mesin_openvino.daftar_perangkat() == []
    finally:
        monkeypatch.setattr(mesin_openvino, "_paket_ada", None)


def test_paket_tidak_ada_berarti_tidak_ada_perangkat(monkeypatch):
    monkeypatch.setattr(mesin_openvino, "paket_terpasang", lambda: False)
    assert mesin_openvino.perangkat_tersedia() == []


def test_model_terpasang_butuh_semua_berkas(tmp_path):
    assert not mesin_openvino.model_terpasang(tmp_path)
    for nama, _ in mesin_openvino.BERKAS_MODEL:
        (tmp_path / nama).write_text("x")
    assert mesin_openvino.model_terpasang(tmp_path)
    (tmp_path / "openvino_encoder_model.bin").unlink()
    assert not mesin_openvino.model_terpasang(tmp_path), "satu berkas hilang berarti belum lengkap"


def test_daftar_unduhan_model_memakai_versi_tetap_dan_host_yang_diizinkan(tmp_path, monkeypatch):
    from notula import lokasi, unduh

    monkeypatch.setattr(lokasi, "MODEL", tmp_path / "models")  # tes tidak boleh bergantung pada model yang ada di laptop pengembang

    daftar = unduh.daftar_berkas_openvino()
    assert len(daftar) == len(mesin_openvino.BERKAS_MODEL)
    assert all(mesin_openvino.REVISI_MODEL in b["url"] and unduh.host_boleh(b["url"]) for b in daftar), "versi dikunci, host dibatasi"
    assert all(str(b["tujuan"]).startswith(str(lokasi.MODEL / mesin_openvino.FOLDER_MODEL_BAWAAN)) for b in daftar)
    assert round(sum(b["perkiraan_mb"] for b in daftar)) == mesin_openvino.UKURAN_MODEL_MB == 828
    assert unduh.keadaan(daftar)["alamat"] == ["huggingface.co"]


def test_pengunduh_memakai_fungsi_daftar_sendiri():
    from notula import unduh

    dipanggil = []
    pengunduh = unduh.Pengunduh(daftar=lambda: dipanggil.append(1) or [])
    assert pengunduh.mulai()
    pengunduh.tunggu(5)
    assert dipanggil == [1] and pengunduh.status()["selesai"] is True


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


def test_otomatis_memakai_gpu_bila_siap(monkeypatch):
    t = buat_transkriptor(monkeypatch, "otomatis", mesin=MesinSukses)
    hasil = t.transkrip_jalur("a.wav", "mikrofon", "Rangga")
    assert [s.teks for s in hasil] == ["Dari GPU."] and t.mesin_aktif == "openvino-gpu"


def test_otomatis_diam_diam_memakai_cpu_bila_belum_siap(monkeypatch):
    t = buat_transkriptor(monkeypatch, "otomatis", mesin=MesinSukses, siap=False)
    hasil = t.transkrip_jalur("a.wav", "mikrofon", "Rangga")
    assert [s.teks for s in hasil] == ["Dari CPU."] and t.catatan_mesin == "", "otomatis tidak perlu minta maaf"


# Perintah di jembatan untuk halaman Pengaturan

@pytest.fixture
def jembatan_mesin(tmp_path, monkeypatch):
    from notula import lokasi
    from notula.jembatan import Jembatan

    monkeypatch.setattr(lokasi, "MODEL", tmp_path / "models")
    j = Jembatan(tmp_path / "uji.db", tmp_path / "rekaman")

    def atur(paket=True, model=True, perangkat=("CPU", "GPU")):
        monkeypatch.setattr(mesin_openvino, "paket_terpasang", lambda: paket)
        monkeypatch.setattr(mesin_openvino, "model_terpasang", lambda folder: model)
        monkeypatch.setattr(mesin_openvino, "daftar_perangkat",
                            lambda: [{"kode": k, "nama": f"Perangkat {k}"} for k in perangkat] if paket else [])
        j._perangkat_mesin = None
        return j
    return atur


def test_info_mesin_bawaan_cpu_dan_menyebut_kesiapan(jembatan_mesin):
    j = jembatan_mesin()
    info = j.info_mesin()
    assert info["pilihan"] == "cpu" and info["siap_gpu"] is True and info["model_mb"] == 828
    assert [p["kode"] for p in info["perangkat"]] == ["CPU", "GPU"] and info["alamat"] == "huggingface.co"
    assert info["unduhan"]["aktif"] is False
    import json
    json.dumps(info)


def test_pilih_mesin_menyimpan_pilihan_yang_sah(jembatan_mesin):
    j = jembatan_mesin()
    assert j.pilih_mesin("otomatis")["pilihan"] == "otomatis"
    assert pengaturan.baca()["mesin_transkrip"] == "otomatis"
    assert j.pilih_mesin("openvino-gpu")["pilihan"] == "openvino-gpu"
    assert j.pilih_mesin("cpu")["pilihan"] == "cpu"


def test_pilih_gpu_ditolak_dengan_alasan_yang_jelas(jembatan_mesin):
    assert "belum terpasang" in jembatan_mesin(paket=False).pilih_mesin("openvino-gpu")["pesan"]
    assert "GPU" in jembatan_mesin(perangkat=("CPU",)).pilih_mesin("openvino-gpu")["pesan"]
    assert "Unduh" in jembatan_mesin(model=False).pilih_mesin("openvino-gpu")["pesan"]
    assert pengaturan.baca().get("mesin_transkrip", "cpu") == "cpu", "pilihan yang ditolak tidak tersimpan"


def test_pilihan_tak_dikenal_ditolak_di_semua_jalur(jembatan_mesin):
    j = jembatan_mesin()
    assert j.pilih_mesin("mesin-ajaib")["ok"] is False
    assert j.simpan_pengaturan({"mesin_transkrip": "mesin-ajaib"})["ok"] is False
    assert j.simpan_pengaturan({"mesin_transkrip": "otomatis"})["ok"] is True


def test_unduh_mesin_tidak_jalan_sendiri(jembatan_mesin):
    j = jembatan_mesin(model=False)
    assert j.info_mesin()["unduhan"]["aktif"] is False, "tidak ada unduhan sebelum pemakai menekan tombol"


# Uji kecepatan mesin

def test_persen_beda_menghitung_selisih_kata():
    from notula import banding_mesin

    assert banding_mesin.persen_beda("selamat siang semua", "selamat siang semua") == 0.0
    assert banding_mesin.persen_beda("selamat siang semua", "selamat malam semua") == 33.3
    assert banding_mesin.persen_beda("", "apa saja") is None
    assert banding_mesin.persen_beda("Selamat, siang!", "[00:01] selamat siang") == 0.0, "tanda baca, huruf besar, dan penanda waktu tidak dihitung"


def test_bandingkan_memberi_angka_dan_beda_tanpa_teks():
    from notula import banding_mesin

    class TranskriptorPalsu:
        model = object()

        def transkrip_cpu(self, wav, sumber, pembicara):
            return [HasilSegmen(0, 1, "selamat siang semua")]

    class CepatPalsu:
        def _muat(self):
            pass

        def transkrip(self, wav):
            return [HasilSegmen(0, 1, "selamat malam semua")]

    tahap = []
    hasil = banding_mesin.bandingkan(TranskriptorPalsu(), CepatPalsu(), "a.wav", 45.0, tahap.append)
    assert [h["mesin"] for h in hasil] == ["cpu", "openvino-gpu"] and hasil[0]["beda"] is None and hasil[1]["beda"] == 33.3
    assert all({"muat", "proses", "kali", "nama"} <= set(h) for h in hasil)
    assert tahap == ["Menguji Standar (CPU)", "Menguji Cepat (GPU Intel)"]
    assert "selamat" not in str(hasil), "teks transkrip tidak ikut dilaporkan"


def test_bandingkan_tanpa_mesin_cepat_hanya_standar():
    from notula import banding_mesin

    class TranskriptorPalsu:
        model = object()

        def transkrip_cpu(self, wav, sumber, pembicara):
            return []

    assert [h["mesin"] for h in banding_mesin.bandingkan(TranskriptorPalsu(), None, "a.wav", 10.0)] == ["cpu"]


def test_uji_mesin_tanpa_rekaman_ditolak_dengan_pesan(jembatan_mesin):
    j = jembatan_mesin()
    hasil = j.mulai_uji_mesin()
    assert hasil["ok"] is False and "Belum ada rekaman" in hasil["pesan"]
    assert j.info_mesin()["uji"]["aktif"] is False


def test_uji_mesin_berjalan_di_latar_dan_melaporkan_angka(jembatan_mesin, monkeypatch, tmp_path):
    import time
    from notula import banding_mesin
    from notula.penyimpanan import Penyimpanan

    j = jembatan_mesin(model=False)  # hanya Standar yang bisa diuji
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    rapat = simpan.buat_rapat("Rapat uji")
    (rapat.folder / "sistem.wav").write_bytes(b"RIFF")
    simpan.tutup()
    monkeypatch.setattr(banding_mesin, "siapkan_contoh", lambda path, tujuan, detik=45.0: 30.0)
    monkeypatch.setattr(banding_mesin, "bandingkan",
                        lambda t, m, wav, durasi, tahap=None: [{"mesin": "cpu", "nama": "Standar (CPU)", "muat": 1.0, "proses": 5.0, "kali": 6.0, "beda": None}])
    assert j.mulai_uji_mesin() == {"ok": True}
    for _ in range(100):
        if not j.info_mesin()["uji"]["aktif"]:
            break
        time.sleep(0.05)
    uji = j.info_mesin()["uji"]
    assert uji["aktif"] is False and uji["galat"] == "" and uji["durasi"] == 30.0 and uji["hasil"][0]["kali"] == 6.0


def test_uji_mesin_gagal_dilaporkan_bukan_dilempar(jembatan_mesin, monkeypatch):
    import time
    from notula import banding_mesin
    from notula.penyimpanan import Penyimpanan

    j = jembatan_mesin()
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    rapat = simpan.buat_rapat("Rapat uji")
    (rapat.folder / "mikrofon.wav").write_bytes(b"RIFF")
    simpan.tutup()

    def rusak(path, tujuan, detik=45.0):
        raise RuntimeError("audio rusak")

    monkeypatch.setattr(banding_mesin, "siapkan_contoh", rusak)
    assert j.mulai_uji_mesin()["ok"] is True
    for _ in range(100):
        if not j.info_mesin()["uji"]["aktif"]:
            break
        time.sleep(0.05)
    assert "gagal" in j.info_mesin()["uji"]["galat"] and "RuntimeError" in j.info_mesin()["uji"]["galat"]
