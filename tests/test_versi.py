"""Nomor versi ada di beberapa tempat; semuanya harus sama, kalau tidak nama pemasang dan angka di aplikasi berbeda."""

import re
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent


def _cari(berkas, pola):
    isi = (AKAR / berkas).read_text(encoding="utf-8-sig")
    return set(re.findall(pola, isi, flags=re.M))


def test_nomor_versi_sama_di_kode_pemasang_dan_pratinjau():
    kode = _cari("notula/jembatan.py", r'^VERSI = "([^"]+)"')
    pemasang = _cari("pemasang/Simak.iss", r'^#define Versi "([^"]+)"')
    pratinjau = _cari("notula/tampilan/pratinjau.js", r"versi: '([^']+)'")
    assert len(kode) == len(pemasang) == 1 and kode == pemasang
    assert pratinjau == kode, "data tiruan pratinjau harus mengikuti versi aplikasi"
    assert re.fullmatch(r"\d+\.\d+\.\d+", next(iter(kode)))


def test_catatan_perubahan_memuat_versi_sekarang():
    """Naik versi tanpa menulis CHANGELOG.md akan membuat halaman rilis kosong."""
    versi = next(iter(_cari("notula/jembatan.py", r'^VERSI = "([^"]+)"')))
    judul = _cari("CHANGELOG.md", r"^## (\d+\.\d+\.\d+)(?: |$)")
    assert versi in judul, f"CHANGELOG.md belum punya bagian '## {versi}'"
