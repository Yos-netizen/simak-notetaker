"""Tes spanduk model usang (B1): terdeteksi, diganti hanya atas perintah, bisa dibiarkan, tidak menyentuh model lain."""

import pytest

from notula import pengaturan
from notula.jembatan import Jembatan
from notula.layanan import MODEL_USANG, model_usang
from tests.test_penyedia import LokalPalsu


@pytest.fixture
def jembatan(tmp_path):
    return Jembatan(tmp_path / "uji.db", tmp_path / "rekaman", buat_ai=LokalPalsu)


def usang_gemini(j):
    return next(x for x in j.status_awan()["layanan"] if x["kode"] == "gemini")["model_usang"]


def test_bawaan_baru_tidak_usang(jembatan):
    assert usang_gemini(jembatan) is None


def test_model_gemini_lama_tersimpan_diberi_tanda(jembatan):
    pengaturan.simpan({"model_gemini": "gemini-2.5-flash"})
    u = usang_gemini(jembatan)
    assert u["model"] == "gemini-2.5-flash" and u["pengganti"] == "gemini-3.6-flash" and "1 Desember 2026" in u["alasan"]


def test_status_tidak_mengubah_pengaturan_sendiri(jembatan):
    pengaturan.simpan({"model_gemini": "gemini-2.5-flash"})
    jembatan.status_awan()
    jembatan.ambil_pengaturan()
    assert pengaturan.baca()["model_gemini"] == "gemini-2.5-flash", "diganti hanya setelah pemakai menekan Ganti"


def test_ganti_memakai_pengganti_lalu_spanduk_hilang(jembatan):
    pengaturan.simpan({"model_gemini": "gemini-2.5-flash"})
    h = jembatan.ganti_model_usang("gemini")
    assert h["ok"] and pengaturan.baca()["model_gemini"] == "gemini-3.6-flash" and usang_gemini(jembatan) is None
    assert jembatan.ganti_model_usang("gemini")["ok"] is False, "tidak ada yang perlu diganti lagi"


def test_biarkan_mengingat_pilihan_dan_model_tetap(jembatan):
    pengaturan.simpan({"model_gemini": "gemini-2.5-flash"})
    jembatan.abaikan_model_usang("gemini")
    assert usang_gemini(jembatan) is None
    assert pengaturan.baca()["model_gemini"] == "gemini-2.5-flash"
    assert pengaturan.baca()["model_usang_diabaikan"] == ["gemini:gemini-2.5-flash"]


def test_layanan_lain_dan_kode_asing_tidak_terpengaruh(jembatan):
    pengaturan.simpan({"model_layanan": {"openai": "model-apa-saja"}})
    assert model_usang("openai") is None and model_usang("tidak-ada") is None
    assert jembatan.ganti_model_usang("openai")["ok"] is False
    assert jembatan.ganti_model_usang("tidak-ada")["ok"] is False
    assert pengaturan.baca()["model_layanan"] == {"openai": "model-apa-saja"}


def test_semua_pengganti_valid_dan_bukan_usang_juga():
    from notula.layanan import POLA_MODEL_AWAN

    for kode, tabel in MODEL_USANG.items():
        for lama, (baru, alasan) in tabel.items():
            assert POLA_MODEL_AWAN.fullmatch(baru) and baru not in tabel and lama != baru and alasan
