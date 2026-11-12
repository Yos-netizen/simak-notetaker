"""Uji kecepatan mesin transkrip di laptop pemakai: Standar (CPU) dibandingkan dengan mesin cepat (GPU Intel).

Bahannya potongan ucapan pertama (sekitar 45 detik) dari rekaman rapat terbaru di laptop ini. Semuanya dikerjakan di
laptop; potongannya ditulis ke folder sementara dan dihapus sesudahnya. Yang dilaporkan hanya angka: waktu muat,
waktu proses, kelipatan kecepatan, dan seberapa banyak kata yang berbeda dari hasil Standar. Teks tidak ikut dilaporkan.
"""

import re
import time
import wave

from notula import mesin_openvino

LAJU = mesin_openvino.LAJU
DETIK_CONTOH = 45.0


def siapkan_contoh(path_audio, tujuan, detik=DETIK_CONTOH):
    """Tulis WAV mono 16 kHz berisi ucapan pertama sepanjang sekitar `detik` detik. Mengembalikan panjangnya, atau 0.0 bila tanpa ucapan."""
    import numpy as np
    from faster_whisper.audio import decode_audio

    audio = decode_audio(str(path_audio), sampling_rate=LAJU)
    ucapan = mesin_openvino.potong_ucapan(audio)
    if not ucapan:
        return 0.0
    mulai = akhir = ucapan[0][0]
    terkumpul = 0.0
    for a, b in ucapan:
        akhir = b
        terkumpul += b - a
        if terkumpul >= detik:
            break
    potongan = audio[int(mulai * LAJU):int(akhir * LAJU)]
    with wave.open(str(tujuan), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(LAJU)
        w.writeframes((np.clip(potongan, -1.0, 1.0) * 32767).astype("<i2").tobytes())
    return len(potongan) / LAJU


def _kata(teks):
    return re.sub(r"[^\w\s]", " ", re.sub(r"\[[^\]]*\]", " ", teks.lower())).split()


def persen_beda(acuan, hasil):
    """Persentase kata yang berbeda dari `acuan` (jarak edit antar kata dibagi jumlah kata acuan). None bila acuan kosong."""
    from rapidfuzz.distance import Levenshtein

    a, b = _kata(acuan), _kata(hasil)
    if not a:
        return None
    return round(100 * Levenshtein.distance(a, b) / len(a), 1)


def _ukur(nama, kode, muat, proses, durasi):
    """Jalankan `muat` lalu `proses` dengan pencatat waktu. Mengembalikan (baris hasil, teks)."""
    t0 = time.time()
    muat()
    detik_muat = time.time() - t0
    t1 = time.time()
    teks = proses()
    detik_proses = max(time.time() - t1, 0.001)
    return {"mesin": kode, "nama": nama, "muat": round(detik_muat, 1), "proses": round(detik_proses, 1),
            "kali": round(durasi / detik_proses, 1), "beda": None}, teks


def bandingkan(transkriptor, mesin_cepat, wav, durasi, tahap=None):
    """Ukur Standar, lalu mesin cepat bila ada. `tahap(teks)` memberi tahu tampilan sedang menguji apa."""
    hasil = []
    if tahap:
        tahap("Menguji Standar (CPU)")
    baris, teks_standar = _ukur(
        "Standar (CPU)", "cpu", lambda: transkriptor.model,
        lambda: " ".join(s.teks for s in transkriptor.transkrip_cpu(wav, "uji", "uji")), durasi)
    hasil.append(baris)
    if mesin_cepat is not None:
        if tahap:
            tahap("Menguji Cepat (GPU Intel)")
        baris, teks_cepat = _ukur(
            "Cepat (GPU Intel)", "openvino-gpu", mesin_cepat._muat,
            lambda: " ".join(s.teks for s in mesin_cepat.transkrip(wav)), durasi)
        baris["beda"] = persen_beda(teks_standar, teks_cepat)
        hasil.append(baris)
    return hasil
