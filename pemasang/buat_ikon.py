"""Membuat ulang notula/tampilan/simak.ico dari simak-tanda.svg.

Tanda Simak: huruf S tulisan tangan (bentuk dari huruf Permanent Marker, Apache-2.0, digambar sebagai path) putih
di kotak teal. Tanpa cincin atau hiasan lain, supaya S tetap terbaca sampai ukuran 16 px.

Tanpa pustaka gambar: SVG yang dipakai (kotak, lingkaran, dan path dengan perintah M, L, Q, Z) digambar dengan numpy
(anti-alias 4x4) lalu disimpan sebagai PNG di dalam berkas .ico.

    .venv\\Scripts\\python.exe pemasang\\buat_ikon.py
"""

import re
import struct
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

import numpy as np

TAMPILAN = Path(__file__).resolve().parent.parent / "notula" / "tampilan"
SVG = TAMPILAN / "simak-tanda.svg"
UKURAN = (16, 20, 24, 32, 40, 48, 64, 128, 256)  # 20, 24, dan 40 dipakai Windows pada layar berskala 125% dan 150%
SS = 4  # anti-alias: tiap piksel dihitung dari SS x SS titik
LANGKAH_KURVA = 10


def _warna(teks):
    m = re.fullmatch(r"#([0-9a-fA-F]{6})", teks or "")
    if not m:
        raise ValueError(f"Warna tidak didukung: {teks}")
    return np.array([int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)


def _poligon(d):
    """Ubah path (M, L, Q, Z, huruf besar, koordinat mutlak) menjadi daftar poligon [(x, y), ...]."""
    token = re.findall(r"[MLQZ]|-?\d+(?:\.\d+)?", d)
    hasil, kini, i, awal, p = [], None, 0, None, None
    while i < len(token):
        perintah = token[i]
        i += 1
        if perintah == "M":
            if kini:
                hasil.append(kini)
            p = awal = (float(token[i]), float(token[i + 1]))
            kini, i = [p], i + 2
        elif perintah == "L":
            p = (float(token[i]), float(token[i + 1]))
            kini.append(p)
            i += 2
        elif perintah == "Q":
            c, e = (float(token[i]), float(token[i + 1])), (float(token[i + 2]), float(token[i + 3]))
            for k in range(1, LANGKAH_KURVA + 1):
                t = k / LANGKAH_KURVA
                kini.append(((1 - t) ** 2 * p[0] + 2 * (1 - t) * t * c[0] + t * t * e[0],
                             (1 - t) ** 2 * p[1] + 2 * (1 - t) * t * c[1] + t * t * e[1]))
            p, i = e, i + 4
        elif perintah == "Z":
            kini.append(awal)
            p = awal
        else:
            raise ValueError(f"Perintah path tidak didukung: {perintah}")
    if kini:
        hasil.append(kini)
    return hasil


def _ubah(teks):
    """transform="translate(a b) scale(s)" menjadi (a, b, s)."""
    tx = ty = 0.0
    s = 1.0
    if teks:
        m = re.search(r"translate\(\s*(-?[\d.]+)[ ,]+(-?[\d.]+)\s*\)", teks)
        if m:
            tx, ty = float(m.group(1)), float(m.group(2))
        m = re.search(r"scale\(\s*(-?[\d.]+)\s*\)", teks)
        if m:
            s = float(m.group(1))
    return tx, ty, s


def _isi_poligon(poligon, xs, ys):
    """Titik di dalam bentuk (aturan nonzero) memakai selisih per baris: cepat tanpa pustaka gambar."""
    selisih = np.zeros((len(ys), len(xs) + 1), dtype=np.int32)
    for kontur in poligon:
        for (x0, y0), (x1, y1) in zip(kontur, kontur[1:] + kontur[:1]):
            if y0 == y1:
                continue
            arah = 1 if y0 < y1 else -1
            atas, bawah = min(y0, y1), max(y0, y1)
            baris = np.nonzero((ys >= atas) & (ys < bawah))[0]
            if not len(baris):
                continue
            xi = x0 + (ys[baris] - y0) * (x1 - x0) / (y1 - y0)
            kolom = np.searchsorted(xs, xi, side="left")
            np.add.at(selisih, (baris, 0), arah)
            np.add.at(selisih, (baris, kolom), -arah)
    return np.cumsum(selisih, axis=1)[:, :-1] != 0


def _cakupan(el, xs, ys):
    nama = el.tag.split("}")[-1]
    X, Y = np.meshgrid(xs, ys)
    if nama == "rect":
        w, h, rx = float(el.get("width")), float(el.get("height")), float(el.get("rx", 0))
        dx = np.maximum(np.abs(X - w / 2) - (w / 2 - rx), 0)
        dy = np.maximum(np.abs(Y - h / 2) - (h / 2 - rx), 0)
        return dx * dx + dy * dy <= rx * rx
    if nama == "circle":
        jarak = np.hypot(X - float(el.get("cx")), Y - float(el.get("cy")))
        r = float(el.get("r"))
        if el.get("stroke") and el.get("fill", "none") == "none":
            return np.abs(jarak - r) <= float(el.get("stroke-width", 1)) / 2
        return jarak <= r
    if nama == "path":
        tx, ty, s = _ubah(el.get("transform"))
        poligon = [[(tx + x * s, ty + y * s) for x, y in kontur] for kontur in _poligon(el.get("d"))]
        return _isi_poligon(poligon, xs, ys)
    raise ValueError(f"Elemen SVG tidak didukung: {nama}")


def gambar(svg, ukuran):
    """SVG (teks atau path berkas) digambar pada kotak ukuran x ukuran. Mengembalikan array RGBA uint8 (tinggi, lebar, 4)."""
    teks = Path(svg).read_text(encoding="utf-8") if not str(svg).lstrip().startswith("<") else svg
    akar = ET.fromstring(teks)
    sisi = float(akar.get("viewBox").split()[2])
    n = ukuran * SS
    koordinat = (np.arange(n) + 0.5) * sisi / n
    rgb, alfa = np.zeros((n, n, 3)), np.zeros((n, n))
    for el in akar:
        nama = el.tag.split("}")[-1]
        if nama in ("title", "desc"):
            continue
        a = _cakupan(el, koordinat, koordinat).astype(float)
        if nama == "circle" and el.get("fill", "none") == "none":
            warna = _warna(el.get("stroke"))
        else:
            warna = _warna(el.get("fill"))
        rgb = rgb * (1 - a)[..., None] + warna * a[..., None]  # rgb disimpan terkali alfa
        alfa = alfa * (1 - a) + a
    pool = lambda m: m.reshape(ukuran, SS, ukuran, SS, *m.shape[2:]).mean(axis=(1, 3))
    alfa_k, rgb_k = pool(alfa), pool(rgb)
    warna_k = np.where(alfa_k[..., None] > 0, rgb_k / np.maximum(alfa_k[..., None], 1e-9), 0)
    return np.dstack([warna_k, alfa_k * 255]).round().clip(0, 255).astype(np.uint8)


def png(piksel):
    h, w, _ = piksel.shape
    baris = b"".join(b"\x00" + piksel[i].tobytes() for i in range(h))

    def potongan(jenis, data):
        isi = jenis + data
        return struct.pack(">I", len(data)) + isi + struct.pack(">I", zlib.crc32(isi) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + potongan(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + potongan(b"IDAT", zlib.compress(baris, 9)) + potongan(b"IEND", b""))


def susun_ico(bingkai):
    """bingkai: [(ukuran, bytes_png)] menjadi satu berkas .ico (PNG di dalam, didukung Windows Vista ke atas)."""
    kepala = struct.pack("<HHH", 0, 1, len(bingkai))
    awal, daftar, isi = 6 + 16 * len(bingkai), b"", b""
    for n, data in bingkai:
        daftar += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(data), awal + len(isi))
        isi += data
    return kepala + daftar + isi


def main(tujuan):
    bingkai = [(n, png(gambar(SVG, n))) for n in UKURAN]
    Path(tujuan).write_bytes(susun_ico(bingkai))
    notifikasi = Path(tujuan).with_name("simak-notifikasi.png")  # ikon di notifikasi Windows (IconUri, lihat notula\identitas.py)
    notifikasi.write_bytes(png(gambar(SVG, 256)))
    print(f"{tujuan}: {Path(tujuan).stat().st_size / 1024:.0f} KB, ukuran {UKURAN}; {notifikasi.name}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else TAMPILAN / "simak.ico")
