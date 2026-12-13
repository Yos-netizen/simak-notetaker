"""Peta pikiran (mindmap) pembicaraan, disusun dari bab rapat, siapa yang bicara, dan ringkasan yang sudah ada.

Tanpa AI tambahan dan tanpa pustaka baru: petanya dihitung dari data yang sudah tersimpan, jadi aman untuk rapat
Rahasia dan langsung bisa dipakai untuk rapat lama. Gambarnya SVG murni dengan warna tetap (latar putih) supaya
tampilannya sama di layar, di berkas PNG, dan saat dicetak.
"""

import re
import textwrap
from collections import Counter
from xml.sax.saxutils import escape

MAKS_CABANG = 12
MAKS_ANAK = 6
MAKS_TEKS = 110
BAGIAN_TAMBAHAN = ("keputusan", "tindak lanjut")  # ikut jadi cabang walau bukan bab

_RUJUKAN_WAKTU = re.compile(r"\s*\[\d{1,2}:\d{2}(?::\d{2})?\]")
_AWAL_BARIS = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def _bersih(teks):
    teks = _RUJUKAN_WAKTU.sub("", teks)
    teks = re.sub(r"[*_`]+", "", teks)
    teks = " ".join(teks.split())
    return teks if len(teks) <= MAKS_TEKS else teks[:MAKS_TEKS - 1].rstrip() + "…"


def _bagian_ringkasan(isi):
    """[(judul bagian, [poin])] dari teks Markdown ringkasan: judul '##' dan baris berpoin di bawahnya."""
    hasil, judul, poin = [], None, []
    for baris in (isi or "").splitlines():
        if baris.startswith("#"):
            if judul and poin:
                hasil.append((judul, poin))
            judul, poin = baris.lstrip("# ").strip(), []
        elif _AWAL_BARIS.match(baris) and judul:
            teks = _bersih(_AWAL_BARIS.sub("", baris))
            if teks:
                poin.append(teks)
    if judul and poin:
        hasil.append((judul, poin))
    return hasil


def _jam(detik):
    detik = int(detik)
    return f"{detik // 60:02d}:{detik % 60:02d}"


def _pembicara_pada(segmen, awal, akhir, maks=3):
    hitung = Counter(s.pembicara for s in segmen if awal <= s.mulai < akhir)
    return [nama for nama, _ in hitung.most_common(maks)]


def susun_peta(judul, bab, segmen, ringkasan_isi=""):
    """{'pusat': judul, 'cabang': [{'judul', 'waktu', 'anak': [teks]}]}. 'cabang' kosong bila belum ada bahan."""
    cabang = []
    for i, b in enumerate(bab):
        akhir = bab[i + 1].mulai if i + 1 < len(bab) else float("inf")
        anak = [_bersih(b.ringkas)] if b.ringkas else []
        bicara = _pembicara_pada(segmen, b.mulai, akhir)
        if bicara:
            anak.append("Bicara: " + ", ".join(bicara))
        cabang.append({"judul": _bersih(b.judul), "waktu": _jam(b.mulai), "anak": anak[:MAKS_ANAK]})
    bagian = _bagian_ringkasan(ringkasan_isi)
    if cabang:
        bagian = [(j, p) for j, p in bagian if any(k in j.lower() for k in BAGIAN_TAMBAHAN)]
    for j, poin in bagian:
        cabang.append({"judul": _bersih(j), "waktu": "", "anak": poin[:MAKS_ANAK]})
    return {"pusat": _bersih(judul) or "Rapat", "cabang": cabang[:MAKS_CABANG]}


def ke_markdown(peta):
    baris = [f"# {peta['pusat']}", ""]
    for c in peta["cabang"]:
        baris.append(f"## {c['judul']}" + (f" [{c['waktu']}]" if c["waktu"] else ""))
        baris += [f"- {a}" for a in c["anak"]]
        baris.append("")
    return "\n".join(baris).rstrip() + "\n"


# Gambar SVG: akar di kiri, cabang di tengah, anak di kanan

_FONT = "Inter, 'Segoe UI', Arial, sans-serif"
_LEBAR = {"akar": 190, "cabang": 230, "anak": 320}
_KARAKTER = {"akar": 20, "cabang": 26, "anak": 40}
_TINGGI_BARIS, _PAD_Y, _JARAK, _JEDA_X, _TEPI = 17, 10, 10, 70, 24


def _bungkus(teks, jenis):
    return textwrap.wrap(teks, _KARAKTER[jenis], break_long_words=True) or [""]


def _tinggi(baris):
    return len(baris) * _TINGGI_BARIS + 2 * _PAD_Y


def _kotak(x, y, jenis, baris, isi, garis, teks_warna="#0B0B0C"):
    t, w = _tinggi(baris), _LEBAR[jenis]
    tebal = ' font-weight="600"' if jenis != "anak" else ""
    teks = "".join(
        f'<text x="{x + 12}" y="{y + _PAD_Y + (i + 1) * _TINGGI_BARIS - 4}" fill="{teks_warna}"{tebal}>{escape(b)}</text>'
        for i, b in enumerate(baris))
    return f'<rect x="{x}" y="{y}" width="{w}" height="{t}" rx="8" fill="{isi}" stroke="{garis}"/>{teks}'


def _garis(x1, y1, x2, y2):
    tengah = (x1 + x2) / 2
    return f'<path d="M{x1},{y1} C{tengah},{y1} {tengah},{y2} {x2},{y2}" fill="none" stroke="#9AA5B8" stroke-width="1.5"/>'


def ke_svg(peta):
    """(svg, lebar, tinggi). Peta tanpa cabang hanya berisi akar; tampilan memberi tahu bahwa bahannya belum ada."""
    x_cabang = _TEPI + _LEBAR["akar"] + _JEDA_X
    x_anak = x_cabang + _LEBAR["cabang"] + _JEDA_X
    lebar = x_anak + _LEBAR["anak"] + _TEPI
    blok, y = [], _TEPI
    for c in peta["cabang"]:
        judul = _bungkus(c["judul"] + (f"  [{c['waktu']}]" if c["waktu"] else ""), "cabang")
        anak = [_bungkus(a, "anak") for a in c["anak"]]
        tinggi_anak = sum(_tinggi(a) + _JARAK for a in anak) - _JARAK if anak else 0
        tinggi_blok = max(tinggi_anak, _tinggi(judul))
        blok.append((c, judul, anak, y, tinggi_blok, tinggi_anak))
        y += tinggi_blok + 2 * _JARAK
    tinggi = max(y - 2 * _JARAK + _TEPI, 2 * _TEPI + 60)
    akar = _bungkus(peta["pusat"], "akar")
    y_akar = (tinggi - _tinggi(akar)) / 2
    bagian = [f'<rect width="{lebar}" height="{tinggi}" fill="#FFFFFF"/>']
    tengah_akar = y_akar + _tinggi(akar) / 2
    for c, judul, anak, y0, tb, ta in blok:
        y_judul = y0 + (tb - _tinggi(judul)) / 2
        pusat_cabang = y_judul + _tinggi(judul) / 2
        bagian.append(_garis(_TEPI + _LEBAR["akar"], tengah_akar, x_cabang, pusat_cabang))
        yy = y0 + (tb - ta) / 2
        for a in anak:
            bagian.append(_garis(x_cabang + _LEBAR["cabang"], pusat_cabang, x_anak, yy + _tinggi(a) / 2))
            bagian.append(_kotak(x_anak, yy, "anak", a, "#FFFFFF", "#E4E4E2"))
            yy += _tinggi(a) + _JARAK
        bagian.append(_kotak(x_cabang, y_judul, "cabang", judul, "#E8EEFD", "#1D4ED8"))
    bagian.append(_kotak(_TEPI, y_akar, "akar", akar, "#1D4ED8", "#1E40AF", "#FFFFFF"))
    judul_aria = escape(f"Peta pikiran: {peta['pusat']}", {'"': "&quot;"})
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {lebar} {tinggi}" width="{lebar}" height="{tinggi}" '
           f'font-family="{_FONT}" font-size="13" role="img" aria-label="{judul_aria}"><title>{judul_aria}</title>'
           + "".join(bagian) + "</svg>")
    return svg, lebar, tinggi
