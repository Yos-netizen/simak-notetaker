"""Tes penyedia AI: Gemini lewat REST (server tiruan di laptop), fallback ke Ollama, aturan Rahasia, dan kunci."""

import json
import sys
import threading
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from notula import kunci, pengaturan, penyedia
from notula.ai_lokal import AITidakTersedia, Dibatalkan
from notula.antrean import Antrean
from notula.jembatan import Jembatan, nama_sumber
from notula.layanan import LAYANAN, AIOpenAI, alamat_lainnya_valid, alamat_layanan
from notula.penyedia import AIGabungan, AIGemini
from notula.penyimpanan import Penyimpanan

KUNCI = "AIza" + "B" * 35


class GeminiTiruan(BaseHTTPRequestHandler):
    mode = "normal"
    pesan = KUNCI  # kunci yang dibocorkan server tiruan di pesan galatnya
    diterima = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        GeminiTiruan.diterima.append({"path": self.path, "kunci": self.headers.get("x-goog-api-key"), "badan": data})
        if GeminiTiruan.mode == "galat400":
            isi = json.dumps({"error": {"message": f"API key not valid. Please pass a valid API key: {GeminiTiruan.pesan}"}}).encode()
            self.send_response(400)
            self.send_header("Content-Length", str(len(isi)))
            self.end_headers()
            self.wfile.write(isi)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        bagian = [{"candidates": [{"content": {"parts": [{"text": "Halo, ", "thought": True}]}}]},
                  {"candidates": [{"content": {"parts": [{"text": "ini ringkasan."}]}}]},
                  {"candidates": [{"content": {"parts": [{"text": " Selesai."}]}}],
                   "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 30}}]
        for i, b in enumerate(bagian):
            if GeminiTiruan.mode == "putus" and i == 2:
                self.wfile.write(b'data: {"error": {"message": "overloaded"}}\n\n')
                return
            self.wfile.write(b"data: " + json.dumps(b).encode() + b"\n\n")
            self.wfile.flush()


@pytest.fixture
def gemini():
    server = HTTPServer(("127.0.0.1", 0), GeminiTiruan)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    GeminiTiruan.diterima, GeminiTiruan.mode = [], "normal"
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


class LokalPalsu:
    model = "qwen-palsu"

    def __init__(self):
        self.statistik = {"detik": 1.0}
        self.dipanggil = 0

    def tanya(self, sistem, isi, json_saja=False, num_ctx=8192, kemajuan=None, batal=None, aliran=None):
        self.dipanggil += 1
        if aliran:
            aliran("dari laptop")
        return "dari laptop"

    def periksa_siap(self):
        pass

    def keadaan(self):
        return "siap"

    def model_terpasang(self):
        return ["qwen-palsu"]

    def panaskan(self, keep_alive=None):
        return True


class AwanPalsu:
    awan = True
    model = "gemini-palsu"
    statistik = {"detik": 1.0}

    def __init__(self, galat=True):
        self.dipanggil, self.galat = 0, galat

    def periksa_siap(self):
        pass

    def tanya(self, *a, aliran=None, **k):
        self.dipanggil += 1
        if aliran:
            aliran("setengah jadi")
        raise AITidakTersedia("awan mati")


# Gemini

def test_gemini_mengalir_dan_tidak_membawa_kunci_di_alamat(gemini):
    ai, potongan = AIGemini("gemini-2.5-flash", KUNCI, gemini), []
    hasil = ai.tanya("Aturan ringkasan", "isi rapat", json_saja=True, aliran=potongan.append)
    assert hasil == "ini ringkasan. Selesai." and potongan == ["ini ringkasan.", " Selesai."], "bagian 'thought' tidak ikut"
    kiriman = GeminiTiruan.diterima[0]
    assert kiriman["path"] == "/v1beta/models/gemini-2.5-flash:streamGenerateContent?alt=sse"
    assert kiriman["kunci"] == KUNCI and KUNCI not in kiriman["path"]
    assert kiriman["badan"]["systemInstruction"]["parts"][0]["text"] == "Aturan ringkasan"
    assert kiriman["badan"]["generationConfig"]["responseMimeType"] == "application/json"
    assert ai.statistik["token_masuk"] == 120 and ai.statistik["token_keluar"] == 30


def test_gemini_hanya_boleh_ke_host_google_atau_localhost():
    with pytest.raises(ValueError, match="hanya boleh"):
        AIGemini("gemini-2.5-flash", KUNCI, "https://contoh.com")
    with pytest.raises(ValueError, match="tidak valid"):
        AIGemini("../../x", KUNCI)
    assert AIGemini("gemini-2.5-flash", KUNCI).alamat == penyedia.ALAMAT_GEMINI


def test_galat_gemini_tidak_membocorkan_kunci(gemini):
    GeminiTiruan.mode = "galat400"
    # Dua lapis: kunci yang dikenal persis, dan bentuk kunci umum. Diuji terpisah dengan kunci berbentuk asing.
    asing = "rahasia-tanpa-bentuk-yang-dikenal-123"
    for kunci_uji in (KUNCI, asing):
        GeminiTiruan.pesan = kunci_uji
        with pytest.raises(AITidakTersedia) as e:
            AIGemini("gemini-2.5-flash", kunci_uji, gemini).tanya("s", "i")
        assert kunci_uji not in str(e.value) and "400" in str(e.value)
    assert KUNCI not in kunci.bersihkan(f"gagal {KUNCI} dan AIza{'Z' * 30}")
    assert "AIza" + "Z" * 30 not in kunci.bersihkan("kunci lain AIza" + "Z" * 30)


def test_gemini_tanpa_kunci_atau_tanpa_jaringan():
    ai = AIGemini("gemini-2.5-flash")
    assert ai.keadaan() == "kunci"
    with pytest.raises(AITidakTersedia, match="belum disimpan"):
        ai.periksa_siap()
    with pytest.raises(AITidakTersedia, match="tidak bisa dihubungi"):
        AIGemini("gemini-2.5-flash", KUNCI, "http://127.0.0.1:9").tanya("s", "i")


# Fallback dan aturan Rahasia

def test_awan_gagal_pindah_ke_ollama_dan_menetap():
    awan, lokal, teks = AwanPalsu(), LokalPalsu(), []
    ai = AIGabungan(awan, lokal)
    assert ai.model == "gemini-palsu" and ai.memakai_awan
    assert ai.tanya("s", "i", aliran=teks.append) == "dari laptop"
    assert teks == ["setengah jadi", None, "dari laptop"], "teks setengah jadi dari awan dibuang"
    assert ai.model == "qwen-palsu" and not ai.memakai_awan and "awan mati" in ai.catatan
    ai.tanya("s", "i")
    assert awan.dipanggil == 1, "sesudah gagal, sisa pekerjaan tidak mencoba awan lagi"


def test_pembatalan_tidak_dianggap_awan_gagal():
    class Batal(AwanPalsu):
        def tanya(self, *a, **k):
            raise Dibatalkan()

    lokal = LokalPalsu()
    with pytest.raises(Dibatalkan):
        AIGabungan(Batal(), lokal).tanya("s", "i")
    assert lokal.dipanggil == 0


def test_hanya_lokal_menutup_jalan_ke_awan():
    awan = AwanPalsu()
    ai = AIGabungan(awan, LokalPalsu())
    ai.hanya_lokal()
    assert ai.tanya("s", "i") == "dari laptop" and awan.dipanggil == 0 and ai.model == "qwen-palsu"


def buat_antrean(tmp_path, rahasia, awan):
    from test_antrean import AIPalsu, PemisahPalsu, TranskriptorPalsu

    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    rid = simpan.buat_rapat("Rapat", datetime(2026, 10, 25, 8, 0)).id
    simpan.selesaikan_rekaman(rid, 30.0)
    simpan.atur_rahasia(rid, rahasia)
    simpan.tutup()
    catatan = []
    antrean = Antrean(db, folder, lambda: TranskriptorPalsu(catatan), lambda: PemisahPalsu(catatan),
                      lambda: AIGabungan(awan, AIPalsu(catatan)))
    antrean.tambah(rid)
    antrean.kerjakan_satu()
    simpan = Penyimpanan(db, folder)
    hasil = simpan.ambil_antrean(rid)
    ada = bool(simpan.daftar_ringkasan(rid))
    simpan.tutup()
    return hasil, ada


def test_rapat_rahasia_tidak_pernah_ke_awan(tmp_path):
    awan = AwanPalsu()
    hasil, ada = buat_antrean(tmp_path, True, awan)
    assert awan.dipanggil == 0, "isi rapat Rahasia tidak boleh dikirim ke awan"
    assert hasil["status"] == "selesai" and ada and "catatan_awan" not in hasil["hasil"]


def test_rapat_biasa_mencoba_awan_lalu_ollama_dengan_catatan(tmp_path):
    awan = AwanPalsu()
    hasil, ada = buat_antrean(tmp_path, False, awan)
    assert awan.dipanggil >= 1
    assert hasil["status"] == "selesai" and ada and "awan mati" in hasil["hasil"]["catatan_awan"]


# Pilihan penyedia dan kunci

def test_awan_hanya_bila_dipilih_disetujui_dan_ada_kunci():
    assert not penyedia.buat_ai().__class__.__name__ == "AIGabungan"
    pengaturan.simpan({"penyedia": "gemini", "awan_dikonfirmasi": True})
    assert not penyedia.awan_boleh(), "tanpa kunci tidak ada jalan ke awan"
    kunci.simpan(penyedia.NAMA_KUNCI_GEMINI, KUNCI)
    assert penyedia.awan_boleh() and isinstance(penyedia.buat_ai(), AIGabungan)
    pengaturan.simpan({"awan_dikonfirmasi": False})
    assert not penyedia.awan_boleh(), "tanpa persetujuan privasi tidak ada jalan ke awan"
    pengaturan.simpan({"awan_dikonfirmasi": True, "penyedia": "lokal"})
    assert not penyedia.awan_boleh()
    pengaturan.simpan({"penyedia": "gemini", "model_gemini": "../rusak"})
    assert not isinstance(penyedia.buat_ai(), AIGabungan), "nama model rusak: tetap aman di lokal"


@pytest.fixture
def jembatan(tmp_path):
    return Jembatan(tmp_path / "uji.db", tmp_path / "rekaman", buat_ai=LokalPalsu)


def test_kunci_hanya_bisa_ditulis_tidak_pernah_keluar(jembatan):
    assert jembatan.simpan_kunci("gemini", "pendek")["ok"] is False
    assert jembatan.simpan_kunci("gemini", "AIza dengan spasi di tengah-tengahnya")["ok"] is False
    assert jembatan.simpan_kunci("lain", KUNCI)["ok"] is False
    keluaran = [jembatan.simpan_kunci("gemini", f" {KUNCI} "), jembatan.status_awan(), jembatan.ambil_pengaturan(),
                jembatan.simpan_pengaturan({"model_gemini": "gemini-2.5-pro"}), jembatan.pilih_penyedia("gemini", True),
                jembatan.hapus_kunci("gemini")]
    assert KUNCI not in json.dumps(keluaran)
    assert keluaran[0]["ok"] and {x["kode"]: x["ada_kunci"] for x in keluaran[0]["layanan"]}["gemini"] is True
    assert pengaturan.baca()["model_gemini"] == "gemini-2.5-pro"
    assert KUNCI not in json.dumps(pengaturan.baca()), "kunci tidak masuk file pengaturan"
    assert jembatan.simpan_pengaturan({"model_gemini": "a b"})["ok"] is False


def test_pilih_gemini_perlu_kunci_dan_persetujuan_lalu_hapus_kunci_mematikan_awan(jembatan):
    assert "kunci" in jembatan.pilih_penyedia("gemini")["pesan"]
    jembatan.simpan_kunci("gemini", KUNCI)
    assert jembatan.pilih_penyedia("gemini")["perlu_konfirmasi"] is True
    assert pengaturan.baca()["penyedia"] == "lokal", "belum disetujui: tetap lokal"
    s = jembatan.pilih_penyedia("gemini", konfirmasi=True)
    assert s["ok"] and s["aktif"] and pengaturan.baca()["awan_dikonfirmasi"]
    s = jembatan.hapus_kunci("gemini")
    assert not s["ada_kunci"] and not s["aktif"] and pengaturan.baca()["penyedia"] == "lokal"
    assert jembatan.pilih_penyedia("lokal")["ok"]
    # penyedia tidak bisa dipaksa lewat simpan_pengaturan, yang melewati persetujuan privasi
    jembatan.simpan_pengaturan({"penyedia": "gemini"})
    assert pengaturan.baca()["penyedia"] == "lokal", "simpan_pengaturan tidak bisa memilih penyedia"
    pengaturan.simpan({"awan_dikonfirmasi": False})
    jembatan.simpan_pengaturan({"awan_dikonfirmasi": True})
    assert not pengaturan.baca()["awan_dikonfirmasi"], "persetujuan privasi hanya lewat pilih_penyedia"


def test_nama_sumber_ringkasan():
    assert nama_sumber("gemini-2.5-flash") == "Gemini di awan (Google): gemini-2.5-flash"
    assert nama_sumber("qwen3.5:4b") == "AI di laptop: qwen3.5:4b" and nama_sumber("tempel") == "ditempel dari AI lain"


@pytest.mark.skipif(sys.platform != "win32", reason="Credential Manager hanya ada di Windows")
def test_credential_manager_windows_sungguhan_dengan_nilai_contoh():
    gudang, nama = kunci.GudangWindows(), f"uji-simak-{uuid.uuid4().hex[:8]}"
    contoh = "AIza" + "C" * 35
    try:
        assert gudang.baca(nama) is None
        gudang.simpan(nama, contoh)
        assert gudang.baca(nama) == contoh
    finally:
        gudang.hapus(nama)
    assert gudang.baca(nama) is None


# Gemini sibuk, dan kegagalan di langkah sesudah ringkasan

def test_gemini_sibuk_dicoba_lagi_lalu_berhasil(gemini, monkeypatch):
    class Sibuk(GeminiTiruan):
        hitung = 0

        def do_POST(self):
            Sibuk.hitung += 1
            if Sibuk.hitung <= 2:  # dua kali sibuk, ketiga berhasil
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(503)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            super().do_POST()

    server = HTTPServer(("127.0.0.1", 0), Sibuk)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        ai = AIGemini("gemini-2.5-flash", KUNCI, f"http://127.0.0.1:{server.server_port}", jeda=(0, 0))
        assert ai.tanya("s", "i") == "ini ringkasan. Selesai." and Sibuk.hitung == 3
        Sibuk.hitung = -5  # sibuk terus: menyerah setelah tiga percobaan
        with pytest.raises(AITidakTersedia, match="503"):
            AIGemini("gemini-2.5-flash", KUNCI, f"http://127.0.0.1:{server.server_port}", jeda=(0, 0)).tanya("s", "i")
    finally:
        server.shutdown()


def test_awan_dan_laptop_sama_sama_gagal_pesannya_menyebut_keduanya():
    class LokalMati(LokalPalsu):
        def tanya(self, *a, **k):
            raise AITidakTersedia("[WinError 10061] ditolak")

    ai = AIGabungan(AwanPalsu(), LokalMati())
    with pytest.raises(AITidakTersedia) as e:
        ai.tanya("s", "i")
    assert "Gemini gagal (awan mati)" in str(e.value) and "AI di laptop juga belum siap" in str(e.value)
    # Tanpa awan (Ollama biasa) pesan aslinya tidak diubah
    with pytest.raises(AITidakTersedia, match="WinError 10061") as e2:
        AIGabungan(None, LokalMati()).tanya("s", "i")
    assert "Gemini" not in str(e2.value)


class AwanSebagian:
    """Awan yang berhasil meringkas tetapi gagal di langkah bab."""
    awan = True
    model = "gemini-palsu"

    def __init__(self, catatan):
        from test_antrean import AIPalsu

        self.dalam, self.statistik = AIPalsu(catatan), {"detik": 1.0}

    def periksa_siap(self):
        pass

    def tanya(self, sistem, isi, json_saja=False, **kw):
        if '"bab"' in sistem:
            raise AITidakTersedia("Gemini menolak permintaan (kode 503). overloaded")
        return self.dalam.tanya(sistem, isi, json_saja=json_saja, **kw)


def test_ringkasan_awan_sudah_jadi_gagal_di_bab_tidak_menahan_rapat(tmp_path):
    from test_antrean import PemisahPalsu, TranskriptorPalsu

    class LokalMati(LokalPalsu):
        def tanya(self, *a, **k):
            raise AITidakTersedia("[WinError 10061] ditolak")

    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    rid = simpan.buat_rapat("Rapat", datetime(2026, 10, 25, 8, 0)).id
    simpan.selesaikan_rekaman(rid, 30.0)
    simpan.tutup()
    catatan = []
    antrean = Antrean(db, folder, lambda: TranskriptorPalsu(catatan), lambda: PemisahPalsu(catatan),
                      lambda: AIGabungan(AwanSebagian(catatan), LokalMati()))
    antrean.tambah(rid)
    antrean.kerjakan_satu()
    simpan = Penyimpanan(db, folder)
    baris, ada, bab = simpan.ambil_antrean(rid), simpan.daftar_ringkasan(rid), simpan.ambil_bab(rid)
    simpan.tutup()
    assert baris["status"] == "selesai" and ada, "ringkasan sudah jadi, rapat tidak ditahan"
    assert not bab and "Gemini gagal (Gemini menolak permintaan (kode 503)" in baris["hasil"]["catatan_awan"]
    j = Jembatan(db, folder, antrean=antrean, buat_ai=LokalPalsu)
    assert "kode 503" in j.ambil_rapat(rid)["catatan_awan"], "alasan tampil di halaman rapat"


# Kuota Gemini

PESAN_KUOTA_HARIAN = (
    "You exceeded your current quota, please check your plan and billing details. For more information on this error, "
    "head to: https://ai.google.dev/gemini-api/docs/rate-limits. * Quota exceeded for metric: "
    "generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 20, model: gemini-2.5-flash, "
    "description: Generate content requests per day limit exceeded on Free Tier. Please retry in 17h47m21.684944191s.")


def server_429(pesan, berhasil_setelah=None):
    """Server tiruan yang menjawab 429; setelah `berhasil_setelah` kali, menjawab normal."""
    class Batas(GeminiTiruan):
        hitung = 0

        def do_POST(self):
            Batas.hitung += 1
            if berhasil_setelah is not None and Batas.hitung > berhasil_setelah:
                return super().do_POST()
            self.rfile.read(int(self.headers["Content-Length"]))
            isi = json.dumps({"error": {"code": 429, "message": pesan}}).encode()
            self.send_response(429)
            self.send_header("Content-Length", str(len(isi)))
            self.end_headers()
            self.wfile.write(isi)

    server = HTTPServer(("127.0.0.1", 0), Batas)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, Batas, f"http://127.0.0.1:{server.server_port}"


def test_kuota_harian_habis_pesan_ringkas_tanpa_coba_ulang_dan_awan_istirahat():
    server, Batas, alamat = server_429(PESAN_KUOTA_HARIAN)
    try:
        with pytest.raises(AITidakTersedia) as e:
            AIGemini("gemini-2.5-flash", KUNCI, alamat, jeda=(0, 0)).tanya("s", "i")
    finally:
        server.shutdown()
    pesan = str(e.value)
    assert Batas.hitung == 1, "kuota harian: menunggu tidak ada gunanya, jangan dicoba ulang"
    assert "Kuota harian jalur gratis Gemini habis (20 permintaan per hari untuk gemini-2.5-flash)" in pesan
    assert "17 jam 47 menit" in pesan and "http" not in pesan, "pesan ringkas, tanpa tautan"
    assert penyedia.awan_istirahat() == pesan
    # Sesudah itu rapat berikutnya langsung memakai AI laptop tanpa membuang waktu dan kuota
    kunci.simpan(penyedia.NAMA_KUNCI_GEMINI, KUNCI)
    pengaturan.simpan({"penyedia": "gemini", "awan_dikonfirmasi": True})
    ai = penyedia.buat_ai()
    assert isinstance(ai, AIGabungan) and not ai.memakai_awan and "Kuota harian" in ai.catatan


def test_batas_per_menit_ditunggu_sebentar_lalu_berhasil():
    server, Batas, alamat = server_429("Resource exhausted. Please retry in 0.05s.", berhasil_setelah=1)
    try:
        assert AIGemini("gemini-2.5-flash", KUNCI, alamat, jeda=(0, 0)).tanya("s", "i") == "ini ringkasan. Selesai."
    finally:
        server.shutdown()
    assert Batas.hitung == 2 and penyedia.awan_istirahat() == ""


def test_jeda_dari_google_terlalu_lama_tidak_ditunggu():
    server, Batas, alamat = server_429("Too many requests. Please retry in 120s.")
    try:
        with pytest.raises(AITidakTersedia, match="membatasi jumlah permintaan"):
            AIGemini("gemini-2.5-flash", KUNCI, alamat, jeda=(0, 0)).tanya("s", "i")
    finally:
        server.shutdown()
    assert Batas.hitung == 1 and penyedia.awan_istirahat() == "", "bukan kuota harian: awan tidak diistirahatkan"


def test_kuota_harian_tanpa_keterangan_jam_tetap_tidak_dicoba_ulang():
    pesan = PESAN_KUOTA_HARIAN.split(" Please retry")[0]
    server, Batas, alamat = server_429(pesan)
    try:
        with pytest.raises(AITidakTersedia, match="Kuota harian"):
            AIGemini("gemini-2.5-flash", KUNCI, alamat, jeda=(0, 0)).tanya("s", "i")
    finally:
        server.shutdown()
    assert Batas.hitung == 1 and penyedia.awan_istirahat(), "kuota harian: tidak dicoba ulang, awan diistirahatkan"


# Layanan awan lain: OpenAI, DeepSeek, Qwen, OpenRouter, Groq, Mistral, dan alamat buatan sendiri

class OpenAITiruan(BaseHTTPRequestHandler):
    mode = "normal"
    diterima = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        OpenAITiruan.diterima.append({"path": self.path, "otorisasi": self.headers.get("Authorization"), "badan": data})
        if OpenAITiruan.mode in ("401", "402", "429"):
            isi = json.dumps({"error": {"message": f"salah: {KUNCI_SK}"}}).encode()
            self.send_response(int(OpenAITiruan.mode))
            self.send_header("Content-Length", str(len(isi)))
            self.end_headers()
            self.wfile.write(isi)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        bagian = [{"choices": [{"delta": {"reasoning_content": "mikir dulu"}}]},
                  {"choices": [{"delta": {"content": "Halo, "}}]},
                  {"choices": [{"delta": {"content": "ini ringkasan."}}]},
                  {"choices": [], "usage": {"prompt_tokens": 90, "completion_tokens": 20}}]
        for b in bagian:
            self.wfile.write(b"data: " + json.dumps(b).encode() + b"\n\n")
            self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n")


KUNCI_SK = "sk-" + "a1B2" * 9


@pytest.fixture
def openai_tiruan():
    server = HTTPServer(("127.0.0.1", 0), OpenAITiruan)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    OpenAITiruan.diterima, OpenAITiruan.mode = [], "normal"
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_openai_kompatibel_mengalir_memakai_header_dan_mengabaikan_pikiran(openai_tiruan):
    ai = AIOpenAI("deepseek", kunci_api=KUNCI_SK, alamat=openai_tiruan, jeda=())
    potongan = []
    hasil = ai.tanya("sistem", "isi", aliran=potongan.append)
    assert hasil == "Halo, ini ringkasan." and potongan == ["Halo, ", "ini ringkasan."]
    kiriman = OpenAITiruan.diterima[0]
    assert kiriman["path"] == "/chat/completions" and kiriman["otorisasi"] == f"Bearer {KUNCI_SK}"
    assert kiriman["badan"]["model"] == "deepseek-flash" and kiriman["badan"]["stream"] is True
    assert KUNCI_SK not in kiriman["path"], "kunci tidak ikut di alamat"
    assert ai.statistik["token_masuk"] == 90 and ai.model == "awan:deepseek:deepseek-flash"


def test_openai_kompatibel_json_saja_menambah_petunjuk_di_perintah(openai_tiruan):
    AIOpenAI("openai", kunci_api=KUNCI_SK, alamat=openai_tiruan, jeda=()).tanya("sistem", "isi", json_saja=True)
    assert "JSON" in OpenAITiruan.diterima[0]["badan"]["messages"][0]["content"]


@pytest.mark.parametrize("kode,kata", [("401", "Kunci ditolak"), ("402", "Saldo"), ("429", "membatasi")])
def test_openai_kompatibel_galat_jelas_dan_tanpa_kunci(openai_tiruan, kode, kata):
    OpenAITiruan.mode = kode
    with pytest.raises(AITidakTersedia) as e:
        AIOpenAI("qwen", kunci_api=KUNCI_SK, alamat=openai_tiruan, jeda=()).tanya("s", "i")
    assert kata in str(e.value) and KUNCI_SK not in str(e.value) and "Qwen" in str(e.value)


def test_alamat_layanan_dikunci_ke_host_resmi():
    with pytest.raises(ValueError):
        AIOpenAI("deepseek", kunci_api=KUNCI_SK, alamat="https://jahat.example")
    with pytest.raises(ValueError):
        AIOpenAI("lainnya", kunci_api=KUNCI_SK)  # alamat belum diisi
    assert alamat_layanan("deepseek") == "https://api.deepseek.com"
    assert set(LAYANAN) >= {"gemini", "openai", "deepseek", "qwen", "openrouter", "groq", "mistral", "lainnya"}


@pytest.mark.parametrize("alamat,sah", [
    ("https://llm.contoh.id/v1", True), ("http://llm.contoh.id/v1", False), ("https://127.0.0.1/v1", False),
    ("https://192.168.1.5/v1", False), ("https://localhost/v1", False), ("https://pengguna:sandi@llm.contoh.id", False),
    ("https://nas.local/v1", False), ("ftp://llm.contoh.id", False), ("https://llm.contoh.id/v1?kunci=1", False)])
def test_alamat_buatan_sendiri_harus_https_dan_situs_publik(alamat, sah):
    assert (alamat_lainnya_valid(alamat) is not None) is sah


def test_pilih_layanan_per_layanan_perlu_kunci_dan_persetujuan_sendiri(jembatan):
    assert "kunci" in jembatan.pilih_penyedia("deepseek")["pesan"]
    jembatan.simpan_kunci("deepseek", KUNCI_SK)
    jembatan.simpan_kunci("gemini", KUNCI)
    hasil = jembatan.pilih_penyedia("deepseek")
    assert hasil["perlu_konfirmasi"] is True and hasil["nama"] == "DeepSeek"
    assert jembatan.pilih_penyedia("deepseek", konfirmasi=True)["aktif"] is True
    jembatan.pilih_penyedia("gemini", konfirmasi=True)
    # persetujuan DeepSeek tidak berlaku untuk layanan lain, dan sebaliknya
    assert jembatan.pilih_penyedia("lokal")["ok"] and jembatan.pilih_penyedia("deepseek")["aktif"] is True
    assert pengaturan.baca()["awan_setuju"] == ["deepseek", "gemini"]
    jembatan.hapus_kunci("deepseek")
    assert pengaturan.baca()["penyedia"] == "lokal" and jembatan.pilih_penyedia("openai")["ok"] is False


def test_kunci_layanan_lain_tidak_pernah_keluar_dari_jembatan(jembatan):
    keluaran = [jembatan.simpan_kunci("qwen", KUNCI_SK), jembatan.status_awan(), jembatan.ambil_pengaturan(),
                jembatan.pilih_penyedia("qwen", True), jembatan.atur_model_layanan("qwen", "qwen-max")]
    assert KUNCI_SK not in json.dumps(keluaran) and KUNCI_SK not in json.dumps(pengaturan.baca())
    assert pengaturan.baca()["model_layanan"] == {"qwen": "qwen-max"}
    assert jembatan.atur_model_layanan("qwen", "nama dengan spasi")["ok"] is False
    assert jembatan.simpan_kunci("tidak-ada", KUNCI_SK)["ok"] is False


def test_alamat_lainnya_mengganti_alamat_membatalkan_persetujuan(jembatan):
    assert jembatan.atur_alamat_lainnya("http://llm.contoh.id/v1")["ok"] is False
    assert jembatan.atur_alamat_lainnya("https://llm.contoh.id/v1/")["ok"] is True
    jembatan.simpan_kunci("lainnya", KUNCI_SK)
    jembatan.atur_model_layanan("lainnya", "model-saya")
    assert jembatan.pilih_penyedia("lainnya", True)["aktif"] is True
    jembatan.atur_alamat_lainnya("https://llm-lain.contoh.id/v1")
    assert pengaturan.baca()["penyedia"] == "lokal" and "lainnya" not in pengaturan.baca()["awan_setuju"]
    assert pengaturan.baca()["alamat_lainnya"] == "https://llm-lain.contoh.id/v1"


def test_rapat_rahasia_tidak_pernah_ke_layanan_lain(jembatan):
    jembatan.simpan_kunci("deepseek", KUNCI_SK)
    jembatan.pilih_penyedia("deepseek", True)
    ai = penyedia.buat_ai()
    assert isinstance(ai, AIGabungan) and ai.memakai_awan and ai.model.startswith("awan:deepseek:")
    ai.hanya_lokal()
    assert not ai.memakai_awan


def test_uji_koneksi_memakai_teks_tetap_dan_melaporkan_hasil(jembatan, openai_tiruan, monkeypatch):
    jembatan.simpan_kunci("openai", KUNCI_SK)
    asli = AIOpenAI.__init__
    monkeypatch.setattr(AIOpenAI, "__init__", lambda self, kode, **kw: asli(self, kode, alamat=openai_tiruan, **kw))
    hasil = jembatan.uji_koneksi("openai")
    assert hasil["ok"] and "OpenAI" in hasil["pesan"]
    assert OpenAITiruan.diterima[0]["badan"]["messages"][1]["content"] == "Balas hanya dengan kata: siap"
    OpenAITiruan.mode = "401"
    assert jembatan.uji_koneksi("openai")["ok"] is False


def test_nama_sumber_layanan_awan():
    assert nama_sumber("awan:deepseek:deepseek-flash") == "DeepSeek di awan: deepseek-flash"
    assert nama_sumber("awan:openrouter:deepseek/deepseek-chat") == "OpenRouter di awan: deepseek/deepseek-chat"


@pytest.mark.parametrize("kunci_bentuk", ["sk-or-v1-" + "a" * 40, "gsk_" + "Ab1" * 14, "sk-" + "a1B2" * 9])
def test_pembersih_mengenali_bentuk_kunci_layanan_lain(kunci_bentuk):
    assert kunci_bentuk not in kunci.bersihkan(f"galat {kunci_bentuk} selesai")


def test_catatan_awan_gagal_tidak_memuat_titik_ganda_sebelum_tanda_kurung():
    """Alasan dari layanan sering berakhir titik; dibungkus tanda kurung jadinya '.).' dan terbaca janggal."""
    from notula.penyedia import AIGabungan

    class Awan:
        nama_layanan = "Layanan Uji"

    g = AIGabungan(Awan(), object())
    g._jatuh(AITidakTersedia("Kuota habis. Coba lagi nanti. "))
    assert g.catatan == "Layanan Uji gagal (Kuota habis. Coba lagi nanti). Dipakai AI di laptop."
    assert ".)" not in g.catatan
