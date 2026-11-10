"""Uji Tahap 5a: buka jendela Simak sungguhan dengan database asli, klik lewat skrip, lalu tutup.

Hanya jumlah yang dicetak (jumlah rapat, kartu, kalimat), bukan isi rapat.
Jendela dibuka tanpa merebut fokus keyboard, dan gambar layarnya disimpan ke
folder yang diberikan (bawaan: folder sementara sistem).

    .venv\\Scripts\\python.exe uji\\uji_tampilan_web.py [folder-gambar]
"""

import ctypes
import json
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import webview  # noqa: E402

from jalankan_simak import buat_jendela  # noqa: E402
from notula.jembatan import Jembatan  # noqa: E402

FOLDER_GAMBAR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir())
hasil = []


def cek(nama, kondisi, rincian=""):
    hasil.append(kondisi)
    print(("LULUS " if kondisi else "GAGAL ") + nama + (f" ({rincian})" if rincian else ""))


def tulis_png(path, lebar, tinggi, bgra):
    """Simpan piksel BGRA (baris dari atas) sebagai PNG, tanpa pustaka tambahan."""
    import struct
    import zlib

    baris = bytearray()
    for y in range(tinggi):
        potong = bgra[y * lebar * 4:(y + 1) * lebar * 4]
        rgb = bytearray(lebar * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = potong[2::4], potong[1::4], potong[0::4]
        baris += b"\x00" + rgb  # filter 0 untuk setiap baris

    def potongan(jenis, data):
        isi = jenis + data
        return struct.pack(">I", len(data)) + isi + struct.pack(">I", zlib.crc32(isi) & 0xFFFFFFFF)

    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + potongan(b"IHDR", struct.pack(">IIBBBBB", lebar, tinggi, 8, 2, 0, 0, 0))
                           + potongan(b"IDAT", zlib.compress(bytes(baris), 6)) + potongan(b"IEND", b""))


def simpan_gambar(jendela, nama_file):
    """Potret isi jendela uji lewat PrintWindow (bendera 2: ikut menggambar isi WebView2).

    Jendela dicari lewat pegangannya sendiri, bukan judulnya: Simak yang sedang dibuka pengguna juga berjudul Simak."""
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    hwnd = wintypes.HWND(int(jendela.native.Handle.ToInt64()))
    if not hwnd:
        return None
    kotak = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(kotak))
    lebar, tinggi = kotak.right - kotak.left, kotak.bottom - kotak.top
    dc = user32.GetWindowDC(hwnd)
    dc_mem = gdi32.CreateCompatibleDC(dc)
    bmp = gdi32.CreateCompatibleBitmap(dc, lebar, tinggi)
    gdi32.SelectObject(dc_mem, bmp)
    user32.PrintWindow(hwnd, dc_mem, 2)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]

    info = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), lebar, -tinggi, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(lebar * tinggi * 4)
    gdi32.GetDIBits(dc_mem, bmp, 0, tinggi, buf, ctypes.byref(info), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(dc_mem)
    user32.ReleaseDC(hwnd, dc)
    path = FOLDER_GAMBAR / nama_file
    tulis_png(path, lebar, tinggi, buf.raw)
    return path


def js(jendela, kode, tunggu=0.6):
    nilai = jendela.evaluate_js(kode)
    time.sleep(tunggu)
    return nilai


def jalankan(jendela):
    try:
        acuan = Jembatan()
        daftar = acuan.daftar_rapat()
        # Tunggu halaman selesai memuat data
        for _ in range(40):
            if js(jendela, "!!(window.Simak && Simak.keadaan.daftar.length) || !!document.querySelector('h1')", 0.25):
                break
        time.sleep(1.0)
        cek("judul dokumen Simak", js(jendela, "document.title") == "Simak")
        js(jendela, "document.fonts.load('15px Inter'); document.fonts.load('500 13px \"JetBrains Mono\"')", 1.0)
        cek("huruf Inter dan JetBrains Mono termuat dari laptop",
            js(jendela, "document.fonts.check('15px Inter') && document.fonts.check('500 13px \"JetBrains Mono\"') "
                        "&& [...document.fonts].filter(f => f.status === 'loaded').length >= 2"))
        cek("jumlah rapat di panel kiri sama dengan database",
            js(jendela, "document.querySelectorAll('.kartu-rapat').length") == len(daftar), f"{len(daftar)} rapat")

        siap = next((r for r in daftar if r["siap"]), None)
        if siap is None:
            cek("ada rapat dengan ringkasan untuk diuji", False)
            return
        rapat = acuan.ambil_rapat(siap["id"])
        js(jendela, f"document.querySelector('[data-aksi=\"pilihRapat\"][data-id=\"{siap['id']}\"]').click()", 1.5)
        kartu = js(jendela, "document.querySelectorAll('.kartu').length")
        cek("ringkasan tampil sebagai kartu", kartu > 0, f"{kartu} kartu")
        cek("chip peserta sama dengan jumlah pembicara",
            js(jendela, "document.querySelectorAll('.chip-peserta').length") == len(rapat["peserta"]),
            f"{len(rapat['peserta'])} pembicara")
        simpan_gambar(jendela, "simak-5a-ringkasan.png")

        js(jendela, "document.querySelector('.tombol-transkrip').click()", 0.8)
        segmen = js(jendela, "document.querySelectorAll('.segmen').length")
        cek("transkrip terbuka dengan semua kalimat", segmen == len(rapat["segmen"]), f"{segmen} kalimat")
        tata = json.loads(js(jendela, """JSON.stringify((() => {
            const k = document.querySelector('.kolom-utama').getBoundingClientRect();
            const t = document.querySelector('#panelTranskrip').getBoundingClientRect();
            return {berdampingan: t.left >= k.right && Math.abs(t.top - k.top) < 2, lebar: innerWidth,
                    sempit: document.getElementById('sidebar').classList.contains('sempit')};
        })())"""))
        cek("transkrip di samping ringkasan, bukan di bawahnya", tata["berdampingan"], f"lebar halaman {tata['lebar']} px")
        cek("panel kiri mengecil sendiri bila jendela sempit", tata["sempit"] == (tata["lebar"] < 1100))
        waktu = js(jendela, "(document.querySelector('.kartu .waktu') || {}).dataset ? document.querySelector('.kartu .waktu').dataset.waktu : null")
        if waktu:
            js(jendela, "document.querySelector('.kartu .waktu').click()", 1.0)
            cek("klik waktu menyorot satu kalimat", js(jendela, "document.querySelectorAll('.segmen.sorot').length") == 1)
        simpan_gambar(jendela, "simak-5a-transkrip.png")

        js(jendela, "document.querySelector('.tombol-transkrip').click()", 0.8)
        cek("tutup transkrip: panel kiri kembali", not js(jendela, "document.getElementById('sidebar').classList.contains('sempit')"))
        js(jendela, "document.querySelector('[data-aksi=\"semat\"]').click()", 0.8)
        cek("panel kiri bisa dikecilkan", js(jendela, "document.getElementById('sidebar').classList.contains('sempit')"))
        simpan_gambar(jendela, "simak-5a-panel-kecil.png")
        js(jendela, "document.querySelector('[data-aksi=\"semat\"]').click()", 0.5)

        # Beranda: daftar baris tanpa kartu angka, klik baris membuka rapatnya
        js(jendela, "document.querySelector('button.logo').click()", 0.8)
        baris = js(jendela, "document.querySelectorAll('.baris-beranda').length")
        cek("Beranda berisi baris rapat", 0 < baris <= len(daftar), f"{baris} baris")
        cek("Beranda tanpa kartu angka lama", not js(jendela, "!!document.querySelector('.angka-beranda')"))
        judul_baris = js(jendela, "document.querySelector('.baris-beranda .judul').textContent")
        js(jendela, "document.querySelector('.baris-beranda').click()", 1.0)
        cek("klik baris Beranda membuka rapat yang sama", js(jendela, "document.querySelector('h1').textContent") == judul_baris)

        # Transkrip bertahap: paling banyak 200 kalimat dulu, sisanya lewat tombol
        js(jendela, f"document.querySelector('[data-aksi=\"pilihRapat\"][data-id=\"{siap['id']}\"]').click()", 1.0)
        js(jendela, "document.querySelector('.tombol-transkrip').click()", 0.8)
        tampil = js(jendela, "document.querySelectorAll('.segmen').length")
        cek("transkrip menampilkan paling banyak 200 kalimat dulu", tampil == min(len(rapat["segmen"]), 200), f"{tampil} kalimat")
        if len(rapat["segmen"]) > 200:
            js(jendela, "document.querySelector('[data-aksi=\"segmenLagi\"]').click()", 0.6)
            cek("Tampilkan lagi menambah kalimat", js(jendela, "document.querySelectorAll('.segmen').length") > tampil)
        js(jendela, "document.querySelector('.tombol-transkrip').click()", 0.5)

        galat = js(jendela, "JSON.stringify(window.__galat || [])")
        cek("tidak ada error JavaScript", json.loads(galat) == [], galat)
    except Exception as e:  # laporkan, lalu tetap tutup jendela
        cek(f"uji berjalan tanpa pengecualian: {type(e).__name__}: {e}", False)
    finally:
        jendela.destroy()


class JembatanUji(Jembatan):
    def info_aplikasi(self):
        # Sambutan pertama kali diuji di pratinjau; di sini langsung ke halaman rapat. Ukuran dan tema dikunci
        # supaya hasil uji tidak bergantung pada pengaturan pribadi pemakai (misalnya skala 90%).
        return dict(super().info_aplikasi(), sambutan=False, skala=1.0, tema="terang")


def main():
    jendela = buat_jendela(JembatanUji(), focus=False, x=40, y=40)
    # Kumpulkan error JavaScript sejak halaman dimuat
    jendela.events.loaded += lambda: jendela.evaluate_js(
        "window.__galat = []; window.addEventListener('error', e => window.__galat.push(String(e.message)));")
    webview.start(jalankan, jendela, http_server=True, private_mode=True)
    print(f"Gambar disimpan di: {FOLDER_GAMBAR}")
    print(f"HASIL: {sum(hasil)} dari {len(hasil)} LULUS")
    return 0 if hasil and all(hasil) else 1


if __name__ == "__main__":
    sys.exit(main())
