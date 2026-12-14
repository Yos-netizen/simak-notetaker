"""Titik mulai Simak dengan tampilan baru. Jalankan dari folder Notula:

    .venv\\Scripts\\python.exe jalankan_simak.py

Tambahkan --debug untuk membuka alat pemeriksa halaman (DevTools).
"""

import sys
import threading
from pathlib import Path

import webview

from notula import lokasi, pengaturan
from notula.antrean import Antrean
from notula.jembatan import NAMA_APLIKASI, Jembatan
from notula.pembicara import PemisahPembicara
from notula.penyedia import buat_ai
from notula.perekam import PencobaMikrofon, Perekam, daftar_mikrofon
from notula.transkrip_awan import buat_transkriptor

TAMPILAN = lokasi.PROGRAM / "notula" / "tampilan"
HALAMAN = TAMPILAN / "index.html"
HALAMAN_MINI = TAMPILAN / "mini.html"
UKURAN_MINI = (330, 168)  # dalam ukuran halaman (CSS); dikalikan skala layar saat jendela dibuat
UKURAN_PIL = (48, 48)  # kotak berisi logo Simak saja


def buat_jendela(jembatan, **tambahan):
    """Jendela dengan bingkai Windows asli, supaya bisa diubah ukurannya, di-Snap berdampingan (Win + panah),
    dan diperbesar dengan klik dua kali. Bilah di dalam halaman hanya berisi judul, tema, dan ukuran tampilan."""
    jendela = webview.create_window(
        NAMA_APLIKASI, str(HALAMAN), js_api=jembatan,
        width=1280, height=820, min_size=(720, 560),
        background_color="#F4F5F2", **tambahan,
    )
    jembatan._jendela = jendela
    return jendela


def skala_layar(jendela=None):
    """Skala tampilan Windows (1,0 untuk 100%, 1,25 untuk 125%), dibaca dari halaman yang sedang tampil."""
    try:
        if jendela is not None:
            return float(jendela.evaluate_js("window.devicePixelRatio") or 1.0)
    except Exception:
        pass
    return 1.0


def pasang_jendela_mini(jembatan, jendela):
    """Jendela kecil yang selalu di atas (di atas Zoom) saat merekam; jendela utama mengecil ke taskbar.

    Dua ukuran: 'mini' (REC, timer, meter, Tandai, Stop) dan 'pil' (hanya titik merah, REC, dan timer).
    Rekaman tidak pernah disembunyikan sepenuhnya, supaya tidak lupa bahwa rapat sedang direkam.
    """
    keadaan = {"mini": None, "skala": 1.0}
    jarak = 24

    def ukuran_layar(css):
        s = keadaan["skala"]
        return int(css[0] * s), int(css[1] * s)

    def letakkan(mode):
        """Atur ukuran ke mode itu, rapat kanan atas layar, lalu koreksi sekali bila isi halaman belum pas."""
        mini = keadaan["mini"]
        if mini is None:
            return
        css = UKURAN_MINI if mode == "mini" else UKURAN_PIL
        lebar, tinggi = ukuran_layar(css)
        mini.resize(lebar, tinggi)
        try:
            dalam = mini.evaluate_js("[window.innerWidth, window.innerHeight]")
            # Bingkai jendela memakan sebagian ukuran: tambahkan selisihnya supaya halaman berukuran persis
            lebar += int((css[0] - dalam[0]) * keadaan["skala"])
            tinggi += int((css[1] - dalam[1]) * keadaan["skala"])
            mini.resize(lebar, tinggi)
        except Exception:
            pass
        layar = webview.screens[0] if webview.screens else None
        if layar:
            mini.move(layar.width - lebar - int(jarak * keadaan["skala"]), int(jarak * keadaan["skala"]))

    def buka():
        if keadaan["mini"] is not None:
            return
        keadaan["skala"] = skala_layar(jendela)
        lebar, tinggi = ukuran_layar(UKURAN_MINI)
        layar = webview.screens[0] if webview.screens else None
        x = (layar.width - lebar - int(jarak * keadaan["skala"])) if layar else None
        mini = webview.create_window(
            f"{NAMA_APLIKASI} mini", str(HALAMAN_MINI), js_api=jembatan,
            width=lebar, height=tinggi, x=x, y=int(jarak * keadaan["skala"]), resizable=False,
            # Batas terkecil bawaan pywebview (200 x 100) terlalu besar untuk pil REC
            min_size=ukuran_layar((UKURAN_PIL[0] - 10, UKURAN_PIL[1] - 10)),
            on_top=True, frameless=True, easy_drag=False, background_color="#FFFFFF",
        )
        keadaan["mini"] = mini
        pasang_ikon(mini, f"{NAMA_APLIKASI} mini")
        mini.events.closed += lambda: keadaan.update(mini=None)
        mini.events.loaded += lambda: letakkan("mini")
        jendela.minimize()

    def tutup():
        mini, keadaan["mini"] = keadaan["mini"], None
        if mini is not None:
            mini.destroy()
            jendela.restore()

    def saat_dikecilkan():
        # Tombol kecilkan Windows saat merekam: tampilkan jendela mini supaya rekaman tetap terlihat
        if keadaan["mini"] is None and jembatan.sedang_merekam() and pengaturan.baca().get("jendela_mini", True):
            buka()

    jendela.events.minimized += saat_dikecilkan
    jembatan._buka_mini, jembatan._tutup_mini = buka, tutup
    jembatan._ciutkan_mini = lambda: letakkan("pil")
    jembatan._lebarkan_mini = lambda: letakkan("mini")


def pasang_penjaga_tutup(jembatan, jendela):
    """Menutup Simak saat merekam: batalkan dulu, lalu halaman bertanya 'Stop, simpan, lalu tutup?'."""
    def saat_menutup():
        if jembatan.sedang_merekam():
            jendela.evaluate_js("window.Simak && Simak.tanyaTutupSaatMerekam()")
            return False
        jembatan.tutup_mini()
        return True

    jendela.events.closing += saat_menutup


def pasang_ikon(jendela, judul):
    """Pasang ikon Simak ke jendela begitu tampil dan sekali lagi setelah halaman termuat (Windows kadang
    menimpa ikon jendela saat jendela dibentuk). Tidak pernah menghentikan aplikasi."""
    from notula import identitas

    def pasang():
        identitas.pasang_ikon_jendela(judul)

    jendela.events.shown += pasang
    jendela.events.loaded += pasang


def buat_antrean():
    """Antrean kerja dengan mesin sungguhan; model Whisper dan AI dibaca dari Pengaturan setiap kali dipakai."""
    return Antrean(
        lokasi.DATABASE, lokasi.REKAMAN,
        buat_transkriptor=buat_transkriptor,
        buat_pemisah=PemisahPembicara,
        buat_ai=buat_ai,  # Ollama, atau Gemini dengan cadangan Ollama bila diizinkan (penyedia.py)
    )


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    lokasi.siapkan()
    if "--cek-paket" in argv:  # pemeriksaan mandiri versi terpasang, tanpa jendela
        from notula import cek_paket
        return cek_paket.jalankan(argv[argv.index("--cek-paket") + 1])
    from notula import identitas

    identitas.siapkan()  # nama dan ikon Simak untuk notifikasi dan taskbar; tidak pernah menghentikan aplikasi
    antrean = buat_antrean()
    antrean.mulai()  # pekerjaan yang terputus saat Simak terakhir ditutup dilanjutkan di sini
    jembatan = Jembatan(antrean=antrean, perekam=Perekam(), daftar_mikrofon=daftar_mikrofon,
                        pencoba_mikrofon=PencobaMikrofon())
    jembatan._pulihkan_rekaman_terputus()  # rekaman yang terputus karena Simak atau laptop mati
    antrean.saat_berubah = jembatan._saat_antrean_berubah  # pemberitahuan Windows saat rapat selesai diproses
    # Bila Ollama sudah berjalan: lanjutkan rapat yang tertahan dan muat model AI ke memori
    threading.Thread(target=jembatan._siapkan_ai, daemon=True).start()
    jendela = buat_jendela(jembatan)
    pasang_ikon(jendela, NAMA_APLIKASI)
    pasang_jendela_mini(jembatan, jendela)
    pasang_penjaga_tutup(jembatan, jendela)
    try:
        # http_server: file tampilan dilayani dari 127.0.0.1 supaya fitur seperti salin ke clipboard berjalan
        webview.start(http_server=True, debug="--debug" in argv, private_mode=True)
    finally:
        # Jaga-jaga bila jendela tertutup paksa saat merekam: simpan rekamannya
        if jembatan.sedang_merekam():
            jembatan.berhenti_rekam()
        # Pekerjaan yang sedang berjalan ditandai menunggu, lalu dilanjutkan saat Simak dibuka lagi
        antrean.berhenti()
    return 0


if __name__ == "__main__":
    sys.exit(main())
