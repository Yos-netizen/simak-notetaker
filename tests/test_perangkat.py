"""Tes pembaca perangkat dan saran pengaturan. Spesifikasi dan keluaran perintah memakai data tiruan."""

import subprocess
import sys

import pytest

from notula import perangkat
from notula.perangkat import baca_gpu, baca_perangkat, buat_saran, butuh_gb, ukuran_model


def spek(**ubah):
    dasar = {"sistem": "Windows 11", "cpu": "", "cpu_logis": 8, "ram_gb": 16.0, "ram_tersedia_gb": 8.0, "gpu": [], "disk_bebas_gb": 200.0}
    dasar.update(ubah)
    return dasar


def kode(saran):
    return {s["kode"] for s in saran}


@pytest.mark.parametrize("nama,hasil", [("qwen3.5:4b", 4.0), ("llama3.2:1b", 1.0), ("gemma3:270m", 0.27), ("x:7.5b", 7.5),
                                        ("qwen3:latest", None), ("", None), (None, None)])
def test_ukuran_model_dari_nama(nama, hasil):
    assert ukuran_model(nama) == hasil


def test_ram_kecil_memberi_peringatan_dan_menyarankan_mode_cepat():
    s = buat_saran(spek(ram_gb=6.0), "qwen3.5:4b")
    assert {"ram_kecil", "mode_cepat"} <= kode(s)
    cepat = next(x for x in s if x["kode"] == "mode_cepat")
    assert cepat["atur"] == {"mode_cepat": True} and cepat["tingkat"] == "saran"


def test_model_terlalu_besar_untuk_ram_tanpa_gpu():
    s = buat_saran(spek(ram_gb=8.0), "qwen3:14b")
    assert "model_berat" in kode(s) and butuh_gb(14) > 8 * 0.6
    assert "model_berat" not in kode(buat_saran(spek(ram_gb=32.0), "qwen3:14b"))


def test_model_muat_di_gpu_tidak_dianggap_berat():
    s = buat_saran(spek(ram_gb=8.0, gpu=[{"nama": "GPU Uji", "vram_gb": 12.0}]), "qwen3:14b")
    assert "model_di_gpu" in kode(s) and "model_berat" not in kode(s)


def test_kecepatan_nyata_lambat_dan_cepat():
    lambat = buat_saran(spek(), "qwen3.5:4b", kecepatan_lokal=2.0)
    assert "ai_lambat" in kode(lambat) and "belum_diukur" not in kode(lambat)
    assert "ai_cepat" in kode(buat_saran(spek(), "qwen3.5:4b", kecepatan_lokal=30.0))
    assert "belum_diukur" in kode(buat_saran(spek(), "qwen3.5:4b", kecepatan_lokal=None))
    assert not kode(buat_saran(spek(), "qwen3.5:4b", kecepatan_lokal=8.0)) & {"ai_lambat", "ai_cepat"}


def test_mode_cepat_tidak_disarankan_bila_sudah_aktif_atau_laptop_kuat():
    assert "mode_cepat" not in kode(buat_saran(spek(ram_gb=6.0), "x:1b", atur={"mode_cepat": True}))
    assert "mode_cepat" not in kode(buat_saran(spek(ram_gb=32.0, cpu_logis=16), "x:1b"))
    assert "mode_cepat" in kode(buat_saran(spek(ram_gb=32.0, cpu_logis=4), "x:1b"))


def test_disk_sempit_dan_tanpa_gpu():
    s = buat_saran(spek(disk_bebas_gb=4.0), "x:1b")
    assert {"disk_sempit", "tanpa_gpu"} <= kode(s)


def test_data_tidak_terbaca_tidak_membuat_saran_error():
    s = buat_saran({"gpu": []}, "qwen3:latest")
    assert kode(s) == {"tanpa_gpu"}


def test_baca_gpu_nvidia(monkeypatch):
    monkeypatch.setattr(perangkat.shutil, "which", lambda n: "/x/nvidia-smi")

    def palsu(perintah, **kw):
        return subprocess.CompletedProcess(perintah, 0, stdout="NVIDIA GPU Uji, 8192\n", stderr="")

    assert baca_gpu(palsu) == [{"nama": "NVIDIA GPU Uji", "vram_gb": 8.0}]


def test_baca_gpu_gagal_atau_lambat_tidak_melempar(monkeypatch):
    monkeypatch.setattr(perangkat.shutil, "which", lambda n: "/x/nvidia-smi")

    def habis_waktu(perintah, **kw):
        raise subprocess.TimeoutExpired(perintah, 6)

    assert baca_gpu(habis_waktu) == []
    monkeypatch.setattr(perangkat.shutil, "which", lambda n: None)
    monkeypatch.setattr(sys, "platform", "linux")
    assert baca_gpu(habis_waktu) == []


def test_baca_gpu_windows_tanpa_nvidia_memakai_nama_saja(monkeypatch):
    monkeypatch.setattr(perangkat.shutil, "which", lambda n: None)
    monkeypatch.setattr(sys, "platform", "win32")
    palsu = lambda perintah, **kw: subprocess.CompletedProcess(perintah, 0, stdout='"Grafis Terpadu Uji"', stderr="")  # noqa: E731
    assert baca_gpu(palsu) == [{"nama": "Grafis Terpadu Uji", "vram_gb": None}]


def test_baca_perangkat_tidak_error_di_mesin_ini(tmp_path):
    p = baca_perangkat(tmp_path, gpu=lambda: [])
    assert set(p) == {"sistem", "cpu", "cpu_logis", "ram_gb", "ram_tersedia_gb", "gpu", "disk_bebas_gb"}
    assert p["disk_bebas_gb"] > 0 and p["cpu_logis"] >= 1


def test_jembatan_info_perangkat_membaca_saja(tmp_path, monkeypatch):
    from datetime import datetime

    from notula import pengaturan
    from notula.jembatan import Jembatan
    from notula.penyimpanan import Penyimpanan
    from tests.test_penyedia import LokalPalsu

    monkeypatch.setattr(perangkat, "baca_gpu", lambda *a, **k: [{"nama": "GPU Uji", "vram_gb": 8.0}])
    j = Jembatan(tmp_path / "uji.db", tmp_path / "rekaman", buat_ai=LokalPalsu)
    p = Penyimpanan(tmp_path / "uji.db", tmp_path / "rekaman")
    p.catat_pemakaian(None, [{"sumber": "lokal", "layanan": "lokal", "model": "m:4b", "token_keluar": 300, "detik": 10.0}] * 3)
    p.tutup()
    sebelum = pengaturan.baca()
    h = j.info_perangkat()
    assert h["ok"] and h["spek"]["gpu"] == [{"nama": "GPU Uji", "vram_gb": 8.0}]
    assert h["kecepatan_lokal"] == 30.0 and h["pemakaian"][0]["panggilan"] == 3
    assert {s["kode"] for s in h["saran"]} >= {"ai_cepat"} and h["thread_whisper"] >= 2
    assert j.info_perangkat("bulan-rusak; DROP")["ok"], "bulan tidak valid diabaikan, bukan dipakai di kueri"
    assert j.info_perangkat("2000-01")["pemakaian"] == []
    assert pengaturan.baca() == sebelum, "hanya membaca"
