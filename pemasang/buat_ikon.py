"""Membuat ulang notula/tampilan/simak.ico: kotak hitam, kurung putih, tiga gelombang oranye (sama dengan tanda di aplikasi).

Tanpa pustaka gambar: digambar dengan numpy (dengan anti-alias 4x4), disimpan sebagai PNG di dalam berkas .ico.

    .venv\\Scripts\\python.exe pemasang\\buat_ikon.py
"""

import struct
import sys
import zlib
from pathlib import Path

import numpy as np

HITAM, PUTIH, ORANYE = (11, 11, 12), (255, 255, 255), (242, 107, 29)
UKURAN = (16, 24, 32, 48, 64, 128, 256)
SS = 4


def jarak_garis(x, y, p, q):
    """Jarak tiap titik ke ruas garis p-q."""
    px, py, qx, qy = p[0], p[1], q[0], q[1]
    dx, dy = qx - px, qy - py
    t = np.clip(((x - px) * dx + (y - py) * dy) / (dx * dx + dy * dy + 1e-12), 0, 1)
    return np.hypot(x - (px + t * dx), y - (py + t * dy))


def gambar(n):
    N = n * SS
    skala = N / 32.0
    y, x = (np.mgrid[0:N, 0:N] + .5) / skala  # koordinat dalam satuan viewBox 32
    rgba = np.zeros((N, N, 4), float)
    # kotak membulat, sudut 8
    r = 8.0
    dx = np.maximum(np.abs(x - 16) - (16 - r), 0)
    dy = np.maximum(np.abs(y - 16) - (16 - r), 0)
    kotak = np.hypot(dx, dy) <= r
    rgba[kotak] = (*HITAM, 255)

    def garis(titik, lebar, warna):
        m = np.zeros((N, N), bool)
        for p, q in zip(titik, titik[1:]):
            m |= jarak_garis(x, y, p, q) <= lebar / 2
        m &= kotak
        rgba[m] = (*warna, 255)

    garis([(10, 9), (8, 9), (8, 23), (10, 23)], 2.2, PUTIH)  # kurung kiri
    garis([(22, 9), (24, 9), (24, 23), (22, 23)], 2.2, PUTIH)  # kurung kanan
    for cx, (a, b) in ((12.5, (14, 18)), (16, (11, 21)), (19.5, (13, 19))):
        garis([(cx, a), (cx, b)], 2.4, ORANYE)  # gelombang suara
    # kecilkan 4x4 dengan rata-rata berbobot alfa
    a = rgba[..., 3:4] / 255.0
    premult = rgba[..., :3] * a
    pool = lambda m: m.reshape(n, SS, n, SS, -1).mean(axis=(1, 3))
    alfa = pool(a)
    warna = np.where(alfa > 0, pool(premult) / np.maximum(alfa, 1e-9), 0)
    return np.dstack([warna, alfa * 255]).round().clip(0, 255).astype(np.uint8)


def png(piksel):
    h, w, _ = piksel.shape
    baris = b"".join(b"\x00" + piksel[i].tobytes() for i in range(h))

    def potongan(jenis, data):
        isi = jenis + data
        return struct.pack(">I", len(data)) + isi + struct.pack(">I", zlib.crc32(isi) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + potongan(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + potongan(b"IDAT", zlib.compress(baris, 9)) + potongan(b"IEND", b""))


def main(tujuan):
    gambar_png = [(n, png(gambar(n))) for n in UKURAN]
    kepala = struct.pack("<HHH", 0, 1, len(gambar_png))
    awal = 6 + 16 * len(gambar_png)
    daftar, isi = b"", b""
    for n, data in gambar_png:
        daftar += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(data), awal + len(isi))
        isi += data
    Path(tujuan).write_bytes(kepala + daftar + isi)
    print(f"{tujuan}: {len(kepala + daftar + isi) / 1024:.0f} KB, ukuran {UKURAN}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "notula" / "tampilan" / "simak.ico")
