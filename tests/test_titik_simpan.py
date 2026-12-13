"""Transkrip tahan gagal (M1): titik simpan, awan gagal di tengah jalan, dua jalur bersamaan, coba ulang dengan jitter."""

import json
import re
import threading
import time
import wave
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import pytest

from notula import titik_simpan, transkrip_awan
from notula.ai_lokal import Dibatalkan as DibatalkanAI
from notula.antrean import Antrean
from notula.penyimpanan import Penyimpanan, Segmen
from notula.perekam import NAMA_MIKROFON, NAMA_SISTEM
from notula.titik_simpan import NAMA_BERKAS, TitikSimpan
from notula.transkrip_awan import TranskriptorAwan
from notula.transkripsi import Dibatalkan, Transkriptor

KUNCI = "gsk_" + "Ab1" * 14


def tulis_wav(path, detik):
    n = 16000 * detik
    data = np.sin(np.arange(n) * 2 * np.pi * 300 / 16000) * 9000
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(data.astype("<i2").tobytes())
    return path


class Tiruan(BaseHTTPRequestHandler):
    """Server transkrip tiruan. Nomor permintaan dihitung dari 1 dan dipakai untuk mengatur kegagalan."""

    kunci = threading.Lock()
    diterima = 0
    gagal_pada = set()  # nomor permintaan yang dijawab 500
    mode = "normal"  # normal, 401, rusak
    transien = 0  # jumlah permintaan pertama yang dijawab 503
    tunda = 0.0
    kata = False  # True: tiap permintaan beda kalimat, supaya penyaring gema mikrofon tidak membuang apa pun
    aktif = 0
    puncak_aktif = 0

    def log_message(self, *args):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        cls = Tiruan
        with cls.kunci:
            cls.diterima += 1
            nomor = cls.diterima
            cls.aktif += 1
            cls.puncak_aktif = max(cls.puncak_aktif, cls.aktif)
        try:
            time.sleep(cls.tunda)
            if cls.mode == "401":
                kode, isi = 401, {"error": {"message": "kunci salah"}}
            elif nomor <= cls.transien or nomor in cls.gagal_pada:
                kode, isi = (503 if nomor <= cls.transien else 500), {"error": {"message": "sedang sibuk"}}
            elif cls.mode == "rusak":
                kode, isi = 200, {"segments": [{"end": 2.0, "text": "tanpa awal"}]}
            else:
                teks = ["kucing berlari", "sungai mengalir", "gedung tinggi", "anggur manis"][(nomor - 1) % 4] if cls.kata else f"awan {nomor}"
                kode, isi = 200, {"text": "x", "segments": [
                    {"start": 1.0, "end": 2.0, "text": f" {teks}", "no_speech_prob": 0.01, "avg_logprob": -0.2}]}
            badan = json.dumps(isi).encode()
            self.send_response(kode)
            self.send_header("Content-Length", str(len(badan)))
            self.end_headers()
            self.wfile.write(badan)
        finally:
            with cls.kunci:
                cls.aktif -= 1


@pytest.fixture
def server():
    s = ThreadingHTTPServer(("127.0.0.1", 0), Tiruan)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    Tiruan.diterima, Tiruan.gagal_pada, Tiruan.mode, Tiruan.transien = 0, set(), "normal", 0
    Tiruan.tunda, Tiruan.aktif, Tiruan.puncak_aktif, Tiruan.kata = 0.0, 0, 0, False
    yield f"http://127.0.0.1:{s.server_port}"
    s.shutdown()


@pytest.fixture
def rapat(tmp_path):
    simpan = Penyimpanan(tmp_path / "notula.db", tmp_path / "rekaman")
    r = simpan.buat_rapat("Rapat uji", datetime(2026, 12, 1, 9, 0))
    yield simpan, r
    simpan.tutup()


def awan(alamat, tmp_path, jeda=(), **kw):
    return TranskriptorAwan("groq", folder_model=tmp_path, petunjuk="", kunci_api=KUNCI, alamat=alamat, jeda=jeda, **kw)


@pytest.fixture
def lokal_palsu(monkeypatch):
    """Whisper di laptop diganti satu segmen tetap; mencatat berapa yang berjalan bersamaan."""
    keadaan = {"panggilan": [], "aktif": 0, "puncak": 0, "kunci": threading.Lock()}

    def transkrip_jalur(self, path, sumber, pembicara, kemajuan=None, batal=None):
        with keadaan["kunci"]:
            keadaan["aktif"] += 1
            keadaan["puncak"] = max(keadaan["puncak"], keadaan["aktif"])
            keadaan["panggilan"].append((sumber, str(path)))
        time.sleep(0.05)
        with keadaan["kunci"]:
            keadaan["aktif"] -= 1
        return [Segmen(0.0, 1.0, sumber, pembicara, "dari laptop")]

    monkeypatch.setattr(Transkriptor, "transkrip_jalur", transkrip_jalur)
    return keadaan


# ---- TitikSimpan ----------------------------------------------------------------------------------

def test_titik_simpan_menyimpan_dan_memuat_ulang(tmp_path):
    audio = tulis_wav(tmp_path / "a.wav", 1)
    t = TitikSimpan(tmp_path, "mesin-a")
    assert t.ambil_jalur("mikrofon", audio, "Rangga") is None and t.ambil_potongan("mikrofon", audio, 0, "Rangga") is None
    t.simpan_potongan("mikrofon", audio, 0, [Segmen(1.0, 2.0, "mikrofon", "x", "halo")])
    t.simpan_jalur("sistem", audio, [Segmen(3.0, 4.0, "sistem", "x", "dunia")])
    baru = TitikSimpan(tmp_path, "mesin-a")  # seperti pekerjaan berikutnya setelah aplikasi ditutup
    assert baru.ambil_potongan("mikrofon", audio, 0, "Rangga") == [Segmen(1.0, 2.0, "mikrofon", "Rangga", "halo")]
    assert baru.ambil_jalur("sistem", audio, "Peserta online") == [Segmen(3.0, 4.0, "sistem", "Peserta online", "dunia")]
    assert baru.ambil_potongan("mikrofon", audio, 1, "Rangga") is None


def test_titik_simpan_dibuang_bila_mesin_audio_atau_umur_berubah(tmp_path):
    audio = tulis_wav(tmp_path / "a.wav", 1)
    jam = [1000.0]
    t = TitikSimpan(tmp_path, "mesin-a", sekarang=lambda: jam[0])
    t.simpan_jalur("mikrofon", audio, [Segmen(0.0, 1.0, "mikrofon", "x", "a")])
    assert TitikSimpan(tmp_path, "mesin-b", sekarang=lambda: jam[0]).ambil_jalur("mikrofon", audio, "x") is None, "mesin lain"
    jam[0] += titik_simpan.UMUR_MAKS - 1
    assert TitikSimpan(tmp_path, "mesin-a", sekarang=lambda: jam[0]).ambil_jalur("mikrofon", audio, "x") is not None
    jam[0] += 2
    assert TitikSimpan(tmp_path, "mesin-a", sekarang=lambda: jam[0]).ambil_jalur("mikrofon", audio, "x") is None, "lebih dari sehari"
    jam[0] = 1000.0
    tulis_wav(audio, 2)  # rekaman berubah (misalnya diperbaiki)
    assert TitikSimpan(tmp_path, "mesin-a", sekarang=lambda: jam[0]).ambil_jalur("mikrofon", audio, "x") is None


@pytest.mark.parametrize("isi", ["bukan json", "[]", '{"versi": 99}', '{"versi": 1, "identitas": "m", "dibuat": "kemarin", "jalur": {}}',
                                 '{"versi": 1, "identitas": "m", "dibuat": 0, "jalur": {"mikrofon": 5}}'])
def test_titik_simpan_rusak_dianggap_kosong(tmp_path, isi):
    audio = tulis_wav(tmp_path / "a.wav", 1)
    (tmp_path / NAMA_BERKAS).write_text(isi, encoding="utf-8")
    t = TitikSimpan(tmp_path, "m", sekarang=lambda: 10.0)
    assert t.ambil_jalur("mikrofon", audio, "x") is None
    t.simpan_potongan("mikrofon", audio, 0, [Segmen(0.0, 1.0, "mikrofon", "x", "a")])  # dan bisa ditimpa
    assert t.ambil_potongan("mikrofon", audio, 0, "x")


def test_titik_simpan_isi_rusak_di_dalam_dianggap_tidak_ada(tmp_path):
    audio = tulis_wav(tmp_path / "a.wav", 1)
    t = TitikSimpan(tmp_path, "m")
    t.simpan_potongan("mikrofon", audio, 0, [Segmen(0.0, 1.0, "mikrofon", "x", "a")])
    t._data["jalur"]["mikrofon"]["potongan"]["0"] = [["bukan angka", 1, "t"]]
    assert t.ambil_potongan("mikrofon", audio, 0, "x") is None


def test_titik_simpan_gagal_menulis_tidak_menggagalkan(tmp_path, monkeypatch):
    audio = tulis_wav(tmp_path / "a.wav", 1)
    t = TitikSimpan(tmp_path, "m")

    def macet(*a, **k):
        raise OSError("disk penuh")

    monkeypatch.setattr(titik_simpan.os, "replace", macet)
    t.simpan_potongan("mikrofon", audio, 0, [Segmen(0.0, 1.0, "mikrofon", "x", "a")])  # tidak melempar galat
    assert not (tmp_path / NAMA_BERKAS).exists() and not list(tmp_path.glob("*.tmp"))
    assert t.ambil_potongan("mikrofon", audio, 0, "x"), "di memori tetap ada selama pekerjaan ini"


def test_bersihkan_menghapus_berkas(tmp_path):
    audio = tulis_wav(tmp_path / "a.wav", 1)
    t = TitikSimpan(tmp_path, "m")
    t.simpan_jalur("mikrofon", audio, [])
    assert (tmp_path / NAMA_BERKAS).exists()
    t.bersihkan()
    assert not (tmp_path / NAMA_BERKAS).exists() and t.ambil_jalur("mikrofon", audio, "x") is None


# ---- awan gagal di tengah jalan -------------------------------------------------------------------

def test_awan_gagal_di_tengah_memakai_potongan_yang_sudah_jadi(tmp_path, server, lokal_palsu):
    Tiruan.gagal_pada = {3}
    t = awan(server, tmp_path, detik_potong=10)
    hasil = t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 25), "mikrofon", "Rangga")
    assert [(round(s.mulai), s.teks) for s in hasil] == [(1, "awan 1"), (11, "awan 2"), (20, "dari laptop")]
    assert Tiruan.diterima == 3, "potongan awan yang sudah jadi tidak dikirim ulang atau dibuang"
    assert "Groq gagal" in t.catatan_awan and "dibuat di laptop" in t.catatan_awan and "2 potongan awal" in t.catatan_awan
    assert not t.memakai_awan
    assert t.ringkasan_kerja["mikrofon"] == {"potongan_awan": 2, "potongan_lokal": 1, "potongan_titik": 0}


def test_gagal_di_potongan_pertama_jalur_utuh_di_laptop_dari_berkas_asli(tmp_path, server, lokal_palsu):
    Tiruan.mode = "401"
    t = awan(server, tmp_path, detik_potong=10)
    asli = tulis_wav(tmp_path / "a.wav", 25)
    hasil = t.transkrip_jalur(asli, "mikrofon", "Rangga")
    assert [s.teks for s in hasil] == ["dari laptop"] and Tiruan.diterima == 1, "tidak mencoba awan lagi sesudah gagal"
    assert lokal_palsu["panggilan"] == [("mikrofon", str(asli))], "belum ada hasil awan: berkas asli, bukan potongan Opus"
    assert "potongan awal" not in t.catatan_awan
    t.transkrip_jalur(tulis_wav(tmp_path / "b.wav", 5), "sistem", "Peserta online")
    assert Tiruan.diterima == 1, "jalur berikutnya langsung di laptop"


def test_catatan_awan_menghitung_hanya_potongan_yang_benar_benar_dikerjakan_awan(tmp_path, server, lokal_palsu, rapat):
    simpan, r = rapat
    siapkan_audio(simpan, r, detik=30)
    Tiruan.gagal_pada = {2}
    t = awan(server, tmp_path, detik_potong=10)
    t.transkrip_rapat(simpan, r.id)
    assert "1 potongan awal" in t.catatan_awan and t.ringkasan_kerja["mikrofon"]["potongan_lokal"] == 2


def test_glosarium_berubah_titik_simpan_lama_tidak_dipakai(tmp_path, monkeypatch):
    from notula import transkripsi

    berkas = tmp_path / "glosarium.txt"
    monkeypatch.setattr(transkripsi, "FILE_GLOSARIUM", berkas)
    t = Transkriptor(folder_model=tmp_path)
    assert t.identitas_titik() == t.identitas_titik()
    tanpa = t.identitas_titik()
    berkas.write_text("Sinode Kupang\n", encoding="utf-8")
    ada = t.identitas_titik()
    berkas.write_text("Sinode Kupang\nLAI\n", encoding="utf-8")
    assert len({tanpa, ada, t.identitas_titik()}) == 3
    assert Transkriptor(folder_model=tmp_path, petunjuk="a").identitas_titik() != Transkriptor(folder_model=tmp_path, petunjuk="b").identitas_titik()


def test_model_whisper_hanya_dimuat_sekali_walau_dua_utas_meminta(tmp_path, monkeypatch):
    import faster_whisper

    folder = tmp_path / "faster-whisper-uji"
    folder.mkdir()
    (folder / "model.bin").write_bytes(b"x")
    dimuat = []

    class ModelPalsu:
        def __init__(self, *a, **k):
            time.sleep(0.2)
            dimuat.append(1)

    monkeypatch.setattr(faster_whisper, "WhisperModel", ModelPalsu)
    t = Transkriptor("uji", folder_model=tmp_path)
    utas = [threading.Thread(target=lambda: t.model) for _ in range(2)]
    [u.start() for u in utas]
    [u.join() for u in utas]
    assert len(dimuat) == 1


def test_kemajuan_yang_gagal_menghentikan_kedua_jalur(tmp_path, server, rapat):
    simpan, r = rapat
    siapkan_audio(simpan, r, detik=30, sistem=True)
    Tiruan.tunda = 0.2

    def lapor(f):
        raise RuntimeError("database terkunci")

    t0 = time.monotonic()
    with pytest.raises(RuntimeError, match="database terkunci"):
        awan(server, tmp_path, detik_potong=5).transkrip_rapat(simpan, r.id, kemajuan=lapor)
    assert Tiruan.diterima < 12 and time.monotonic() - t0 < 5, "enam potongan per jalur tidak dikerjakan sampai habis"


def test_jawaban_awan_tanpa_waktu_dianggap_gagal_bukan_galat_tak_dikenal(tmp_path, server, lokal_palsu):
    Tiruan.mode = "rusak"
    t = awan(server, tmp_path, detik_potong=10)
    hasil = t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 5), "mikrofon", "Rangga")
    assert [s.teks for s in hasil] == ["dari laptop"] and "tidak bisa dibaca" in t.catatan_awan


def test_jeda_coba_ulang_dikocok(tmp_path, server, monkeypatch):
    Tiruan.transien = 2
    tidur = []
    monkeypatch.setattr(transkrip_awan.time, "sleep", lambda d: tidur.append(d) if d else None)  # modul time dipakai server tiruan juga
    t = awan(server, tmp_path, jeda=(4.0, 8.0))
    hasil = t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 5), "mikrofon", "Rangga")
    assert [s.teks for s in hasil] == ["awan 3"] and Tiruan.diterima == 3
    assert len(tidur) == 2 and 3.0 <= tidur[0] <= 5.0 and 6.0 <= tidur[1] <= 10.0, "jeda 4 dan 8 detik dikocok ±25%"


# ---- melanjutkan dari titik simpan ------------------------------------------------------------------

def siapkan_audio(simpan, r, detik=25, sistem=False):
    tulis_wav(r.folder / NAMA_MIKROFON, detik)
    if sistem:
        tulis_wav(r.folder / NAMA_SISTEM, detik)


def test_rapat_dilanjutkan_dari_potongan_terakhir_yang_selesai(tmp_path, server, rapat):
    simpan, r = rapat
    siapkan_audio(simpan, r)
    with pytest.raises((Dibatalkan, DibatalkanAI)):  # aplikasi ditutup setelah dua potongan selesai
        awan(server, tmp_path, detik_potong=10).transkrip_rapat(simpan, r.id, batal=lambda: Tiruan.diterima >= 2)
    assert (r.folder / NAMA_BERKAS).exists() and simpan.ambil_segmen(r.id) == []

    lanjut = awan(server, tmp_path, detik_potong=10)
    segmen = lanjut.transkrip_rapat(simpan, r.id)
    assert Tiruan.diterima == 3, "hanya potongan ketiga yang dikirim pada pekerjaan kedua"
    assert [(round(s.mulai), s.teks) for s in segmen] == [(1, "awan 1"), (11, "awan 2"), (21, "awan 3")]
    assert lanjut.ringkasan_kerja["mikrofon"]["potongan_titik"] == 2 and lanjut.ringkasan_kerja["mikrofon"]["potongan_awan"] == 1
    assert [s.teks for s in simpan.ambil_segmen(r.id)] == ["awan 1", "awan 2", "awan 3"]
    assert not (r.folder / NAMA_BERKAS).exists(), "titik simpan dihapus setelah transkrip resmi tersimpan"


def test_titik_simpan_tidak_dipakai_bila_ukuran_potongan_berbeda(tmp_path, server, rapat):
    simpan, r = rapat
    siapkan_audio(simpan, r)
    with pytest.raises((Dibatalkan, DibatalkanAI)):
        awan(server, tmp_path, detik_potong=10).transkrip_rapat(simpan, r.id, batal=lambda: Tiruan.diterima >= 2)
    sebelum = Tiruan.diterima
    awan(server, tmp_path, detik_potong=5).transkrip_rapat(simpan, r.id)
    assert Tiruan.diterima - sebelum == 5, "potongan lain ukuran: semuanya dikerjakan lagi"


def test_transkrip_ulang_selalu_mulai_dari_nol(tmp_path, server, rapat):
    simpan, r = rapat
    siapkan_audio(simpan, r, detik=10)
    awan(server, tmp_path, detik_potong=10).transkrip_rapat(simpan, r.id)
    awan(server, tmp_path, detik_potong=10).transkrip_rapat(simpan, r.id)
    assert Tiruan.diterima == 2


def test_jalur_yang_sudah_selesai_tidak_diulang_di_laptop(tmp_path, rapat, monkeypatch):
    simpan, r = rapat
    siapkan_audio(simpan, r, detik=3, sistem=True)
    panggilan, keadaan = [], {"gagal_sistem": True}

    def transkrip_jalur(self, path, sumber, pembicara, kemajuan=None, batal=None):
        panggilan.append(sumber)
        if sumber == "sistem" and keadaan["gagal_sistem"]:
            raise RuntimeError("listrik mati")
        return [Segmen(1.0, 2.0, sumber, pembicara, {"mikrofon": "kucing berlari", "sistem": "sungai mengalir"}[sumber])]

    monkeypatch.setattr(Transkriptor, "transkrip_jalur", transkrip_jalur)
    with pytest.raises(RuntimeError):
        Transkriptor(folder_model=tmp_path).transkrip_rapat(simpan, r.id)
    assert panggilan == ["mikrofon", "sistem"] and (r.folder / NAMA_BERKAS).exists()

    keadaan["gagal_sistem"] = False
    kerja = Transkriptor(folder_model=tmp_path)
    segmen = kerja.transkrip_rapat(simpan, r.id)
    assert panggilan == ["mikrofon", "sistem", "sistem"], "mikrofon diambil dari titik simpan"
    assert {s.teks for s in segmen} == {"kucing berlari", "sungai mengalir"}
    assert kerja.ringkasan_kerja["mikrofon"]["dari_titik_simpan"] is True and kerja.ringkasan_kerja["sistem"]["dari_titik_simpan"] is False
    assert not (r.folder / NAMA_BERKAS).exists()


def test_model_berbeda_tidak_memakai_titik_simpan_lama(tmp_path, rapat, monkeypatch):
    simpan, r = rapat
    siapkan_audio(simpan, r, detik=3, sistem=True)
    panggilan = []

    def transkrip_jalur(self, path, sumber, pembicara, kemajuan=None, batal=None):
        panggilan.append((self.nama_model, sumber))
        if self.nama_model == "model-a" and sumber == "sistem":
            raise RuntimeError("terhenti")
        return [Segmen(1.0, 2.0, sumber, pembicara, "teks")]

    monkeypatch.setattr(Transkriptor, "transkrip_jalur", transkrip_jalur)
    with pytest.raises(RuntimeError):
        Transkriptor("model-a", folder_model=tmp_path).transkrip_rapat(simpan, r.id)
    assert (r.folder / NAMA_BERKAS).exists()
    Transkriptor("model-b", folder_model=tmp_path).transkrip_rapat(simpan, r.id)
    assert panggilan[2:] == [("model-b", "mikrofon"), ("model-b", "sistem")], "hasil model lain tidak dipakai ulang"


# ---- dua jalur bersamaan ------------------------------------------------------------------------------

def test_dua_jalur_awan_berjalan_bersamaan_dan_kemajuan_hanya_dari_utas_utama(tmp_path, server, rapat):
    simpan, r = rapat
    siapkan_audio(simpan, r, detik=10, sistem=True)
    Tiruan.tunda, Tiruan.kata = 0.3, True
    utas, kemajuan = [], []

    def lapor(f):
        utas.append(threading.get_ident())
        kemajuan.append(f)

    segmen = awan(server, tmp_path, detik_potong=5).transkrip_rapat(simpan, r.id, kemajuan=lapor)
    assert Tiruan.puncak_aktif >= 2, "mikrofon dan sistem dikirim bersamaan"
    assert len(segmen) == 4 and {s.sumber for s in segmen} == {"mikrofon", "sistem"}
    assert segmen == sorted(segmen, key=lambda s: (s.mulai, s.sumber))
    assert set(utas) == {threading.get_ident()}, "koneksi database antrean hanya boleh dipakai utas pemanggil"
    assert kemajuan == sorted(kemajuan) and kemajuan[-1] == 1.0


def test_awan_gagal_bersamaan_whisper_laptop_satu_per_satu(tmp_path, server, rapat, lokal_palsu):
    simpan, r = rapat
    siapkan_audio(simpan, r, detik=10, sistem=True)
    Tiruan.mode = "401"
    t = awan(server, tmp_path, detik_potong=5)
    segmen = t.transkrip_rapat(simpan, r.id)
    assert lokal_palsu["puncak"] == 1, "dua model Whisper sekaligus membuat laptop kehabisan memori"
    assert {s.teks for s in segmen} == {"dari laptop"} and segmen
    assert {p[0] for p in lokal_palsu["panggilan"]} == {"mikrofon", "sistem"}, "kedua jalur benar-benar dikerjakan"
    assert t.catatan_awan.count("Groq gagal") == 1


def test_jalur_gagal_dengan_galat_asli_tidak_tertutup_pembatalan_jalur_lain(tmp_path, server, rapat, monkeypatch):
    simpan, r = rapat
    siapkan_audio(simpan, r, detik=10, sistem=True)
    Tiruan.tunda = 0.2
    asli = TranskriptorAwan._potongan_awan

    def potongan(self, berkas, mulai, lama, sumber, *a):
        if sumber == "sistem":
            raise RuntimeError("berkas rusak")
        return asli(self, berkas, mulai, lama, sumber, *a)

    monkeypatch.setattr(TranskriptorAwan, "_potongan_awan", potongan)
    with pytest.raises(RuntimeError, match="berkas rusak"):
        awan(server, tmp_path, detik_potong=5).transkrip_rapat(simpan, r.id)
    assert simpan.ambil_segmen(r.id) == []


def test_pembatalan_menghentikan_kedua_jalur(tmp_path, server, rapat):
    simpan, r = rapat
    siapkan_audio(simpan, r, detik=10, sistem=True)
    with pytest.raises((Dibatalkan, DibatalkanAI)):
        awan(server, tmp_path, detik_potong=5).transkrip_rapat(simpan, r.id, batal=lambda: True)
    assert Tiruan.diterima == 0


def test_rapat_rahasia_berurutan_dan_tanpa_kiriman(tmp_path, server, rapat, lokal_palsu):
    simpan, r = rapat
    siapkan_audio(simpan, r, detik=5, sistem=True)
    t = awan(server, tmp_path)
    t.hanya_lokal()
    t.transkrip_rapat(simpan, r.id)
    assert Tiruan.diterima == 0 and lokal_palsu["puncak"] == 1


# ---- antrean mencatat waktu ---------------------------------------------------------------------------

def test_antrean_menyimpan_waktu_transkrip(tmp_path):
    from test_antrean import AIPalsu, PemisahPalsu, TranskriptorPalsu

    class DenganWaktu(TranskriptorPalsu):
        ringkasan_kerja = {"mikrofon": {"detik": 1.5, "potongan_awan": 2, "potongan_lokal": 1, "potongan_titik": 0}}

    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    rid = simpan.buat_rapat("Rapat", datetime(2026, 12, 1, 8, 0)).id
    simpan.selesaikan_rekaman(rid, 30.0)
    simpan.tutup()
    catatan = []
    antrean = Antrean(db, folder, lambda: DenganWaktu(catatan), lambda: PemisahPalsu(catatan), lambda: AIPalsu(catatan))
    antrean.tambah(rid)
    antrean.kerjakan_satu()
    assert antrean.status(rid)["hasil"]["waktu_transkrip"]["mikrofon"]["potongan_awan"] == 2
