"""Transkrip lewat Deepgram: bentuk permintaan, opt-out data, pembacaan utterances, aturan Rahasia, dan pengaturan.

Server tiruan di komputer sendiri; tidak ada permintaan ke internet."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from notula import kunci, pengaturan, transkrip_awan
from notula.ai_lokal import AITidakTersedia
from notula.jembatan import Jembatan
from notula.layanan import LAYANAN, LAYANAN_SUARA, alamat_layanan, nama_layanan
from notula.transkrip_awan import TranskriptorAwan, TranskriptorDeepgram, jalur_listen, suara_boleh
from notula.transkripsi import Transkriptor
from test_transkrip_awan import LokalPalsu, tulis_wav

KUNCI = "dg" + "Xy7" * 13


class DeepgramTiruan(BaseHTTPRequestHandler):
    mode = "normal"
    diterima = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        badan = self.rfile.read(int(self.headers["Content-Length"]))
        DeepgramTiruan.diterima.append({"path": self.path, "otorisasi": self.headers.get("Authorization"),
                                        "jenis": self.headers.get("Content-Type"), "badan": badan})
        kode = {"401": 401, "402": 402, "403": 403, "413": 413, "429": 429}.get(DeepgramTiruan.mode, 200)
        if kode != 200:
            isi = json.dumps({"err_code": "X", "err_msg": f"kunci salah {KUNCI}"}).encode()
        elif DeepgramTiruan.mode == "tanpa_utterances":
            isi = json.dumps({"results": {"channels": [{"alternatives": [{"transcript": "Satu kalimat utuh."}]}]}}).encode()
        elif DeepgramTiruan.mode == "rusak":
            isi = json.dumps({"results": None}).encode()
        else:
            isi = json.dumps({"metadata": {}, "results": {
                "channels": [{"alternatives": [{"transcript": "Selamat pagi.", "words": []}]}],
                "utterances": [{"start": 1.0, "end": 2.5, "confidence": 0.9, "transcript": "Selamat pagi.", "words": []},
                               {"start": 3.0, "end": 4.0, "confidence": 0.1, "transcript": "   ", "words": []}]}}).encode()
        self.send_response(kode)
        self.send_header("Content-Length", str(len(isi)))
        self.end_headers()
        self.wfile.write(isi)


@pytest.fixture
def dg():
    server = HTTPServer(("127.0.0.1", 0), DeepgramTiruan)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    DeepgramTiruan.diterima, DeepgramTiruan.mode = [], "normal"
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def deepgram(alamat, tmp_path, **kw):
    return TranskriptorDeepgram("deepgram", folder_model=tmp_path, petunjuk=kw.pop("petunjuk", ""), kunci_api=KUNCI,
                                alamat=alamat, jeda=(), **kw)


def parameter(kiriman):
    return parse_qs(urlparse(kiriman["path"]).query)


def test_permintaan_membawa_opt_out_kunci_di_header_dan_audio_ogg_mentah(tmp_path, dg):
    t = deepgram(dg, tmp_path)
    t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 5), "mikrofon", "Rangga")
    k = DeepgramTiruan.diterima[0]
    p = parameter(k)
    assert urlparse(k["path"]).path == "/v1/listen"
    assert p["mip_opt_out"] == ["true"], "opt-out data wajib di setiap permintaan"
    assert p["model"] == ["nova-3"] and p["language"] == ["id"] and p["smart_format"] == ["true"] and p["utterances"] == ["true"]
    assert "diarize" not in p, "pemisahan pembicara tetap di Simak"
    assert k["otorisasi"] == f"Token {KUNCI}" and k["jenis"] == "audio/ogg"
    assert k["badan"][:4] == b"OggS" and len(k["badan"]) < 200_000


def test_opt_out_tidak_bisa_ditimpa_parameter_lain():
    assert parse_qs(urlparse(jalur_listen({"model": "nova-3", "mip_opt_out": "false"})).query)["mip_opt_out"] == ["true"]
    assert "mip_opt_out=true" in jalur_listen({})


def test_utterances_menjadi_segmen_dengan_waktu_bergeser_dan_kalimat_kosong_dibuang(tmp_path, dg):
    t = deepgram(dg, tmp_path, detik_potong=10)
    hasil = t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 25), "mikrofon", "Rangga")
    assert [round(s.mulai) for s in hasil] == [1, 11, 21], "waktu potongan ditambah offset potongan"
    assert all(round(s.selesai - s.mulai, 1) == 1.5 for s in hasil) and (hasil[0].mulai, hasil[0].selesai) == (1.0, 2.5)
    assert all(s.teks == "Selamat pagi." and s.sumber == "mikrofon" and s.pembicara == "Rangga" for s in hasil)
    assert len(DeepgramTiruan.diterima) == 3


def test_tanpa_utterances_satu_segmen_per_potongan_dari_transkrip(tmp_path, dg):
    DeepgramTiruan.mode = "tanpa_utterances"
    t = deepgram(dg, tmp_path, detik_potong=10)
    hasil = t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 8), "sistem", "Peserta online")
    assert len(hasil) == 1 and hasil[0].teks == "Satu kalimat utuh." and hasil[0].mulai == 0.0 and round(hasil[0].selesai) == 8


def test_jalur_hening_tidak_dikirim(tmp_path, dg):
    t = deepgram(dg, tmp_path)
    assert t.transkrip_jalur(tulis_wav(tmp_path / "h.wav", 20, hening=True), "sistem", "Sistem") == []
    assert DeepgramTiruan.diterima == []


def test_bahasa_dari_pengaturan_multi_dan_id_bawaan(tmp_path, dg):
    assert deepgram(dg, tmp_path).bahasa_suara == "id"
    pengaturan.simpan({"bahasa_deepgram": "multi"})
    t = deepgram(dg, tmp_path)
    t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 3), "mikrofon", "R")
    assert parameter(DeepgramTiruan.diterima[0])["language"] == ["multi"]
    pengaturan.simpan({"bahasa_deepgram": "klingon"})
    assert deepgram(dg, tmp_path).bahasa_suara == "id", "pengaturan rusak jatuh ke id"
    with pytest.raises(ValueError):
        deepgram(dg, tmp_path, bahasa_suara="klingon")


def test_keyterm_dari_glosarium_satu_per_istilah_dan_dibatasi(tmp_path, dg):
    t = deepgram(dg, tmp_path, petunjuk="Dana Sentosa, PRK, Marlina Lina, PRK")
    t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 3), "mikrofon", "R")
    assert parameter(DeepgramTiruan.diterima[0])["keyterm"] == ["Dana Sentosa", "PRK", "Marlina Lina"]
    DeepgramTiruan.diterima.clear()
    deepgram(dg, tmp_path).transkrip_jalur(tulis_wav(tmp_path / "b.wav", 3), "mikrofon", "R")
    assert "keyterm" not in parameter(DeepgramTiruan.diterima[0])
    banyak = ", ".join(f"Istilah{i}" for i in range(120))
    assert len(transkrip_awan._keyterm(banyak)) == transkrip_awan.MAKS_KEYTERM


@pytest.mark.parametrize("mode,arti", [("401", "Kunci ditolak"), ("402", "Saldo"), ("403", "Akses ditolak"),
                                       ("413", "terlalu besar"), ("429", "membatasi")])
def test_galat_dipetakan_dan_kunci_tidak_bocor(tmp_path, dg, mode, arti):
    DeepgramTiruan.mode = mode
    t = deepgram(dg, tmp_path)
    with pytest.raises(AITidakTersedia) as e:
        t._potongan_awan(_ogg(tmp_path), 0.0, 3.0, "mikrofon", "R", KUNCI, "")
    pesan = str(e.value)
    assert "Deepgram" in pesan and arti in pesan and KUNCI not in pesan


def _ogg(tmp_path):
    from notula.transkrip_awan import potong_audio
    (tmp_path / "o").mkdir(exist_ok=True)
    return potong_audio(tulis_wav(tmp_path / "o.wav", 3), tmp_path / "o", 10)[0][0]


def test_jawaban_rusak_menjadi_galat_terbaca(tmp_path, dg):
    DeepgramTiruan.mode = "rusak"
    with pytest.raises(AITidakTersedia, match="tidak bisa dibaca"):
        deepgram(dg, tmp_path)._potongan_awan(_ogg(tmp_path), 0.0, 3.0, "mikrofon", "R", KUNCI, "")


def test_awan_gagal_pindah_ke_laptop_tanpa_membocorkan_kunci(tmp_path, dg, monkeypatch):
    DeepgramTiruan.mode = "401"
    monkeypatch.setattr(Transkriptor, "transkrip_jalur", LokalPalsu.transkrip_jalur)
    t = deepgram(dg, tmp_path)
    hasil = t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 5), "mikrofon", "Rangga")
    assert [s.teks for s in hasil] == ["dari laptop"] and not t.memakai_awan
    assert "Deepgram gagal" in t.catatan_awan and KUNCI not in t.catatan_awan


def test_rapat_rahasia_tidak_mengirim_apa_pun_dua_lapis(tmp_path, dg, monkeypatch):
    monkeypatch.setattr(Transkriptor, "transkrip_jalur", LokalPalsu.transkrip_jalur)
    t = deepgram(dg, tmp_path)
    t.hanya_lokal()
    assert t.transkrip_jalur(tulis_wav(tmp_path / "a.wav", 5), "mikrofon", "Rangga")[0].teks == "dari laptop"
    with pytest.raises(AITidakTersedia):  # lapis kedua: bahkan dipanggil langsung, tidak ada yang keluar
        t._kirim(_ogg(tmp_path), KUNCI, "")
    assert DeepgramTiruan.diterima == []


def test_alamat_dikunci_ke_deepgram(tmp_path):
    assert alamat_layanan("deepgram") == "https://api.deepgram.com"
    with pytest.raises(ValueError):
        TranskriptorDeepgram("deepgram", folder_model=tmp_path, alamat="https://jahat.example")
    with pytest.raises(ValueError):
        TranskriptorDeepgram("groq", folder_model=tmp_path)


def test_identitas_titik_berubah_bila_bahasa_atau_mesin_lokal_berubah(tmp_path, dg):
    a = deepgram(dg, tmp_path).identitas_titik()
    assert a.startswith("awan:deepgram:nova-3:id:") and deepgram(dg, tmp_path, bahasa_suara="multi").identitas_titik() != a
    assert deepgram(dg, tmp_path, nama_model="small").identitas_titik() != a, "potongan cadangan Whisper ikut kunci titik simpan"
    assert a != TranskriptorAwan("groq", folder_model=tmp_path).identitas_titik()


def test_deepgram_bukan_penyedia_ringkasan():
    assert "deepgram" not in LAYANAN and "deepgram" in LAYANAN_SUARA and nama_layanan("deepgram") == "Deepgram"
    assert transkrip_awan.model_suara("deepgram") == "nova-3" and "deepgram" in transkrip_awan.SUARA


def test_suara_boleh_dan_buat_transkriptor_deepgram():
    assert not suara_boleh()
    pengaturan.simpan({"transkrip_awan": "deepgram", "awan_suara_setuju": ["deepgram"]})
    assert not suara_boleh(), "tanpa kunci"
    kunci.simpan("deepgram", KUNCI)
    assert suara_boleh()
    assert isinstance(transkrip_awan.buat_transkriptor(), TranskriptorDeepgram)
    pengaturan.simpan({"transkrip_awan": "groq", "awan_suara_setuju": ["groq", "deepgram"]})
    kunci.simpan("groq", "gsk_" + "Ab1" * 14)
    assert type(transkrip_awan.buat_transkriptor()) is TranskriptorAwan


@pytest.fixture
def jembatan(tmp_path):
    return Jembatan(tmp_path / "uji.db", tmp_path / "rekaman")


def test_jembatan_kunci_pilih_dan_bahasa_deepgram(jembatan):
    assert "kunci" in jembatan.pilih_transkrip("deepgram")["pesan"]
    keluaran = [jembatan.simpan_kunci("deepgram", KUNCI)]
    assert keluaran[0]["ok"] and kunci.ada("deepgram")
    assert jembatan.pilih_transkrip("deepgram")["perlu_konfirmasi"] is True
    s = jembatan.pilih_transkrip("deepgram", konfirmasi=True)
    assert s["ok"] and s["suara"]["aktif"] and s["suara"]["nama"] == "Deepgram"
    d = [x for x in s["suara"]["layanan"] if x["kode"] == "deepgram"][0]
    assert d["khusus_suara"] is True and d["model_bawaan"] == "nova-3" and d["situs"] and d["catatan"]
    assert s["suara"]["bahasa_deepgram"] == "id"
    assert jembatan.atur_bahasa_suara("multi")["suara"]["bahasa_deepgram"] == "multi"
    assert jembatan.atur_bahasa_suara("klingon")["ok"] is False and pengaturan.baca()["bahasa_deepgram"] == "multi"
    assert "deepgram" not in [x["kode"] for x in jembatan.status_awan()["layanan"]], "bukan pilihan ringkasan"
    assert jembatan.pilih_penyedia("deepgram", True)["ok"] is False
    assert jembatan.atur_model_layanan("deepgram", "nova-3")["ok"] is False
    keluaran += [s, jembatan.status_awan()]
    assert KUNCI not in json.dumps(keluaran) and KUNCI not in json.dumps(pengaturan.baca())
    assert jembatan.hapus_kunci("deepgram")["suara"]["aktif"] is False and pengaturan.baca()["transkrip_awan"] == ""


def test_pengaturan_umum_tidak_bisa_mengubah_bahasa_atau_memaksa_deepgram(jembatan):
    jembatan.simpan_pengaturan({"transkrip_awan": "deepgram", "awan_suara_setuju": ["deepgram"], "bahasa_deepgram": "multi"})
    assert pengaturan.baca()["transkrip_awan"] == "" and pengaturan.baca()["bahasa_deepgram"] == "id"


def test_uji_suara_deepgram_memakai_nada_tetap(jembatan, dg, monkeypatch):
    jembatan.simpan_kunci("deepgram", KUNCI)
    asli = TranskriptorAwan.__init__
    monkeypatch.setattr(TranskriptorAwan, "__init__", lambda self, kode, **kw: asli(self, kode, **dict(kw, alamat=dg)))
    assert jembatan.uji_suara("deepgram")["ok"] is True
    k = DeepgramTiruan.diterima[0]
    assert parameter(k)["mip_opt_out"] == ["true"] and "keyterm" not in parameter(k)
    DeepgramTiruan.mode = "401"
    hasil = jembatan.uji_suara("deepgram")
    assert hasil["ok"] is False and KUNCI not in hasil["pesan"]


def test_identitas_titik_memuat_petunjuk_potongan_dan_model(tmp_path, dg):
    dasar = deepgram(dg, tmp_path).identitas_titik()
    assert deepgram(dg, tmp_path, petunjuk="PRK").identitas_titik() != dasar, "glosarium berubah, potongan lama tidak dipakai"
    assert deepgram(dg, tmp_path, detik_potong=300).identitas_titik() != dasar
    assert deepgram(dg, tmp_path, model="nova-2").identitas_titik() != dasar


class PengalihanTiruan(BaseHTTPRequestHandler):
    tujuan = ""

    def log_message(self, *args):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(302)
        self.send_header("Location", PengalihanTiruan.tujuan)
        self.send_header("Content-Length", "0")
        self.end_headers()


class PenangkapTiruan(BaseHTTPRequestHandler):
    diterima = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        PenangkapTiruan.diterima.append(self.headers.get("Authorization"))
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_POST = do_GET


@pytest.mark.parametrize("kelas,kode", [(TranskriptorDeepgram, "deepgram"), (TranskriptorAwan, "groq")])
def test_pengalihan_ditolak_dan_kunci_tidak_ikut_ke_alamat_lain(tmp_path, kelas, kode):
    tangkap, alih = HTTPServer(("127.0.0.1", 0), PenangkapTiruan), HTTPServer(("127.0.0.1", 0), PengalihanTiruan)
    for s in (tangkap, alih):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    PenangkapTiruan.diterima = []
    PengalihanTiruan.tujuan = f"http://127.0.0.1:{tangkap.server_port}/curi"
    try:
        t = kelas(kode, folder_model=tmp_path, petunjuk="", kunci_api=KUNCI, alamat=f"http://127.0.0.1:{alih.server_port}", jeda=())
        with pytest.raises(AITidakTersedia) as e:
            t._kirim(_ogg(tmp_path), KUNCI, "")
        assert "302" in str(e.value) and KUNCI not in str(e.value)
        assert PenangkapTiruan.diterima == [], "kunci tidak boleh sampai ke alamat tujuan pengalihan"
    finally:
        tangkap.shutdown()
        alih.shutdown()


def test_buka_situs_deepgram(jembatan, monkeypatch):
    dibuka = []
    monkeypatch.setattr("notula.jembatan.webbrowser.open", dibuka.append)
    assert jembatan.buka_situs("deepgram") == {"ok": True} and dibuka == ["https://console.deepgram.com"]
    assert jembatan.buka_situs("tidak-ada") == {"ok": False}
