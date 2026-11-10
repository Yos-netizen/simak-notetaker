"""Suara rapat untuk tampilan: potongan untuk diputar (klik waktu di transkrip) dan pemadatan WAV ke Opus.

Jalur mikrofon dan jalur sistem dicampur menjadi satu, mono 16 kHz, lalu dikirim sebagai WAV kecil.
Potongan 20 detik sekitar 640 KB, jadi rekaman panjang tidak perlu dikirim utuh ke tampilan.
"""

import io
import wave
from pathlib import Path

import av
import numpy as np

from notula.perekam import NAMA_MIKROFON, NAMA_SISTEM, berkas_audio

LAJU = 16000
KBPS_PADAT = 32  # Opus 32 kbps mono: suara percakapan tetap jelas, sekitar 14 MB per jam per jalur


def _ubah_laju(data, laju):
    """Ubah ke 16 kHz dengan interpolasi linear (cukup untuk suara percakapan)."""
    if laju == LAJU or not len(data):
        return data
    n = int(len(data) * LAJU / laju)
    return np.interp(np.linspace(0, len(data) - 1, n), np.arange(len(data)), data)


def _baca_wav(path, mulai, detik):
    """Sampel mono 16 kHz (float) dari satu file WAV 16-bit, atau None bila formatnya lain."""
    with wave.open(str(path)) as w:
        laju, kanal = w.getframerate(), w.getnchannels()
        if w.getsampwidth() != 2:
            return None
        awal = int(mulai * laju)
        if awal >= w.getnframes():
            return np.zeros(0, dtype=np.float32)
        w.setpos(awal)
        data = np.frombuffer(w.readframes(int(detik * laju)), dtype=np.int16).astype(np.float32)
    if kanal > 1:
        data = data[: len(data) // kanal * kanal].reshape(-1, kanal).mean(axis=1)
    return _ubah_laju(data, laju)


def _baca_padat(path, mulai, detik):
    """Sampel mono 16 kHz dari file padat (Opus): lompat ke dekat `mulai`, lalu potong tepat."""
    with av.open(str(path)) as wadah:
        jalur = wadah.streams.audio[0]
        wadah.seek(int(max(0.0, mulai - 1) / jalur.time_base), stream=jalur)
        pengubah = av.AudioResampler(format="s16", layout="mono", rate=LAJU)
        awal, potongan = None, []
        for frame in wadah.decode(jalur):
            if awal is None:
                awal = float(frame.time or 0.0)
            for f in pengubah.resample(frame):
                potongan.append(f.to_ndarray().reshape(-1))
            if awal + sum(len(p) for p in potongan) / LAJU >= mulai + detik:
                break
    if not potongan:
        return np.zeros(0, dtype=np.float32)
    data = np.concatenate(potongan).astype(np.float32)
    dari = max(0, int((mulai - awal) * LAJU))
    return data[dari: dari + int(detik * LAJU)]


def potongan(folder, mulai, detik=20.0):
    """WAV dari detik `mulai` selama `detik`, kedua jalur dicampur. Mengembalikan (bytes, lama) atau None."""
    jalur = [berkas_audio(folder, n) for n in (NAMA_MIKROFON, NAMA_SISTEM)]
    data = [(_baca_wav if p.suffix == ".wav" else _baca_padat)(p, max(0.0, mulai), detik) for p in jalur if p.exists()]
    data = [d for d in data if d is not None]
    if not data:
        return None
    campur = np.zeros(max(len(d) for d in data), dtype=np.float32)
    for d in data:
        campur[: len(d)] += d
    campur = np.clip(campur, -32768, 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(LAJU)
        w.writeframes(campur.tobytes())
    return buf.getvalue(), len(campur) / LAJU


def durasi(path):
    with av.open(str(path)) as wadah:
        return float(wadah.duration or 0) / 1e6


def padatkan(wav, tujuan=None):
    """Ubah satu file WAV menjadi Opus mono (.ogg). Mengembalikan path hasilnya; WAV aslinya tidak disentuh."""
    wav = Path(wav)
    tujuan = Path(tujuan or wav.with_suffix(".ogg"))
    sementara = tujuan.with_name(tujuan.stem + ".sedang" + tujuan.suffix)
    with av.open(str(wav)) as masuk, av.open(str(sementara), "w", format="ogg") as keluar:
        st = keluar.add_stream("libopus", rate=48000)
        st.layout = "mono"
        st.bit_rate = KBPS_PADAT * 1000
        pengubah = av.AudioResampler(format=st.codec_context.format.name, layout="mono", rate=48000)
        for frame in masuk.decode(audio=0):
            for f in pengubah.resample(frame):
                for paket in st.encode(f):
                    keluar.mux(paket)
        for f in pengubah.resample(None):
            for paket in st.encode(f):
                keluar.mux(paket)
        for paket in st.encode(None):
            keluar.mux(paket)
    sementara.replace(tujuan)  # baru diberi nama asli setelah selesai utuh
    return tujuan
