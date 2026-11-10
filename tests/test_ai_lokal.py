"""Tes penghubung AI lokal dengan server Ollama tiruan di laptop ini."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from notula.ai_lokal import AILokal, AITidakTersedia, Dibatalkan, _bersihkan


class OllamaTiruan(BaseHTTPRequestHandler):
    jawaban = ["Halo", ", ini ", "ringkasan."]
    diterima = []

    def log_message(self, *args):
        pass

    def _json(self, data):
        isi = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(isi)))
        self.end_headers()
        self.wfile.write(isi)

    def do_GET(self):
        if self.path == "/api/version":
            self._json({"version": "tiruan"})
        elif self.path == "/api/tags":
            self._json({"models": [{"name": "qwen3.5:4b"}]})

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        OllamaTiruan.diterima.append(data)
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        for i, p in enumerate(self.jawaban):
            selesai = i == len(self.jawaban) - 1
            baris = {"message": {"content": p}, "done": selesai}
            if selesai:
                baris.update({"prompt_eval_count": 120, "eval_count": 30})
            try:
                self.wfile.write((json.dumps(baris) + "\n").encode())
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return  # klien membatalkan di tengah jalan: memang itu yang diuji


@pytest.fixture
def ollama():
    server = HTTPServer(("127.0.0.1", 0), OllamaTiruan)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    OllamaTiruan.diterima = []
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_hanya_boleh_alamat_lokal():
    with pytest.raises(ValueError):
        AILokal("qwen3.5:4b", "https://api.contoh.com")


def test_tidak_tersedia_bila_ollama_mati():
    ai = AILokal("qwen3.5:4b", "http://127.0.0.1:9")  # port yang tidak dipakai
    assert not ai.tersedia()
    with pytest.raises(AITidakTersedia, match="tidak berjalan"):
        ai.periksa_siap()


def test_model_bawaan_dari_pengaturan(ollama):
    assert AILokal(alamat=ollama).model == "qwen3.5:4b"


def test_model_belum_diunduh(ollama):
    with pytest.raises(AITidakTersedia, match="belum diunduh"):
        AILokal("model-lain", ollama).periksa_siap()


def test_keadaan_siap_mati_dan_model(ollama):
    assert AILokal("qwen3.5:4b", ollama).keadaan() == "siap"
    assert AILokal("model-lain", ollama).keadaan() == "model"
    assert AILokal("qwen3.5:4b", "http://127.0.0.1:9").keadaan() == "mati"


@pytest.mark.panaskan_asli
def test_panaskan_memuat_model_tanpa_pertanyaan(ollama):
    assert AILokal("qwen3.5:4b", ollama).panaskan() is True
    assert OllamaTiruan.diterima[-1] == {"model": "qwen3.5:4b", "keep_alive": "20m"}
    assert AILokal("qwen3.5:4b", "http://127.0.0.1:9").panaskan() is False


def test_jalankan_ollama_membuka_program_lalu_menunggu(tmp_path):
    from notula.ai_lokal import jalankan_ollama

    class AIPalsu:
        nyala = False

        def tersedia(self):
            return self.nyala

    ai, dibuka = AIPalsu(), []
    program = tmp_path / "ollama app.exe"
    program.write_bytes(b"")

    def buka(perintah, **_):
        dibuka.append(perintah)
        ai.nyala = True

    assert jalankan_ollama(ai=ai, program=program, buka=buka) is True
    assert dibuka == [[str(program)]]
    assert jalankan_ollama(ai=ai, program=program, buka=buka) is True and len(dibuka) == 1, "sudah nyala: tidak dibuka lagi"
    ai.nyala, dibuka[:] = False, []
    assert jalankan_ollama(ai=ai, program=tmp_path / "tidak-ada.exe", tunggu=0.6, buka=lambda p, **_: dibuka.append(p)) is False
    assert dibuka == [["ollama", "serve"]]


def test_tanya_menggabungkan_potongan_jawaban(ollama):
    ai = AILokal("qwen3.5:4b", ollama)
    ai.periksa_siap()
    kemajuan = []
    assert ai.tanya("sistem", "isi", kemajuan=kemajuan.append) == "Halo, ini ringkasan."
    assert kemajuan == [1, 2, 3]
    assert ai.statistik["token_masuk"] == 120 and ai.statistik["token_keluar"] == 30
    dikirim = OllamaTiruan.diterima[0]
    assert dikirim["think"] is False and dikirim["stream"] is True
    assert dikirim["messages"][0] == {"role": "system", "content": "sistem"}


def test_tanya_bisa_dibatalkan(ollama):
    with pytest.raises(Dibatalkan):
        AILokal("qwen3.5:4b", ollama).tanya("sistem", "isi", batal=lambda: True)


def test_mode_json(ollama):
    AILokal("qwen3.5:4b", ollama).tanya("sistem", "isi", json_saja=True)
    assert OllamaTiruan.diterima[0]["format"] == "json"


@pytest.mark.parametrize("mentah, bersih", [
    ("<think>pikir dulu</think>\n## Ringkasan\nIsi", "## Ringkasan\nIsi"),
    ("```markdown\n## Ringkasan\nIsi\n```", "## Ringkasan\nIsi"),
    ('```json\n{"a": 1}\n```', '{"a": 1}'),
    ("## Ringkasan\nIsi", "## Ringkasan\nIsi"),
])
def test_bersihkan_jawaban(mentah, bersih):
    assert _bersihkan(mentah) == bersih


@pytest.mark.panaskan_asli
def test_lepaskan_membuang_model_dari_memori(ollama):
    assert AILokal("qwen3.5:4b", ollama).lepaskan() is True
    assert OllamaTiruan.diterima[-1] == {"model": "qwen3.5:4b", "keep_alive": 0}
    assert AILokal("qwen3.5:4b", "http://127.0.0.1:9").lepaskan() is False
