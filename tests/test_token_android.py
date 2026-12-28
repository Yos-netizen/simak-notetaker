"""Token warna Simak Android harus sama dengan gaya.css: berkas TokenSimak.kt dibuat dari CSS, bukan diedit tangan."""

import importlib.util
import re
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("buat_token_android", AKAR / "pemasang" / "buat_token_android.py")
buat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(buat)


def kontras(a, b):
    def lum(h):
        r, g, bl = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(bl)
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def test_token_kotlin_sama_dengan_gaya_css():
    assert buat.KOTLIN.read_text(encoding="utf-8") == buat.buat(), "jalankan: python pemasang/buat_token_android.py"


def test_semua_aksen_dan_kedua_tema_ada_dan_warnanya_utuh():
    isi = buat.KOTLIN.read_text(encoding="utf-8")
    for nama in ("BIRU", "TEAL", "INDIGO", "HITAM", "AMBER", "ORANYE"):
        for tema in ("TERANG", "GELAP"):
            assert f"private val {tema}_{nama} = Palet(" in isi
    assert "HIJAU" not in isi, "hijau tidak ditawarkan di Windows maupun Android"
    assert not re.search(r"Color\(0xFF(?![0-9A-F]{6}\))", isi)


def test_tulisan_di_tombol_dan_teks_aksen_terbaca_di_semua_aksen():
    terang, gelap, aksen, sudut = buat.baca(buat.CSS.read_text(encoding="utf-8"))
    for nama, (t, g) in aksen.items():
        assert kontras(t["nila"], t["on-nila"]) >= 4.5, f"tombol {nama} terang"
        assert kontras(g["nila"], g["on-nila"]) >= 4.5, f"tombol {nama} gelap"
        assert kontras(t["aksen-teks"], terang["kartu"]) >= 4.5, f"teks aksen {nama} terang"
        assert kontras(g["aksen-teks"], gelap["kartu"]) >= 4.5, f"teks aksen {nama} gelap"


def test_sudut_dan_urutan_aksen_sama_dengan_windows():
    terang, gelap, aksen, sudut = buat.baca(buat.CSS.read_text(encoding="utf-8"))
    assert sudut == {"chip": 4, "tombol": 6, "sedang": 8, "kartu": 8}
    assert list(aksen) == ["biru", "teal", "indigo", "hitam", "amber", "oranye"]
    js = (AKAR / "notula" / "tampilan" / "aplikasi.js").read_text(encoding="utf-8")
    daftar = re.search(r"DAFTAR_AKSEN\s*=\s*\[(.*?)\]\s*;", js, flags=re.S)
    assert daftar, "DAFTAR_AKSEN tidak ditemukan di aplikasi.js"
    assert re.findall(r"\['([a-z]+)'", daftar.group(1)) == list(aksen)


def test_token_swift_sama_dengan_gaya_css():
    assert buat.SWIFT.read_text(encoding="utf-8") == buat.buat_swift(), "jalankan: python pemasang/buat_token_android.py"
