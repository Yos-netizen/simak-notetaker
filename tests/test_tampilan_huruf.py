"""Berkas huruf yang dirujuk gaya.css harus ada dan berlisensi, kalau tidak judul jatuh ke huruf cadangan tanpa kabar."""

import re
from pathlib import Path

TAMPILAN = Path(__file__).resolve().parent.parent / "notula" / "tampilan"


def test_setiap_huruf_yang_dirujuk_css_ada_dan_punya_lisensi():
    css = (TAMPILAN / "gaya.css").read_text(encoding="utf-8")
    berkas = re.findall(r"url\('huruf/([^']+)'\)", css)
    assert {"Inter-latin.woff2", "JetBrainsMono-latin.woff2", "Lora-latin.woff2"} <= set(berkas)
    for nama in berkas:
        path = TAMPILAN / "huruf" / nama
        assert path.exists() and path.stat().st_size > 10_000, nama
        assert path.read_bytes()[:4] == b"wOF2", f"{nama} bukan berkas woff2"
        assert (TAMPILAN / "huruf" / f"{nama.split('-')[0]}-OFL.txt").exists(), f"lisensi untuk {nama} tidak ada"


def test_judul_memakai_huruf_judul_dan_tidak_ada_angka_sudut_tertulis_langsung():
    css = (TAMPILAN / "gaya.css").read_text(encoding="utf-8")
    assert re.search(r"^h1 \{[^}]*var\(--font-judul\)", css, flags=re.M)
    tertulis = re.findall(r"border-radius:\s*(?:8|10|12|16|20)px", css)
    assert not tertulis, f"sudut harus memakai token, bukan angka: {tertulis}"
