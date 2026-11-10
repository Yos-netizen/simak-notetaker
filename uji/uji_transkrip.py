"""Uji Tahap 1b: transkrip file audio ke teks dengan timestamp, sepenuhnya lokal.

Cara pakai (dari folder Notula):
    .venv\\Scripts\\python.exe uji\\uji_transkrip.py rekaman\\uji\\Uji-Mikrofon-....wav
    .venv\\Scripts\\python.exe uji\\uji_transkrip.py FILE --mode dwibahasa --model large-v3-turbo-int8

Mode bahasa:
    id         paksa bahasa Indonesia untuk seluruh rekaman
    en         paksa bahasa Inggris untuk seluruh rekaman
    auto       deteksi bahasa sekali di awal, lalu dipakai untuk seluruh rekaman
    dwibahasa  deteksi bahasa per bagian, untuk rapat campuran Indonesia dan Inggris

Hasil disimpan sebagai file .txt di sebelah file audio.
"""

import argparse
import ctypes
import ctypes.wintypes
import time
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel, decode_audio

FOLDER_MODEL = Path(__file__).resolve().parent.parent / "models"


def memori_puncak_gb():
    """Pemakaian RAM tertinggi proses ini sejak mulai (Windows)."""

    class Info(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.wintypes.DWORD),
            ("PageFaultCount", ctypes.wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
    k32.K32GetProcessMemoryInfo.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(Info), ctypes.wintypes.DWORD]
    info = Info()
    info.cb = ctypes.sizeof(info)
    k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(info), info.cb)
    return info.PeakWorkingSetSize / 1e9


def jam(detik):
    m, d = divmod(int(detik), 60)
    j, m = divmod(m, 60)
    return f"{j:02d}:{m:02d}:{d:02d}" if j else f"{m:02d}:{d:02d}"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("audio")
    parser.add_argument("--model", default=None)
    parser.add_argument("--mode", choices=["id", "en", "auto", "dwibahasa"], default="id")
    parser.add_argument("--tanpa-vad", action="store_true", help="jangan buang bagian yang dianggap hening")
    parser.add_argument("--kuatkan", action="store_true", help="keraskan suara pelan sebelum ditranskrip")
    args = parser.parse_args()

    audio = Path(args.audio)
    folder_model = FOLDER_MODEL / f"faster-whisper-{args.model}"

    t_muat = time.perf_counter()
    model = WhisperModel(str(folder_model), device="cpu", compute_type="int8")
    t_muat = time.perf_counter() - t_muat

    opsi = {"vad_filter": not args.tanpa_vad, "beam_size": 5}
    if args.mode in ("id", "en"):
        opsi["language"] = args.mode
    elif args.mode == "dwibahasa":
        opsi["multilingual"] = True

    masukan = str(audio)
    akhiran = ""
    if args.kuatkan:
        # Samakan puncak suara ke 90%, dibatasi 20x supaya desis tidak ikut membesar berlebihan
        masukan = decode_audio(str(audio), sampling_rate=16000)
        puncak = float(np.abs(masukan).max()) or 1.0
        penguat = min(0.9 / puncak, 20.0)
        masukan = masukan * penguat
        akhiran = "-kuat"
        print(f"Penguatan suara   : {penguat:.1f}x")

    t_proses = time.perf_counter()
    segmen, info = model.transcribe(masukan, **opsi)
    baris = []
    for s in segmen:
        bahasa = f" ({s.language})" if args.mode == "dwibahasa" and getattr(s, "language", None) else ""
        baris.append(f"[{jam(s.start)} - {jam(s.end)}]{bahasa} {s.text.strip()}")
        print(baris[-1])
    t_proses = time.perf_counter() - t_proses

    keluar = audio.with_name(f"{audio.stem}-transkrip-{args.model}-{args.mode}{akhiran}.txt")
    keluar.write_text("\n".join(baris) + "\n", encoding="utf-8")

    print()
    print(f"Bahasa terdeteksi : {info.language} (yakin {info.language_probability:.0%})")
    print(f"Durasi audio      : {info.duration:.1f} detik")
    print(f"Waktu muat model  : {t_muat:.1f} detik")
    print(f"Waktu transkripsi : {t_proses:.1f} detik ({t_proses / info.duration:.2f}x durasi audio)")
    print(f"RAM puncak        : {memori_puncak_gb():.2f} GB")
    print(f"Hasil disimpan    : {keluar}")


if __name__ == "__main__":
    main()
