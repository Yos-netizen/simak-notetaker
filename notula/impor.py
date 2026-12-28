"""Impor rekaman yang sudah ada (mp3, m4a, wav, mp4) menjadi rapat baru.

File diubah menjadi WAV mono 16 kHz dengan paket `av` (sudah terpasang bersama faster-whisper,
tanpa unduhan tambahan), lalu disimpan sebagai jalur 'sistem': semua suara ada di satu file,
dan antrean memisahkannya per pembicara.
"""

import re
import wave
from pathlib import Path

import av

JENIS_FILE = (".mp3", ".m4a", ".wav", ".mp4", ".aac", ".ogg", ".webm")
LAJU = 16000


class FileTidakDidukung(Exception):
    pass


def judul_dari_file(path):
    """'rapat_mitra-21-10' menjadi 'rapat mitra 21 10'."""
    judul = re.sub(r"[_\-\s]+", " ", Path(path).stem).strip()
    return judul[:80] or "Rekaman impor"


def ubah_ke_wav(sumber, tujuan):
    """Ubah file suara atau video menjadi WAV mono 16 kHz. Mengembalikan durasinya dalam detik."""
    sumber = Path(sumber)
    if sumber.suffix.lower() not in JENIS_FILE:
        raise FileTidakDidukung(f"Jenis file {sumber.suffix or '(tanpa akhiran)'} belum didukung. "
                                "Pakai MP3, M4A, WAV, atau MP4.")
    try:
        wadah = av.open(str(sumber))
    except Exception as e:
        raise FileTidakDidukung(f"File tidak bisa dibaca: {e}") from e
    jumlah = 0
    with wadah, wave.open(str(tujuan), "wb") as wav:
        if not wadah.streams.audio:
            raise FileTidakDidukung("File ini tidak berisi suara.")
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(LAJU)
        pengubah = av.AudioResampler(format="s16", layout="mono", rate=LAJU)

        def tulis(frames):
            nonlocal jumlah
            for f in frames:
                wav.writeframes(f.to_ndarray().tobytes())
                jumlah += f.samples

        for paket in wadah.demux(audio=0):
            try:
                frames = paket.decode()
            except av.InvalidDataError:  # ekor rekaman yang terputus; bagian lain tetap dipakai
                continue
            for frame in frames:
                tulis(pengubah.resample(frame))
        tulis(pengubah.resample(None))  # sisa sampel di dalam pengubah
    if jumlah == 0:
        raise FileTidakDidukung("File ini tidak berisi suara.")
    return jumlah / LAJU
