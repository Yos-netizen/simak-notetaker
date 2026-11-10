"""Unduh dua model Whisper padat (int8), lalu bandingkan dengan medium yang dipakai sekarang.

Kemajuan unduhan dan setiap langkah uji tampil di layar. Uji memakai rekaman bacaan Lukas 15
dan kunci `uji/kunci/alkitab-kunci.txt`, tanpa dan dengan kata petunjuk.

    .venv\\Scripts\\python.exe uji\\uji_whisper_padat.py
"""

import sys
import time
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))
sys.path.insert(0, str(AKAR / "uji"))

import jiwer  # noqa: E402
from huggingface_hub import snapshot_download  # noqa: E402
from uji_wer import rapikan  # noqa: E402

from notula import lokasi  # noqa: E402
from notula.transkripsi import Transkriptor  # noqa: E402

UNDUH = {
    "large-v3-turbo-int8": "Zoont/faster-whisper-large-v3-turbo-int8-ct2",
    "medium-int8": "rhasspy/faster-whisper-medium-int8",
}
CALON = ["medium", "medium-int8", "large-v3-turbo-int8"]
AUDIO = AKAR / "rekaman" / "uji" / "Uji-Mikrofon-24-10-2026_213738.wav"
KUNCI = AKAR / "uji" / "kunci" / "alkitab-kunci.txt"
PETUNJUK = ("Bapa, bapaku, bapanya, Yesus, lembu tambun, bersukacita, seruling, berdosa, sorga, upahan, "
            "hamba-hambanya, menyembelih, kepunyaanku, anak bungsu, anak sulung")


def ukuran_mb(folder):
    return sum(f.stat().st_size for f in Path(folder).rglob("*") if f.is_file()) / 1e6


def main():
    print("=== LANGKAH 1 dari 2: mengunduh model padat ===", flush=True)
    for i, (nama, repo) in enumerate(UNDUH.items(), 1):
        tujuan = lokasi.MODEL / f"faster-whisper-{nama}"
        print(f"\n[{i}/{len(UNDUH)}] {repo} -> {tujuan.name}", flush=True)
        snapshot_download(repo, local_dir=str(tujuan))
        print(f"      selesai, {ukuran_mb(tujuan):.0f} MB", flush=True)

    print("\n=== LANGKAH 2 dari 2: uji WER (rekaman Lukas 15, 209 detik) ===", flush=True)
    kunci = rapikan(KUNCI.read_text(encoding="utf-8"))
    hasil = []
    total = len(CALON) * 2
    nomor = 0
    for model in CALON:
        for nama_petunjuk, petunjuk in (("tanpa petunjuk", ""), ("dengan petunjuk", PETUNJUK)):
            nomor += 1
            print(f"\n[{nomor}/{total}] {model}, {nama_petunjuk} ... (sekitar 2 menit)", flush=True)
            t = Transkriptor(model, "id", petunjuk=petunjuk)
            mulai = time.time()
            segmen = t.transkrip_jalur(str(AUDIO), "mikrofon", "Pembaca")
            detik = time.time() - mulai
            wer = jiwer.wer(kunci, rapikan(" ".join(s.teks for s in segmen))) * 100
            hasil.append((model, nama_petunjuk, wer, detik))
            print(f"      WER {wer:.1f}%  waktu {detik:.0f} detik", flush=True)
            del t

    print("\n=== HASIL ===", flush=True)
    print(f"{'model':22} {'ukuran':>8} {'tanpa petunjuk':>16} {'dengan petunjuk':>17} {'waktu':>8}")
    for model in CALON:
        baris = {p: (w, d) for m, p, w, d in hasil if m == model}
        print(f"{model:22} {ukuran_mb(lokasi.MODEL / f'faster-whisper-{model}'):6.0f}MB "
              f"{baris['tanpa petunjuk'][0]:15.1f}% {baris['dengan petunjuk'][0]:16.1f}% "
              f"{baris['dengan petunjuk'][1]:6.0f}s", flush=True)
    terbaik = min((h for h in hasil if h[1] == "dengan petunjuk"), key=lambda h: (h[2], h[3]))
    print(f"\nTERBAIK (dengan petunjuk, seperti di aplikasi): {terbaik[0]} WER {terbaik[2]:.1f}%", flush=True)


if __name__ == "__main__":
    main()
