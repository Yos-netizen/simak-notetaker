"""Buat ikon Simak dan pintasan di Desktop serta menu Start, supaya Simak dibuka dengan klik dua kali.

    .venv\\Scripts\\python.exe uji\\pasang_pintasan.py           (pasang)
    .venv\\Scripts\\python.exe uji\\pasang_pintasan.py --hapus   (buang kedua pintasan)

Ikon digambar dari simak-tanda.svg dengan Python biasa (tanpa paket tambahan): kotak nila,
kurung putih, dan tiga garis suara kunyit. Pintasan menjalankan pythonw.exe, jadi tidak ada
jendela Terminal yang ikut terbuka.
"""

import math
import os
import struct
import subprocess
import sys
import zlib
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
IKON = AKAR / "notula" / "tampilan" / "simak.ico"
UKURAN = (16, 24, 32, 48, 64, 256)

NILA, PUTIH, KUNYIT = (0x2F, 0x3F, 0x95), (0xFF, 0xFF, 0xFF), (0xF2, 0xC2, 0x30)
# Bentuk dari simak-tanda.svg (kotak 32 x 32): garis (titik-titik, tebal, warna), ujung dan sudut membulat
GARIS = [
    ([(10, 9), (8, 9), (8, 23), (10, 23)], 2.2, PUTIH),
    ([(22, 9), (24, 9), (24, 23), (22, 23)], 2.2, PUTIH),
    ([(12.5, 14), (12.5, 18)], 2.4, KUNYIT),
    ([(16, 11), (16, 21)], 2.4, KUNYIT),
    ([(19.5, 13), (19.5, 19)], 2.4, KUNYIT),
]


def _jarak_ke_garis(px, py, a, b):
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _di_kotak(x, y, r=8.0):
    cx, cy = min(max(x, r), 32 - r), min(max(y, r), 32 - r)
    return 0 <= x <= 32 and 0 <= y <= 32 and math.hypot(x - cx, y - cy) <= r


def _warna_titik(x, y):
    """Warna dan kepekatan satu titik (koordinat 0..32), atau None bila di luar kotak."""
    if not _di_kotak(x, y):
        return None
    warna = NILA
    for titik, tebal, w in GARIS:
        if any(_jarak_ke_garis(x, y, a, b) <= tebal / 2 for a, b in zip(titik, titik[1:])):
            warna = w
    return warna


def gambar(ukuran, contoh=4):
    """Piksel RGBA ukuran x ukuran, dihaluskan dengan contoh x contoh titik per piksel."""
    piksel = bytearray()
    skala = 32 / ukuran
    for py in range(ukuran):
        for px in range(ukuran):
            r = g = b = n = 0
            for sy in range(contoh):
                for sx in range(contoh):
                    w = _warna_titik((px + (sx + 0.5) / contoh) * skala, (py + (sy + 0.5) / contoh) * skala)
                    if w:
                        r, g, b, n = r + w[0], g + w[1], b + w[2], n + 1
            piksel += bytes((r // n, g // n, b // n, 255 * n // contoh ** 2)) if n else bytes(4)
    return bytes(piksel)


def png(ukuran, rgba):
    def potong(jenis, data):
        return struct.pack(">I", len(data)) + jenis + data + struct.pack(">I", zlib.crc32(jenis + data) & 0xFFFFFFFF)

    baris = b"".join(b"\x00" + rgba[y * ukuran * 4:(y + 1) * ukuran * 4] for y in range(ukuran))
    return (b"\x89PNG\r\n\x1a\n" + potong(b"IHDR", struct.pack(">IIBBBBB", ukuran, ukuran, 8, 6, 0, 0, 0))
            + potong(b"IDAT", zlib.compress(baris, 9)) + potong(b"IEND", b""))


def buat_ikon(path=IKON):
    """File .ico berisi beberapa ukuran PNG (didukung Windows Vista ke atas)."""
    gambar_png = [png(u, gambar(u)) for u in UKURAN]
    kepala = struct.pack("<HHH", 0, 1, len(UKURAN))
    letak = 6 + 16 * len(UKURAN)
    daftar = b""
    for u, data in zip(UKURAN, gambar_png):
        daftar += struct.pack("<BBBBHHII", u % 256, u % 256, 0, 0, 1, 32, len(data), letak)
        letak += len(data)
    path.write_bytes(kepala + daftar + b"".join(gambar_png))
    return path


def tempat_pintasan():
    desktop = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
                             capture_output=True, text=True, check=True).stdout.strip()
    start = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    return [Path(desktop) / "Simak.lnk", start / "Simak.lnk"]


SKRIP_PINTASAN = """
param($Lnk, $Target, $Argumen, $Folder, $Ikon)
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($Lnk)
$s.TargetPath = $Target
$s.Arguments = $Argumen
$s.WorkingDirectory = $Folder
$s.IconLocation = $Ikon
$s.Description = 'Simak: pencatat rapat'
$s.Save()
"""


def pasang():
    ikon = buat_ikon()
    pythonw = AKAR / ".venv" / "Scripts" / "pythonw.exe"
    for lnk in tempat_pintasan():
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"& {{{SKRIP_PINTASAN}}} -Lnk '{lnk}' -Target '{pythonw}' "
                        f"-Argumen '\"{AKAR / 'jalankan_simak.py'}\"' -Folder '{AKAR}' -Ikon '{ikon},0'"],
                       check=True)
        print(f"Pintasan dibuat: {lnk}")
    print(f"Ikon: {ikon} ({ikon.stat().st_size // 1024} KB)")


def hapus():
    for lnk in tempat_pintasan():
        if lnk.exists():
            lnk.unlink()
            print(f"Pintasan dibuang: {lnk}")


if __name__ == "__main__":
    hapus() if "--hapus" in sys.argv else pasang()
