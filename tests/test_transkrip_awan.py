"""Transkrip lewat awan: potong audio, unggah ke server tiruan, susun waktu, cadangan ke laptop, dan aturan Rahasia."""

import json
import re
import threading
import wave
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import pytest

from notula import kunci, pengaturan, transkrip_awan
from notula.ai_lokal import AITidakTersedia
from notula.antrean import Antrean
from notula.jembatan import Jembatan
from notula.penyimpanan import Penyimpanan, Segmen
from notula.transkrip_awan import TranskriptorAwan, potong_audio, suara_boleh
from notula.transkripsi import Transkriptor

KUNCI = "gsk_" + "Ab1" * 14


class SuaraTiruan(BaseHTTPRequestHandler):
    mode = "normal"
    diterima = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        badan = self.rfile.read(int(self.headers["Content-Length"]))
        medan = dict(re.findall(rb'name="([^"]+)"\r\n\r\n([^\r]*)\r\n', badan))
        SuaraTiruan.diterima.append({"path": self.path, "otorisasi": self.headers.get("Authorization"),
                                     "medan": {k.decode(): v.decode() for k, v in medan.items()}, "ukuran": len(badan)})
        if SuaraTiruan.mode == "401":
            isi = json.dumps({"error": {"message": f"kunci salah {KUNCI}"}}).encode()
            self.send_response(401)
        else:
            isi = json.dumps({"text": "x", "segments": [
                {"start": 1.0, "end": 2.0, "text": " Selamat pagi.", "no_speech_prob": 0.01, "avg_logprob": -0.2},
                {"start": 3.0, "end": 4.0, "text": " (hening)", "no_speech_prob": 0.9, "avg_logprob": -1.5}]}).encode()
            self.send_response(200)
        self.send_header("Content-Length", str(len(isi)))
        self.end_headers()
        self.wfile.write(isi)


@pytest.fixture
def suara():
    server = HTTPServer(("127.0.0.1", 0), SuaraTiruan)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    SuaraTiruan.diterima, SuaraTiruan.mode = [], "normal"
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def tulis_wav(path, detik, hening=False):
    n = 16000 * detik
    data = np.zeros(n) if hening else np.sin(np.arange(n) * 2 * np.pi * 300 / 16000) * 9000
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(data.astype("<i2").tobytes())
    return path


class LokalPalsu(Transkriptor):
    def transkrip_jalur(self, path, sumber, pembicara, kemajuan=None, batal=None):
        return [Segmen(0.0, 1.0, sumber, pembicara, "dari laptop")]


def awan(kode, alamat, tmp_path, **kw):
    t = TranskriptorAwan(kode, folder_model=tmp_path, petunjuk="", kunci_api=KUNCI, alamat=alamat, jeda=(), **kw)
    return t


def test_potong_audio_memecah_per_waktu_dan_menandai_hening(tmp_path):
    suara_wav = tulis_wav(tmp_path / "a.wav", 25)
    (tmp_path / "p").mkdir()
    bagian = potong_audio(suara_wav, tmp_path / "p", 10)
    assert len(bagian) == 3 and all(b[3] for b in bagian)
    assert [round(b[1]) for b in bagian] == [0, 10, 20] and round(sum(b[2] for b in bagian)) == 25
    hening = tulis_wav(tmp_path / "h.wav", 5, hening=True)
    (tmp_path / "q").mkdir()
    assert potong_audio(hening, tmp_path / "q", 10)[0][3] is False


def test_unggah_per_potongan_dengan_waktu_bergeser_dan_filter_hening(tmp_path, suara):
    t = awan("groq", suara, tmp_path, detik_potong=10)
    hasil = t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 25), "mikrofon", "Rangga")
    assert [round(s.mulai) for s in hasil] == [1, 11, 21] and all(s.teks == "Selamat pagi." for s in hasil)
    assert len(SuaraTiruan.diterima) == 3, "kalimat hening (no_speech) dibuang, potongan tetap tiga"
    kiriman = SuaraTiruan.diterima[0]
    assert kiriman["path"] == "/audio/transcriptions" and kiriman["otorisasi"] == f"Bearer {KUNCI}"
    assert kiriman["medan"]["model"] == "whisper-large-v3-turbo" and kiriman["medan"]["language"] == "id"
    assert kiriman["medan"]["response_format"] == "verbose_json" and kiriman["medan"]["timestamp_granularities[]"] == "segment"
    assert kiriman["ukuran"] < 200_000, "Opus 32 kbps, 10 detik, jauh di bawah batas berkas layanan"


def test_jalur_hening_tidak_dikirim_sama_sekali(tmp_path, suara):
    t = awan("openai", suara, tmp_path)
    assert t.transkrip_jalur(tulis_wav(tmp_path / "h.wav", 20, hening=True), "sistem", "Sistem") == []
    assert SuaraTiruan.diterima == []
    assert t.model_awan == "whisper-1"


def test_awan_gagal_pindah_ke_laptop_tanpa_membocorkan_kunci(tmp_path, suara, monkeypatch):
    SuaraTiruan.mode = "401"
    monkeypatch.setattr(Transkriptor, "transkrip_jalur", LokalPalsu.transkrip_jalur)
    t = awan("groq", suara, tmp_path)
    hasil = t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 5), "mikrofon", "Rangga")
    assert [s.teks for s in hasil] == ["dari laptop"] and not t.memakai_awan
    assert "Groq gagal" in t.catatan_awan and "dibuat di laptop" in t.catatan_awan and KUNCI not in t.catatan_awan
    jumlah = len(SuaraTiruan.diterima)
    t.transkrip_jalur(tulis_wav(tmp_path / "b.wav", 5), "sistem", "Sistem")
    assert len(SuaraTiruan.diterima) == jumlah, "setelah gagal, sisa jalur tetap di laptop"


def test_hanya_lokal_tidak_mengirim_suara(tmp_path, suara, monkeypatch):
    monkeypatch.setattr(Transkriptor, "transkrip_jalur", LokalPalsu.transkrip_jalur)
    t = awan("groq", suara, tmp_path)
    t.hanya_lokal()
    assert t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 5), "mikrofon", "Rangga")[0].teks == "dari laptop"
    assert SuaraTiruan.diterima == []


def test_alamat_dan_layanan_dikunci(tmp_path):
    with pytest.raises(ValueError):
        TranskriptorAwan("deepseek", folder_model=tmp_path)  # DeepSeek tidak punya transkripsi
    with pytest.raises(ValueError):
        TranskriptorAwan("groq", folder_model=tmp_path, alamat="https://jahat.example")


@pytest.mark.parametrize("rahasia,diharapkan", [(True, True), (False, False)])
def test_antrean_rapat_rahasia_memanggil_hanya_lokal(tmp_path, rahasia, diharapkan):
    from test_antrean import AIPalsu, PemisahPalsu, TranskriptorPalsu

    class TranskriptorAwanPalsu(TranskriptorPalsu):
        lokal = False

        def hanya_lokal(self):
            TranskriptorAwanPalsu.lokal = True

    TranskriptorAwanPalsu.lokal = False
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    rid = simpan.buat_rapat("Rapat", datetime(2026, 10, 25, 8, 0)).id
    simpan.selesaikan_rekaman(rid, 30.0)
    simpan.atur_rahasia(rid, rahasia)
    simpan.tutup()
    catatan = []
    antrean = Antrean(db, folder, lambda: TranskriptorAwanPalsu(catatan), lambda: PemisahPalsu(catatan), lambda: AIPalsu(catatan))
    antrean.tambah(rid)
    antrean.kerjakan_satu()
    assert TranskriptorAwanPalsu.lokal is diharapkan


def test_suara_boleh_perlu_pilihan_persetujuan_audio_dan_kunci():
    assert not suara_boleh()
    pengaturan.simpan({"transkrip_awan": "groq"})
    assert not suara_boleh(), "tanpa persetujuan audio dan kunci"
    pengaturan.simpan({"awan_suara_setuju": ["groq"]})
    assert not suara_boleh(), "tanpa kunci"
    kunci.simpan("groq", KUNCI)
    assert suara_boleh()
    pengaturan.simpan({"awan_setuju": ["groq"], "awan_suara_setuju": []})
    assert not suara_boleh(), "persetujuan ringkasan tidak berlaku untuk suara"
    pengaturan.simpan({"transkrip_awan": "deepseek", "awan_suara_setuju": ["deepseek"]})
    assert not suara_boleh()


def test_buat_transkriptor_awan_hanya_bila_boleh():
    assert type(transkrip_awan.buat_transkriptor()) is Transkriptor
    kunci.simpan("openai", KUNCI)
    pengaturan.simpan({"transkrip_awan": "openai", "awan_suara_setuju": ["openai"]})
    assert isinstance(transkrip_awan.buat_transkriptor(), TranskriptorAwan)


@pytest.fixture
def jembatan(tmp_path):
    return Jembatan(tmp_path / "uji.db", tmp_path / "rekaman")


def test_pilih_transkrip_persetujuan_terpisah_dan_kunci_tidak_bocor(jembatan):
    assert "kunci" in jembatan.pilih_transkrip("groq")["pesan"]
    keluaran = [jembatan.simpan_kunci("groq", KUNCI)]
    hasil = jembatan.pilih_transkrip("groq")
    assert hasil["perlu_konfirmasi"] is True and hasil["nama"] == "Groq"
    jembatan.pilih_penyedia("groq", True)  # persetujuan ringkasan saja
    assert jembatan.pilih_transkrip("groq")["perlu_konfirmasi"] is True
    s = jembatan.pilih_transkrip("groq", konfirmasi=True)
    assert s["ok"] and s["suara"]["aktif"] and s["suara"]["nama"] == "Groq"
    keluaran += [s, jembatan.status_awan(), jembatan.atur_model_suara("groq", "whisper-large-v3")]
    assert KUNCI not in json.dumps(keluaran) and KUNCI not in json.dumps(pengaturan.baca())
    assert pengaturan.baca()["model_suara"] == {"groq": "whisper-large-v3"}
    assert jembatan.atur_model_suara("groq", "nama dengan spasi")["ok"] is False
    assert jembatan.pilih_transkrip("deepseek", True)["ok"] is False
    assert jembatan.hapus_kunci("groq")["suara"]["aktif"] is False and pengaturan.baca()["transkrip_awan"] == ""
    assert jembatan.pilih_transkrip("lokal")["ok"]


def test_simpan_pengaturan_tidak_bisa_memaksa_transkrip_awan(jembatan):
    jembatan.simpan_pengaturan({"transkrip_awan": "groq", "awan_suara_setuju": ["groq"]})
    assert pengaturan.baca()["transkrip_awan"] == "" and pengaturan.baca()["awan_suara_setuju"] == []


def test_uji_suara_memakai_nada_tetap(jembatan, suara, monkeypatch):
    jembatan.simpan_kunci("openai", KUNCI)
    asli = TranskriptorAwan.__init__
    monkeypatch.setattr(TranskriptorAwan, "__init__", lambda self, kode, **kw: asli(self, kode, **dict(kw, alamat=suara)))
    assert jembatan.uji_suara("openai")["ok"] is True
    assert SuaraTiruan.diterima[0]["medan"]["model"] == "whisper-1"
    SuaraTiruan.mode = "401"
    hasil = jembatan.uji_suara("openai")
    assert hasil["ok"] is False and KUNCI not in hasil["pesan"]
    assert jembatan.uji_suara("deepseek")["ok"] is False
