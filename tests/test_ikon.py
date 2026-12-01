"""Ikon Simak: satu sumber (simak-tanda.svg), .ico lengkap, dan penggambar tanpa pustaka gambar bekerja benar."""

import re
import struct
import sys
import zlib
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR / "pemasang"))

import buat_ikon  # noqa: E402

TAMPILAN = AKAR / "notula" / "tampilan"
TEAL = (0x0F, 0x4C, 0x5C)


def baca_ico(path):
    data = Path(path).read_bytes()
    nol, jenis, jumlah = struct.unpack("<HHH", data[:6])
    assert (nol, jenis) == (0, 1)
    hasil = {}
    for i in range(jumlah):
        w, h, _, _, _, bit, ukuran, letak = struct.unpack("<BBBBHHII", data[6 + 16 * i:22 + 16 * i])
        hasil[w or 256] = data[letak:letak + ukuran]
        assert (h or 256) == (w or 256) and bit == 32
    return hasil


def piksel_png(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    lebar, tinggi = struct.unpack(">II", data[16:24])
    idat = b"".join(data[i + 8:i + 8 + n] for i, n in _potongan(data, b"IDAT"))
    mentah = zlib.decompress(idat)
    baris = np.frombuffer(mentah, dtype=np.uint8).reshape(tinggi, 1 + lebar * 4)
    assert (baris[:, 0] == 0).all(), "penulis kita memakai filter 0"
    return baris[:, 1:].reshape(tinggi, lebar, 4)


def _potongan(data, jenis):
    i = 8
    while i < len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        if data[i + 4:i + 8] == jenis:
            yield i, n  # i: awal bidang panjang; data mulai di i + 8
        i += 12 + n


def test_ico_berisi_semua_ukuran_dan_setiap_bingkai_benar():
    bingkai = baca_ico(TAMPILAN / "simak.ico")
    assert sorted(bingkai) == [16, 20, 24, 32, 40, 48, 64, 128, 256]
    for n, data in bingkai.items():
        px = piksel_png(data)
        assert px.shape == (n, n, 4)
        assert px[0, 0, 3] == 0, f"{n}px: sudut kotak harus transparan"
        tengah = px[n // 2 - n // 8:n // 2 + n // 8, n // 2 - n // 8:n // 2 + n // 8].reshape(-1, 4)
        assert (tengah[:, 3] == 255).all()


def test_ico_di_repo_sama_dengan_hasil_pembuat_dari_svg(tmp_path):
    """Kalau SVG berubah tapi .ico tidak dibuat ulang, ikon exe dan logo di aplikasi akan berbeda."""
    tujuan = tmp_path / "baru.ico"
    buat_ikon.main(tujuan)
    assert tujuan.read_bytes() == (TAMPILAN / "simak.ico").read_bytes(), "jalankan pemasang\\buat_ikon.py lagi"
    assert (tmp_path / "simak-notifikasi.png").read_bytes() == (TAMPILAN / "simak-notifikasi.png").read_bytes()


def test_gambar_kotak_teal_dengan_huruf_putih():
    px = buat_ikon.gambar(TAMPILAN / "simak-tanda.svg", 64)
    assert px[0, 0, 3] == 0 and px[32, 4, 3] == 255
    assert tuple(px[32, 4, :3]) == TEAL, "tepi kiri tengah adalah kotak teal"
    putih = (px[..., :3] == 255).all(axis=2) & (px[..., 3] == 255)
    assert 0.08 < putih.mean() < 0.30, "huruf S putih menempati sebagian kotak"
    ys, xs = np.nonzero(putih)
    assert abs(xs.mean() - 32) < 6 and abs(ys.mean() - 32) < 6, "huruf berada di tengah"


def test_gambar_menolak_elemen_yang_tidak_didukung():
    import pytest

    with pytest.raises(ValueError):
        buat_ikon.gambar('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><ellipse cx="1" cy="1"/></svg>', 16)


def test_semua_svg_tanda_dapat_dibaca_dan_hanya_memakai_warna_merek():
    for nama in ("simak-tanda.svg", "simak-tanda-garis.svg"):
        akar = ET.parse(TAMPILAN / nama).getroot()
        assert akar.get("viewBox") == "0 0 64 64" and akar.get("aria-label") == "Simak"
        warna = set(re.findall(r'(?:fill|stroke)="(#[0-9A-Fa-f]{6})"', (TAMPILAN / nama).read_text(encoding="utf-8")))
        assert warna <= {"#0F4C5C", "#FFFFFF"}, f"{nama}: warna di luar merek {warna}"
        assert "#F26B1D" not in warna and "#D3263B" not in warna, "oranye dan merah bukan warna logo"


def test_aplikasi_dan_tab_memuat_berkas_logo_yang_ada():
    js = (TAMPILAN / "aplikasi.js").read_text(encoding="utf-8")
    html = (TAMPILAN / "index.html").read_text(encoding="utf-8")
    assert 'src="simak-tanda.svg"' in js and 'href="simak-tanda.svg"' in html
    assert (TAMPILAN / "simak-tanda.svg").exists()
    assert not (TAMPILAN / "simak-tanda-kecil.svg").exists()


def test_skrip_pintasan_tidak_menimpa_ikon():
    teks = (AKAR / "uji" / "pasang_pintasan.py").read_text(encoding="utf-8")
    assert "write_bytes" not in teks and "def buat_ikon" not in teks
