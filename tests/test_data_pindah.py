"""Cadangan, pemulihan, dan pemindahan data, serta adapter Claude (Anthropic) dengan server tiruan."""

import hashlib
import json
import shutil
import sqlite3
import threading
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from notula import data_pindah, kunci, lokasi, pengaturan, penyedia
from notula.ai_lokal import AITidakTersedia
from notula.jembatan import Jembatan, nama_sumber
from notula.layanan import AIAnthropic
from notula.penyimpanan import Penyimpanan, Segmen


def buat_data(folder, daftar):
    """Database + folder suara contoh. daftar: [(judul, jam)]."""
    folder = Path(folder)
    db, rekaman = folder / "data" / "notula.db", folder / "data" / "rekaman"
    s = Penyimpanan(db, rekaman)
    for judul, jam in daftar:
        r = s.buat_rapat(judul, datetime(2026, 10, 25, jam, 0))
        r.folder.mkdir(parents=True, exist_ok=True)
        (r.folder / "mikrofon.wav").write_bytes(b"RIFF" + bytes(2000))
        s.selesaikan_rekaman(r.id, 60.0)
        s.simpan_segmen(r.id, [Segmen(0.0, 2.0, "mikrofon", "Pembicara 1", f"Isi {judul}")])
        s.simpan_ringkasan(r.id, "ringkasan-umum", f"Ringkasan {judul}", "qwen")
        s.tambah_momen(r.id, 5.0, "catatan", "penting")
        s.atur_nama(r.id, "Pembicara 1", "Budi")
        s.simpan_notulen(r.id, f"Notulen {judul}")
        s.tandai_tugas(r.id, "Kirim undangan")
    s.tutup()
    return db, rekaman


def isi(db):
    c = sqlite3.connect(db)
    try:
        return {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for t in ("rapat", "segmen", "ringkasan", "momen", "nama_pembicara", "notulen", "tugas_selesai")}
    finally:
        c.close()


def sidik(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def test_pindahkan_menyalin_yang_baru_melewati_yang_sama_dan_tidak_mengubah_data_lama(tmp_path):
    lama_db, lama_rek = buat_data(tmp_path / "lama", [("Rapat A", 9), ("Rapat B", 10)])
    baru_db, baru_rek = buat_data(tmp_path / "baru", [("Rapat A", 9)])  # sama dengan A: dilewati
    sebelum = sidik(lama_db)
    ringkas = data_pindah.pratinjau_pemindahan(lama_db, baru_db)
    assert (ringkas["baru"], ringkas["dilewati"]) == (1, 1)
    hasil = data_pindah.pindahkan(lama_db, baru_db, baru_rek)
    assert hasil["baru"] == 1
    assert isi(baru_db) == {"rapat": 2, "segmen": 2, "ringkasan": 2, "momen": 2, "nama_pembicara": 2, "notulen": 2, "tugas_selesai": 2}
    s = Penyimpanan(baru_db, baru_rek)
    b = [r for r in s.daftar_rapat() if r.judul == "Rapat B"][0]
    assert s.ambil_segmen(b.id)[0].teks == "Isi Rapat B" and s.ambil_ringkasan(b.id, "ringkasan-umum")["isi"] == "Ringkasan Rapat B"
    assert (b.folder / "mikrofon.wav").exists(), "folder suara ikut disalin"
    s.tutup()
    assert sidik(lama_db) == sebelum and (lama_rek / b.folder.name / "mikrofon.wav").exists(), "data lama tidak diubah"
    assert list((baru_db.parent / "cadangan").glob("notula-vsebelum-pindah-*.db")), "cadangan dibuat sebelum penggabungan"
    assert data_pindah.pratinjau_pemindahan(lama_db, baru_db)["baru"] == 0, "dipindah dua kali tidak menggandakan"


def test_pemindahan_gagal_di_tengah_dibatalkan_dan_folder_dibuang(tmp_path, monkeypatch):
    lama_db, _ = buat_data(tmp_path / "lama", [("Rapat A", 9), ("Rapat B", 10)])
    baru_db, baru_rek = buat_data(tmp_path / "baru", [("Rapat Z", 8)])
    asli, panggilan = shutil.copytree, []

    def gagal_kedua(a, b, *x, **k):
        panggilan.append(b)
        if len(panggilan) == 2:
            raise OSError("disk penuh")
        return asli(a, b, *x, **k)

    monkeypatch.setattr(shutil, "copytree", gagal_kedua)
    with pytest.raises(OSError):
        data_pindah.pindahkan(lama_db, baru_db, baru_rek)
    assert isi(baru_db)["rapat"] == 1, "database kembali seperti semula"
    assert not panggilan[0].exists(), "folder suara yang sempat disalin dibuang"


def test_pemindahan_menolak_berkas_asing_dan_versi_berbeda(tmp_path):
    baru_db, _ = buat_data(tmp_path / "baru", [("Z", 8)])
    palsu = tmp_path / "bukan.db"
    palsu.write_bytes(b"ini bukan database")
    with pytest.raises(ValueError):
        data_pindah.pratinjau_pemindahan(palsu, baru_db)
    lama_db, _ = buat_data(tmp_path / "lama", [("A", 9)])
    c = sqlite3.connect(lama_db)
    c.execute("PRAGMA user_version = 2")
    c.commit()
    c.close()
    with pytest.raises(ValueError, match="versi"):
        data_pindah.pratinjau_pemindahan(lama_db, baru_db)


def siapkan_konfigurasi(folder):
    (folder / "template").mkdir(parents=True)
    (folder / "glosarium.txt").write_text("# kamus\nPRK | | pe er ka\n", encoding="utf-8")
    (folder / "template" / "notulen.md").write_text("isi template", encoding="utf-8")


def test_cadangan_lalu_pulihkan_mengembalikan_data_tanpa_persetujuan_awan(tmp_path):
    db, rek = buat_data(tmp_path / "data1", [("Rapat A", 9), ("Rapat B", 10)])
    konf = tmp_path / "konf"
    siapkan_konfigurasi(konf)
    pengaturan.simpan({"nama_pemilik": "Rangga", "penyedia": "deepseek", "awan_setuju": ["deepseek"], "tema": "gelap"})
    zip_ = tmp_path / "cadangan.zip"
    hasil = data_pindah.buat_cadangan(db, zip_, pengaturan.FILE_PENGATURAN, konf)
    assert hasil["jumlah_rapat"] == 2
    isi_zip = json.loads(zipfile.ZipFile(zip_).read("pengaturan.json"))
    assert "penyedia" not in isi_zip and "awan_setuju" not in isi_zip and isi_zip["nama_pemilik"] == "Rangga"
    s = Penyimpanan(db, rek)
    s.hapus_rapat(s.daftar_rapat()[0].id)
    s.tutup()
    assert isi(db)["rapat"] == 1
    pengaturan.simpan({"nama_pemilik": "Orang Lain", "penyedia": "lokal", "awan_setuju": []})
    (konf / "glosarium.txt").write_text("berubah", encoding="utf-8")
    data_pindah.pulihkan(db, zip_, pengaturan.FILE_PENGATURAN, konf)
    assert isi(db)["rapat"] == 2
    atur = pengaturan.baca()
    assert atur["nama_pemilik"] == "Rangga" and atur["tema"] == "gelap"
    assert atur["penyedia"] == "lokal" and atur["awan_setuju"] == [], "persetujuan privasi tidak ikut dipulihkan"
    assert "PRK" in (konf / "glosarium.txt").read_text(encoding="utf-8") and (konf / "glosarium.txt.bak").exists()
    assert list((db.parent / "cadangan").glob("*sebelum-pulihkan*.db")), "data sebelum pemulihan disimpan dulu"


def test_cadangan_tidak_membawa_kunci_atau_suara(tmp_path):
    db, _ = buat_data(tmp_path / "d", [("A", 9)])
    kunci.simpan("deepseek", "sk-" + "a1B2" * 9)
    konf = tmp_path / "konf"
    siapkan_konfigurasi(konf)
    z = tmp_path / "c.zip"
    data_pindah.buat_cadangan(db, z, pengaturan.FILE_PENGATURAN, konf)
    semua = b"".join(zipfile.ZipFile(z).read(n) for n in zipfile.ZipFile(z).namelist())
    assert b"a1B2a1B2" not in semua and not any(n.endswith(".wav") for n in zipfile.ZipFile(z).namelist())


@pytest.mark.parametrize("mode", ["bukan_zip", "tanpa_info", "aplikasi_lain", "skema_baru"])
def test_cadangan_tidak_valid_ditolak(tmp_path, mode):
    z = tmp_path / "x.zip"
    if mode == "bukan_zip":
        z.write_bytes(b"teks biasa")
    else:
        db, _ = buat_data(tmp_path / "d", [("A", 9)])
        with zipfile.ZipFile(z, "w") as f:
            f.write(db, "notula.db")
            if mode != "tanpa_info":
                f.writestr("info.json", json.dumps({"aplikasi": "Lain" if mode == "aplikasi_lain" else "Simak",
                                                    "versi_skema": 99 if mode == "skema_baru" else 3}))
    with pytest.raises(ValueError):
        data_pindah.periksa_cadangan(z)


class JendelaPalsu:
    def __init__(self, hasil):
        self.hasil = hasil

    def create_file_dialog(self, *a, **k):
        return self.hasil


def jembatan_dari(tmp_path, nama="j"):
    db, rek = buat_data(tmp_path / nama, [("Rapat A", 9)])
    return Jembatan(db, rek), db, rek


def test_jembatan_dua_langkah_dan_menolak_saat_sibuk(tmp_path, monkeypatch):
    monkeypatch.setattr(lokasi, "KONFIGURASI", tmp_path / "konf")
    siapkan_konfigurasi(tmp_path / "konf")
    j, db, rek = jembatan_dari(tmp_path)
    j._jendela = JendelaPalsu(str(tmp_path / "hasil.zip"))
    cad = j.buat_cadangan_data()
    assert cad["ok"] and cad["jumlah_rapat"] == 1 and (tmp_path / "hasil.zip").exists()
    assert j.pulihkan_cadangan()["ok"] is False, "tanpa memilih berkas dulu, tidak ada yang diganti"
    j._jendela = JendelaPalsu(str(tmp_path / "hasil.zip"))
    pilih = j.pilih_cadangan()
    assert pilih["ok"] and pilih["jumlah_rapat"] == 1
    monkeypatch.setattr(j, "sedang_merekam", lambda: True)
    assert "merekam" in j.pulihkan_cadangan()["pesan"]
    monkeypatch.setattr(j, "sedang_merekam", lambda: False)
    assert j.pulihkan_cadangan()["ok"] is True
    j._jendela = JendelaPalsu(None)
    assert j.pilih_cadangan()["batal"] is True and j.buat_cadangan_data()["batal"] is True


def test_jembatan_pindahkan_data_lama(tmp_path):
    lama_db, _ = buat_data(tmp_path / "lama", [("Rapat A", 9), ("Rapat Tua", 7)])
    j, db, rek = jembatan_dari(tmp_path, "baru")
    j._jendela = JendelaPalsu(str(lama_db))
    p = j.pilih_data_lama()
    assert p["ok"] and (p["baru"], p["dilewati"]) == (1, 1)
    h = j.pindahkan_data_lama()
    assert h["ok"] and h["baru"] == 1 and isi(db)["rapat"] == 2
    assert j.pindahkan_data_lama()["ok"] is False, "izin hanya berlaku sekali"


# ---------- Claude (Anthropic) ----------

KUNCI_AN = "sk-ant-" + "Zz9y" * 8


class AnthropicTiruan(BaseHTTPRequestHandler):
    mode = "normal"
    diterima = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        AnthropicTiruan.diterima.append({"path": self.path, "kunci": self.headers.get("x-api-key"),
                                         "versi": self.headers.get("anthropic-version"), "badan": data,
                                         "bearer": self.headers.get("Authorization")})
        if AnthropicTiruan.mode == "401":
            isi_ = json.dumps({"type": "error", "error": {"message": f"kunci salah {KUNCI_AN}"}}).encode()
            self.send_response(401)
            self.send_header("Content-Length", str(len(isi_)))
            self.end_headers()
            self.wfile.write(isi_)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        kejadian = [{"type": "message_start", "message": {"usage": {"input_tokens": 77}}},
                    {"type": "content_block_delta", "delta": {"type": "thinking_delta", "thinking": "mikir"}},
                    {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Halo, "}},
                    {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "ini ringkasan."}},
                    {"type": "message_delta", "usage": {"output_tokens": 12}}, {"type": "message_stop"}]
        for k in kejadian:
            self.wfile.write(f"event: {k['type']}\ndata: {json.dumps(k)}\n\n".encode())
            self.wfile.flush()


@pytest.fixture
def anthropic():
    server = HTTPServer(("127.0.0.1", 0), AnthropicTiruan)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    AnthropicTiruan.diterima, AnthropicTiruan.mode = [], "normal"
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_claude_mengalir_dengan_header_anthropic_dan_mengabaikan_pikiran(anthropic):
    ai = AIAnthropic("claude", kunci_api=KUNCI_AN, alamat=anthropic, jeda=())
    potongan = []
    assert ai.tanya("sistem", "isi", aliran=potongan.append) == "Halo, ini ringkasan." and potongan == ["Halo, ", "ini ringkasan."]
    k = AnthropicTiruan.diterima[0]
    assert k["path"] == "/v1/messages" and k["kunci"] == KUNCI_AN and k["versi"] == "2023-06-01" and k["bearer"] is None
    assert k["badan"]["system"] == "sistem" and k["badan"]["messages"] == [{"role": "user", "content": "isi"}]
    assert k["badan"]["model"] == "claude-haiku-5-5" and k["badan"]["stream"] is True and k["badan"]["max_tokens"] >= 4096
    assert ai.statistik["token_masuk"] == 77 and ai.statistik["token_keluar"] == 12 and ai.model == "awan:claude:claude-haiku-5-5"


def test_claude_galat_jelas_tanpa_kunci(anthropic):
    AnthropicTiruan.mode = "401"
    with pytest.raises(AITidakTersedia) as e:
        AIAnthropic("claude", kunci_api=KUNCI_AN, alamat=anthropic, jeda=()).tanya("s", "i")
    assert "Kunci ditolak" in str(e.value) and KUNCI_AN not in str(e.value) and "Claude" in str(e.value)


def test_claude_alamat_dikunci_dan_jenis_tidak_tertukar():
    with pytest.raises(ValueError):
        AIAnthropic("claude", kunci_api=KUNCI_AN, alamat="https://jahat.example")
    with pytest.raises(ValueError):
        AIAnthropic("deepseek", kunci_api=KUNCI_AN)  # DeepSeek berbentuk OpenAI
    from notula.layanan import AIOpenAI
    with pytest.raises(ValueError):
        AIOpenAI("claude", kunci_api=KUNCI_AN)


def test_pilih_claude_perlu_kunci_dan_buat_ai_memakai_adapter_anthropic(tmp_path):
    j = Jembatan(tmp_path / "a.db", tmp_path / "rek")
    assert any(x["kode"] == "claude" for x in j.status_awan()["layanan"])
    assert "kunci" in j.pilih_penyedia("claude")["pesan"]
    j.simpan_kunci("claude", KUNCI_AN)
    assert j.pilih_penyedia("claude", True)["aktif"] is True
    ai = penyedia.buat_ai()
    assert ai.memakai_awan and isinstance(ai._awan, AIAnthropic)
    assert nama_sumber("awan:claude:claude-haiku-5-5") == "Claude (Anthropic) di awan: claude-haiku-5-5"


def test_uji_koneksi_claude(tmp_path, anthropic, monkeypatch):
    j = Jembatan(tmp_path / "a.db", tmp_path / "rek")
    j.simpan_kunci("claude", KUNCI_AN)
    asli = AIAnthropic.__init__
    monkeypatch.setattr(AIAnthropic, "__init__", lambda self, kode, **kw: asli(self, kode, **dict(kw, alamat=anthropic)))
    assert j.uji_koneksi("claude")["ok"] is True
    AnthropicTiruan.mode = "401"
    h = j.uji_koneksi("claude")
    assert h["ok"] is False and KUNCI_AN not in h["pesan"]
