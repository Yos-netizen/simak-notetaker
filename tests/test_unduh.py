"""Unduhan model suara: izin, kelanjutan, batas alamat, dan rapat ditahan (bukan gagal) saat model belum ada."""

import http.server
import threading

import pytest

from notula import unduh
from notula.ai_lokal import AITidakTersedia
from notula.transkripsi import Transkriptor
from notula.unduh import ModelBelumAda, Pengunduh, daftar_berkas, host_boleh, keadaan

ISI = bytes(range(256)) * 400  # 102.400 byte


class Server(http.server.BaseHTTPRequestHandler):
    alihkan = None

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.alihkan and self.path == "/alih":
            self.send_response(302)
            self.send_header("Location", self.alihkan)
            self.end_headers()
            return
        awal = 0
        rentang = self.headers.get("Range")
        if rentang:
            awal = int(rentang.split("=")[1].rstrip("-"))
        self.send_response(206 if rentang else 200)
        self.send_header("Content-Length", str(len(ISI) - awal))
        self.end_headers()
        self.wfile.write(ISI[awal:])


@pytest.fixture
def server():
    Server.alihkan = None
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}"
    s.shutdown()


def satu_berkas(tmp_path, url):
    return [{"kelompok": "Uji", "label": "a.bin", "url": url, "tujuan": tmp_path / "m" / "a.bin", "perkiraan_mb": 1}]


def test_keadaan_menyebut_yang_kurang_dan_alamatnya(tmp_path, monkeypatch):
    monkeypatch.setattr(unduh.lokasi, "MODEL", tmp_path)
    k = keadaan()
    assert k["lengkap"] is False and {x["nama"] for x in k["kurang"]} == {"Transkrip (Whisper)", "Pemisah pembicara"}
    assert k["alamat"] == ["github.com", "huggingface.co"]
    for b in daftar_berkas():
        b["tujuan"].parent.mkdir(parents=True, exist_ok=True)
        b["tujuan"].write_bytes(b"x")
    assert keadaan()["lengkap"] is True


def test_unduh_menulis_berkas_dan_memanggil_saat_selesai(tmp_path, server):
    selesai = []
    p = Pengunduh(satu_berkas(tmp_path, server + "/a"), boleh_lokal=True, saat_selesai=lambda: selesai.append(1))
    assert p.mulai() is True
    p.tunggu()
    assert (tmp_path / "m" / "a.bin").read_bytes() == ISI
    assert p.status()["selesai"] is True and p.status()["persen"] == 100 and selesai == [1]
    assert not (tmp_path / "m" / "a.bin.part").exists()


def test_unduh_dilanjutkan_dari_sebagian(tmp_path, server):
    sebagian = tmp_path / "m" / "a.bin.part"
    sebagian.parent.mkdir()
    sebagian.write_bytes(ISI[:5000])
    p = Pengunduh(satu_berkas(tmp_path, server + "/a"), boleh_lokal=True)
    p.mulai()
    p.tunggu()
    assert (tmp_path / "m" / "a.bin").read_bytes() == ISI


def test_alamat_asing_ditolak(tmp_path):
    assert host_boleh("https://huggingface.co/x") and host_boleh("https://objects.githubusercontent.com/x")
    assert not host_boleh("https://huggingface.co.jahat.example/x") and not host_boleh("http://127.0.0.1/x")
    p = Pengunduh(satu_berkas(tmp_path, "https://contoh.example/a"))
    p.mulai()
    p.tunggu()
    assert p.status()["galat"] and not (tmp_path / "m" / "a.bin").exists()


def test_pengalihan_ke_alamat_asing_ditolak(tmp_path, server):
    Server.alihkan = "https://jahat.example/a"
    p = Pengunduh(satu_berkas(tmp_path, server + "/alih"), boleh_lokal=True)
    p.mulai()
    p.tunggu()
    assert p.status()["galat"] and not (tmp_path / "m" / "a.bin").exists()


def test_tanpa_internet_pesannya_jelas(tmp_path):
    p = Pengunduh(satu_berkas(tmp_path, "http://127.0.0.1:9/a"), boleh_lokal=True)
    p.mulai()
    p.tunggu()
    assert "internet" in p.status()["galat"]


def test_transkriptor_tanpa_model_menahan_bukan_gagal(tmp_path):
    with pytest.raises(ModelBelumAda) as e:
        Transkriptor(folder_model=tmp_path).model
    assert isinstance(e.value, AITidakTersedia) and "belum ada" in str(e.value)


def test_jembatan_tidak_mengunduh_sebelum_diminta(tmp_path, monkeypatch):
    from notula.jembatan import Jembatan

    jembatan = Jembatan(tmp_path / "a.db", tmp_path / "rekaman")
    dipanggil = []
    monkeypatch.setattr(jembatan._pengunduh, "mulai", lambda: dipanggil.append(1) or True)
    assert "unduhan" in jembatan.status_unduh() and dipanggil == []
    assert jembatan.mulai_unduh() == {"ok": True} and dipanggil == [1]


def test_transkriptor_memakai_beam_dan_thread_sesuai_pengaturan(tmp_path, monkeypatch):
    from notula import pengaturan, transkripsi

    diterima = {}

    class ModelPalsu:
        def __init__(self, folder, **kw):
            diterima["thread"] = kw["cpu_threads"]

        def transcribe(self, path, **kw):
            diterima["beam"] = kw["beam_size"]
            return iter([]), None

    (tmp_path / "faster-whisper-large-v3-turbo-int8").mkdir()
    (tmp_path / "faster-whisper-large-v3-turbo-int8" / "model.bin").write_bytes(b"x")
    monkeypatch.setitem(__import__("sys").modules, "faster_whisper", type("M", (), {"WhisperModel": ModelPalsu}))
    for cepat, beam in ((False, 5), (True, 1)):
        pengaturan.simpan({"mode_cepat": cepat})
        t = transkripsi.Transkriptor(folder_model=tmp_path, petunjuk="")
        t.transkrip_jalur("a.wav", "mikrofon", "P")
        assert diterima["beam"] == beam and 2 <= diterima["thread"] <= 8
