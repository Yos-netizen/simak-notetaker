"""Warna aksen: setiap pilihan lengkap dan terbaca (kontras WCAG), dan daftar di JavaScript, Python, dan CSS sama."""

import re
from pathlib import Path

import pytest

from notula.jembatan import PILIHAN_TAMPILAN
from notula import pengaturan

TAMPILAN = Path(__file__).resolve().parent.parent / "notula" / "tampilan"
CSS = (TAMPILAN / "gaya.css").read_text(encoding="utf-8")
JS = (TAMPILAN / "aplikasi.js").read_text(encoding="utf-8")
TOKEN_AKSEN = ("--nila", "--nila-tua", "--nila-muda", "--on-nila", "--aksen-teks", "--kunyit", "--stabilo", "--kunyit-tua")


def blok(selektor):
    """Gabungan semua deklarasi --token dari aturan dengan selektor persis ini."""
    hasil = {}
    for sel, isi in re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)):
        if sel.strip() == selektor:
            hasil.update(dict(re.findall(r"(--[a-z0-9-]+):\s*([^;]+);", isi)))
    return hasil


def efektif(aksen, gelap):
    """Token yang berlaku mengikuti urutan CSS: :root, dasar gelap, aksen terang, lalu aksen gelap (paling spesifik)."""
    t = dict(blok(":root"))
    if gelap:
        t.update(blok('[data-tema="gelap"]'))
    if aksen != "biru":  # biru adalah bawaan di :root dan dasar gelap
        t.update(blok(f'[data-aksen="{aksen}"]'))
        if gelap:
            t.update(blok(f'[data-tema="gelap"][data-aksen="{aksen}"]'))
    return {k: v.strip() for k, v in t.items()}


def lum(h):
    h = h.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def kontras(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


AKSEN = ("biru", "teal", "indigo", "hitam", "amber", "oranye", "hijau")


@pytest.mark.parametrize("gelap", [False, True], ids=["terang", "gelap"])
@pytest.mark.parametrize("aksen", AKSEN)
def test_setiap_aksen_lengkap_dan_terbaca(aksen, gelap):
    t = efektif(aksen, gelap)
    assert all(k in t and re.fullmatch(r"#[0-9A-Fa-f]{6}", t[k]) for k in TOKEN_AKSEN), f"{aksen}: token tidak lengkap"
    assert kontras(t["--on-nila"], t["--nila"]) >= 4.5, "tulisan di tombol utama"
    assert kontras(t["--aksen-teks"], t["--kartu"]) >= 4.5, "teks aksen di kartu"
    assert kontras(t["--aksen-teks"], t["--nila-muda"]) >= 4.5, "rujukan waktu di latar muda"
    assert kontras(t["--tinta"], t["--stabilo"]) >= 4.5, "teks di atas sorotan"
    assert kontras(t["--tinta"], t["--nila-muda"]) >= 4.5
    assert kontras(t["--nila"], t["--kartu"]) >= 3.0, "batas dan penanda aktif"


@pytest.mark.parametrize("gelap", [False, True], ids=["terang", "gelap"])
def test_peringatan_penting_terbaca_dan_netral_terhadap_aksen(gelap):
    t = efektif("biru", gelap)
    assert kontras(t["--tinta"], t["--waspada"]) >= 4.5
    assert kontras(t["--waspada-garis"], t["--kartu"]) >= 3.0
    assert efektif("teal", gelap)["--waspada"] == t["--waspada"], "kuning waspada tidak ikut warna aksen"


def test_dasar_gelap_terbaca():
    t = efektif("biru", True)
    for nama, min_ in (("--tinta", 7), ("--redup", 4.5)):
        for latar in ("--kertas", "--kartu", "--isian"):
            assert kontras(t[nama], t[latar]) >= min_, (nama, latar)
    assert kontras(t["--garis-isian"], t["--isian"]) >= 3.0 and kontras(t["--garis-isian"], t["--kartu"]) >= 3.0


def test_bawaan_biru_dan_daftar_pilihan_sama_di_js_python_dan_css():
    assert pengaturan.BAWAAN["warna_aksen"] == "biru"
    di_js = re.findall(r"\['([a-z]+)', '[A-Za-z]+'\]", re.search(r"DAFTAR_AKSEN = \[(.*?)\];", JS).group(1))
    assert di_js[0] == "biru" and len(di_js) == 6
    sah = PILIHAN_TAMPILAN["warna_aksen"]
    assert set(di_js) <= set(sah) and "hijau" in sah, "pilihan lama (hijau, dan nilai tersimpan) tetap sah"
    for aksen in sah:
        if aksen != "biru":
            assert blok(f'[data-aksen="{aksen}"]') and blok(f'[data-tema="gelap"][data-aksen="{aksen}"]'), aksen
    assert "|| 'biru'" in JS


def test_tidak_ada_oranye_tertulis_langsung_di_luar_blok_aksen():
    sisa = CSS
    for aksen in ("oranye",):
        for sel in (f'[data-aksen="{aksen}"]', f'[data-tema="gelap"][data-aksen="{aksen}"]'):
            sisa = re.sub(re.escape(sel) + r"\s*\{[^}]*\}", "", sisa)
    assert not re.findall(r"#F26B1D|#FF8A3D|rgba\(\s*242,\s*107|rgba\(\s*255,\s*138", sisa, flags=re.I), "oranye bocor ke luar pilihannya"
