"""Tes merekam lewat jembatan tampilan web (Tahap 5d), memakai perekam palsu."""

import json
import wave
from datetime import datetime

import pytest

from notula import pengaturan
from notula.jembatan import Jembatan
from notula.penyimpanan import STATUS_DIREKAM, STATUS_MEREKAM, Penyimpanan


def tulis_wav(path, detik, laju=16000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(laju)
        w.writeframes(b"\x00\x00" * int(detik * laju))


class PerekamPalsu:
    """Perekam yang waktunya diatur tes lewat `detik_berjalan`."""

    def __init__(self, gagal=None, tanpa_ucapan=False):
        self.t0 = None
        self.detik_berjalan = 0.0
        self.gagal = gagal
        self.tanpa_ucapan = tanpa_ucapan
        self.folder = None

    @property
    def merekam(self):
        return self.t0 is not None

    def mulai(self, folder, indeks=None):
        if self.gagal:
            # Seperti perekam asli: file sudah dibuka (hanya kepala WAV) sebelum perangkat gagal
            with wave.open(str(folder / "mikrofon.wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
            raise RuntimeError(self.gagal)
        self.folder, self.indeks = folder, indeks
        tulis_wav(folder / "mikrofon.wav", 1)
        tulis_wav(folder / "sistem.wav", 1)
        self.t0 = 1.0

    def berhenti(self):
        self.t0 = None
        return self.detik_berjalan

    dijeda = False

    def jeda(self):
        self.dijeda = True

    def lanjut(self):
        self.dijeda = False

    def level(self, nama):
        return 0.4 if nama == "mikrofon" else 1.7

    def mikrofon_tanpa_ucapan(self):
        return self.tanpa_ucapan


class AntreanPalsu:
    def __init__(self):
        self.ditambah = []

    def tambah(self, rapat_id, jenis="", dari="transkrip"):
        self.ditambah.append((rapat_id, jenis))


@pytest.fixture
def siapkan(tmp_path):
    def buat(perekam=None, antrean=None, mikrofon=((3, "Microphone Array"), (7, "Headset USB"))):
        perekam = perekam or PerekamPalsu()
        antrean = antrean if antrean is not None else AntreanPalsu()
        j = Jembatan(tmp_path / "uji.db", tmp_path / "rekaman", antrean=antrean, perekam=perekam,
                     daftar_mikrofon=lambda: list(mikrofon))
        mini = []
        j._buka_mini, j._tutup_mini = (lambda: mini.append("buka")), (lambda: mini.append("tutup"))
        return j, perekam, antrean, mini
    return buat


def test_info_rekam_untuk_kotak_persetujuan(siapkan):
    j, *_ = siapkan()
    info = j.info_rekam()
    assert info["mikrofon"] == [{"indeks": 3, "nama": "Microphone Array"}, {"indeks": 7, "nama": "Headset USB"}]
    assert info["judul_bawaan"].startswith("Rapat ") and info["bisa_rekam"] and info["jendela_mini"]
    assert info["pesan"] == ""
    json.dumps(info)


def test_rekam_tandai_catatan_lalu_stop_masuk_antrean(siapkan):
    j, perekam, antrean, mini = siapkan()
    hasil = j.mulai_rekam("  Rapat   DPK ", 7, "online")
    assert hasil["ok"] and perekam.indeks == 7
    rid = hasil["rapat_id"]
    assert j.sedang_merekam() and j.mulai_rekam("Lain")["ok"] is False, "tidak bisa mulai dua kali"
    perekam.detik_berjalan = 10.4
    assert j.tandai_momen()["waktu"] == "00:10"
    perekam.detik_berjalan = 30.0
    assert j.catatan_cepat("  Dania kirim  data Jumat ")["ok"]
    assert j.catatan_cepat("   ")["ok"] is False
    perekam.detik_berjalan = 49.6
    j.tandai_momen()
    s = j.status_rekam()
    assert (s["merekam"], s["judul"], s["waktu"], s["level_mikrofon"], s["level_sistem"]) == (
        True, "Rapat DPK", "00:49", 0.4, 1.0)
    assert [(m["waktu"], m["jenis"], m["teks"]) for m in s["momen"]] == [
        ("00:10", "tanda", ""), ("00:30", "catatan", "Dania kirim data Jumat"), ("00:49", "tanda", "")]
    j.hapus_momen(s["momen"][2]["id"])
    assert j.buka_mini() is True and mini == ["buka"]
    perekam.detik_berjalan = 61.0
    stop = j.berhenti_rekam()
    assert stop == {"ok": True, "rapat_id": rid, "durasi": "01:01", "diproses": True}
    assert antrean.ditambah == [(rid, "online")], "langsung masuk antrean dengan jenis rapat"
    assert mini == ["buka", "tutup"], "jendela mini ditutup saat Stop"
    assert j.status_rekam() == {"merekam": False}
    assert j.berhenti_rekam()["ok"] is False and j.tandai_momen()["ok"] is False
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    r = simpan.ambil_rapat(rid)
    assert (r.status, r.durasi_detik, r.jenis) == (STATUS_DIREKAM, 61.0, "online")
    assert [m.detik for m in simpan.ambil_momen(rid)] == [10.4, 30.0]
    simpan.tutup()


def test_jeda_dan_lanjut_rekaman_lewat_jembatan(siapkan):
    j, perekam, antrean, _ = siapkan()
    assert j.jeda_rekam() == {"ok": False, "pesan": "Tidak sedang merekam"}, "belum merekam"
    assert j.lanjut_rekam()["ok"] is False
    rid = j.mulai_rekam("Rapat jeda")["rapat_id"]
    assert j.status_rekam()["dijeda"] is False
    assert j.jeda_rekam() == {"ok": True, "dijeda": True}
    assert j.status_rekam()["dijeda"] is True and j.sedang_merekam(), "dijeda tetap dianggap merekam"
    assert j.mulai_rekam("Lain")["ok"] is False, "tidak bisa mulai rekaman lain saat dijeda"
    assert j.lanjut_rekam() == {"ok": True, "dijeda": False}
    assert j.status_rekam()["dijeda"] is False
    json.dumps(j.status_rekam())
    j.jeda_rekam()
    perekam.detik_berjalan = 42.0
    stop = j.berhenti_rekam()  # boleh Stop langsung dari keadaan dijeda
    assert stop["ok"] and stop["durasi"] == "00:42" and antrean.ditambah == [(rid, "")]
    assert j.jeda_rekam()["ok"] is False, "sesudah Stop tidak ada yang bisa dijeda"
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    assert simpan.ambil_rapat(rid).durasi_detik == 42.0
    simpan.tutup()


def test_jeda_gagal_dilaporkan_bukan_dilempar(siapkan):
    class PerekamRusak(PerekamPalsu):
        def jeda(self):
            raise RuntimeError("perangkat hilang")

    j, *_ = siapkan(perekam=PerekamRusak())
    j.mulai_rekam("Rapat")
    hasil = j.jeda_rekam()
    assert hasil["ok"] is False and "perangkat hilang" in hasil["pesan"]


def test_tombol_kecilkan_saat_merekam_membuka_jendela_mini(siapkan):
    j, _, _, mini = siapkan()
    diminimalkan = []

    class JendelaPalsu:
        def minimize(self):
            diminimalkan.append(True)

    j._jendela = JendelaPalsu()
    assert j.kecilkan() == "taskbar" and diminimalkan == [True] and mini == [], "tidak merekam: ke taskbar biasa"
    j.mulai_rekam("Rapat")
    assert j.kecilkan() == "mini" and mini == ["buka"], "merekam: berganti jendela mini"
    ciut = []
    j._ciutkan_mini, j._lebarkan_mini = (lambda: ciut.append("pil")), (lambda: ciut.append("mini"))
    j.ciutkan_mini()
    j.lebarkan_mini()
    assert ciut == ["pil", "mini"]
    pengaturan.simpan({"jendela_mini": False})
    assert j.kecilkan() == "taskbar", "jendela mini dimatikan di Pengaturan"


def test_proses_otomatis_dimatikan_tidak_masuk_antrean(siapkan):
    pengaturan.simpan({"proses_otomatis": False})
    j, perekam, antrean, _ = siapkan()
    j.mulai_rekam("Rapat")
    assert j.berhenti_rekam()["diproses"] is False and antrean.ditambah == []


def test_mikrofon_gagal_tidak_meninggalkan_rapat_kosong(siapkan):
    j, *_ = siapkan(perekam=PerekamPalsu(gagal="Mikrofon tidak ditemukan"))
    hasil = j.mulai_rekam("Rapat gagal")
    assert hasil["ok"] is False and "Mikrofon tidak ditemukan" in hasil["pesan"]
    assert j.daftar_rapat() == []
    assert not any((j._folder_rekaman).iterdir()), "folder rapat yang baru dibuat ikut dibersihkan"
    assert not j.sedang_merekam()


def test_tanpa_mikrofon_kotak_persetujuan_memberi_pesan(siapkan):
    j, *_ = siapkan(mikrofon=())
    assert j.info_rekam()["pesan"] == "Mikrofon tidak ditemukan."

    def rusak():
        raise OSError("PortAudio tidak terpasang")

    j._sumber_mikrofon = rusak
    info = j.info_rekam()
    assert info["mikrofon"] == [] and "PortAudio" in info["pesan"]


def test_peringatan_mikrofon_tanpa_ucapan_diteruskan(siapkan):
    j, *_ = siapkan(perekam=PerekamPalsu(tanpa_ucapan=True))
    j.mulai_rekam("Rapat")
    assert j.status_rekam()["mikrofon_diam"] is True


def test_rekaman_terputus_dipulihkan_lalu_masuk_antrean(siapkan, tmp_path):
    j, _, antrean, _ = siapkan()
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    putus = simpan.buat_rapat("Listrik padam", datetime(2026, 10, 24, 9, 0))
    simpan.atur_jenis(putus.id, "tatap_muka")
    tulis_wav(putus.folder / "mikrofon.wav", 2.5)
    simpan.tutup()
    assert j._pulihkan_rekaman_terputus() == [putus.id]
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    r = simpan.ambil_rapat(putus.id)
    simpan.tutup()
    assert r.status == STATUS_DIREKAM and r.durasi_detik == pytest.approx(2.5)
    assert antrean.ditambah == [(putus.id, "tatap_muka")]
    assert j._pulihkan_rekaman_terputus() == [], "dibuka lagi: tidak ada yang dipulihkan dua kali"


def tulis_opus(path, detik, laju=16000, potong=1.0):
    """Tulis Opus lewat penulis rekaman, lalu potong sebagian akhirnya seperti Simak mati mendadak."""
    import numpy as np

    from notula.perekam import PenulisJalur

    p = PenulisJalur(path, 1, laju, isi_celah=False, jam=lambda: 0.0)
    p.mulai(0.0)
    rng = np.random.default_rng(2)
    for _ in range(int(detik * 10)):
        p.terima(rng.integers(-8000, 8000, laju // 10).astype("<i2").tobytes(), laju // 10)
    p.selesai(detik)
    data = path.read_bytes()
    path.write_bytes(data[: int(len(data) * potong)])


def test_rekaman_opus_terputus_dipulihkan_lalu_masuk_antrean(siapkan):
    j, _, antrean, _ = siapkan()
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    putus = simpan.buat_rapat("Laptop mati", datetime(2026, 10, 24, 9, 0))
    tulis_opus(putus.folder / "mikrofon.ogg", 8.0, potong=0.7)
    (putus.folder / "mikrofon.sedang.ogg").write_bytes(b"sisa pemadatan manual")  # tidak boleh dihitung
    simpan.tutup()
    assert j._pulihkan_rekaman_terputus() == [putus.id]
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    r = simpan.ambil_rapat(putus.id)
    simpan.tutup()
    assert r.status == STATUS_DIREKAM and 3.0 < r.durasi_detik < 8.0, "bagian yang utuh terselamatkan"
    assert antrean.ditambah == [(putus.id, "")]


def test_gagal_mulai_merekam_membuang_opus_kosong_dan_folder(siapkan):
    j, *_ = siapkan(perekam=PerekamPalsu(gagal="Mikrofon tidak ditemukan"))
    folder_sebelum = set(j._folder_rekaman.iterdir()) if j._folder_rekaman.exists() else set()
    assert j.mulai_rekam("Rapat")["ok"] is False
    assert set(j._folder_rekaman.iterdir()) == folder_sebelum, "folder rapat dan isinya tidak tertinggal"


def test_sisa_disk_memakai_ukuran_opus_kecuali_rekam_wav(siapkan, monkeypatch):
    j, *_ = siapkan()
    monkeypatch.setattr("notula.jembatan.shutil.disk_usage", lambda _: type("U", (), {"free": 100e9})())
    monkeypatch.setattr("notula.pengaturan.baca", lambda: {"rekam_wav": False})
    assert j.sisa_disk() == {"gb": 100.0, "jam_rekam": 999, "kurang": False}, "Opus: jumlah jam dibatasi 999"
    monkeypatch.setattr("notula.pengaturan.baca", lambda: {"rekam_wav": True})
    assert j.sisa_disk()["jam_rekam"] == int(100 / 1.4)
    monkeypatch.setattr("notula.jembatan.shutil.disk_usage", lambda _: type("U", (), {"free": 0.8e9})())
    assert j.sisa_disk()["kurang"] is True, "kurang dari 1 GB tetap diperingatkan"


def test_rapat_yang_sedang_direkam_tidak_dihapus_sebagai_kosong(siapkan):
    j, *_ = siapkan()
    rid = j.mulai_rekam("Rapat")["rapat_id"]
    simpan = Penyimpanan(j._path_db, j._folder_rekaman)
    from notula.penyimpanan import Segmen

    simpan.simpan_segmen(rid, [Segmen(1, 2, "mikrofon", "A", "Halo")])
    assert simpan.hapus_rapat_kosong(rid) is False
    assert simpan.ambil_rapat(rid) is not None
    simpan.tutup()
    assert STATUS_MEREKAM == "merekam"
