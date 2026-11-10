"""Pemeriksaan mandiri versi terpasang: `Simak.exe --cek-paket <berkas-hasil>`.

Memuat tiap pustaka, mencoba fungsi yang dipakai aplikasi tanpa jendela dan tanpa data rapat, lalu menulis
satu baris LULUS atau GAGAL per pemeriksaan ke berkas yang diminta.
"""

import tempfile
import traceback
import wave
from pathlib import Path

from notula import lokasi


def _wav_contoh(path, detik=2):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 16000 * detik)


def jalankan(tujuan):
    baris = []

    def cek(nama, fungsi):
        try:
            rincian = fungsi()
            baris.append(f"LULUS {nama}" + (f" ({rincian})" if rincian else ""))
        except Exception as e:
            baris.append(f"GAGAL {nama}: {type(e).__name__}: {e}")
            baris.append(traceback.format_exc(limit=3))

    sementara = Path(tempfile.mkdtemp(prefix="simak-cek-"))

    def impor(nama):
        def f():
            __import__(nama)
        return f

    for nama in ("faster_whisper", "ctranslate2", "sherpa_onnx", "av", "docx", "numpy", "rapidfuzz", "webview", "pyaudiowpatch"):
        cek(f"pustaka {nama}", impor(nama))

    def mikrofon():
        from notula.perekam import daftar_mikrofon
        return f"{len(daftar_mikrofon())} mikrofon"

    def padat():
        from notula import putar
        wav = sementara / "a.wav"
        _wav_contoh(wav)
        ogg = Path(putar.padatkan(wav) or wav.with_suffix(".ogg"))
        return f"{ogg.name} {ogg.stat().st_size} byte"

    def ekspor():
        from notula import ekspor as e
        berkas = sementara / "a.docx"
        e.simpan_berkas("# Judul\n\nIsi **uji**.\n", berkas)
        return f"{berkas.stat().st_size} byte"

    cek("tampilan terbungkus", lambda: (lokasi.PROGRAM / "notula" / "tampilan" / "index.html").exists() or 1 / 0)
    cek("template bawaan terbungkus", lambda: len(list((lokasi.PROGRAM / "konfigurasi" / "template").glob("*.md"))) or 1 / 0)
    def nama_umum():
        from notula.notulen_lengkap import muat_nama_umum
        n = len(muat_nama_umum())
        return f"{n} nama" if n > 400 else 1 / 0

    cek("daftar mikrofon", mikrofon)
    cek("daftar nama umum terbungkus", nama_umum)
    cek("padatkan audio (Opus)", padat)
    cek("ekspor Word", ekspor)

    from notula import unduh
    if unduh.keadaan()["lengkap"]:
        def whisper():
            from notula.transkripsi import Transkriptor
            wav = sementara / "b.wav"
            _wav_contoh(wav)
            segmen, info = Transkriptor().model.transcribe(str(wav), language="id", beam_size=1)
            return f"{len(list(segmen))} kalimat dari audio hening"

        def sidik():
            from notula.pembicara import PemisahPembicara
            return f"dimensi {PemisahPembicara().ekstraktor.dim}"
        cek("Whisper memuat dan menjalankan", whisper)
        cek("pemisah pembicara memuat", sidik)
    else:
        baris.append("LEWAT model suara belum ada di folder data (tidak diunduh oleh pemeriksaan ini)")

    ringkas = f"HASIL: {sum(b.startswith('LULUS') for b in baris)} lulus, {sum(b.startswith('GAGAL') for b in baris)} gagal"
    Path(tujuan).write_text("\n".join(baris + [ringkas]) + "\n", encoding="utf-8")
    return 0
