"""Ukur kecepatan dan WER Whisper pada rekaman bacaan Lukas 15 (209 detik): jumlah thread, beam 1, dan berkelompok.

Hanya memakai rekaman uji dan kunci bacaan, bukan rapat pemakai. Hasil tampil di layar satu per satu.

    .venv\\Scripts\\python.exe uji\\uji_whisper_cepat.py
"""

import sys
import time
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))
sys.path.insert(0, str(AKAR / "uji"))

import jiwer  # noqa: E402
from faster_whisper import BatchedInferencePipeline, WhisperModel  # noqa: E402
from uji_wer import rapikan  # noqa: E402

from notula import lokasi  # noqa: E402
from notula.transkripsi import MODEL_BAWAAN  # noqa: E402

AUDIO = AKAR / "rekaman" / "uji" / "Uji-Mikrofon-24-10-2026_213738.wav"
KUNCI = AKAR / "uji" / "kunci" / "alkitab-kunci.txt"
PETUNJUK = ("Bapa, bapaku, bapanya, Yesus, lembu tambun, bersukacita, seruling, berdosa, sorga, upahan, "
            "hamba-hambanya, menyembelih, kepunyaanku, anak bungsu, anak sulung")
# (nama, thread, beam, ukuran kelompok atau None)
UJI = [
    ("sekarang (thread bawaan, beam 5)", 0, 5, None),
    ("8 thread, beam 5", 8, 5, None),
    ("12 thread, beam 5", 12, 5, None),
    ("16 thread, beam 5", 16, 5, None),
    ("12 thread, beam 1", 12, 1, None),
    ("12 thread, beam 5, berkelompok 8", 12, 5, 8),
]


def main():
    folder = lokasi.MODEL / f"faster-whisper-{MODEL_BAWAAN}"
    kunci = rapikan(KUNCI.read_text(encoding="utf-8"))
    hasil = []
    for nomor, (nama, thread, beam, kelompok) in enumerate(UJI, 1):
        print(f"\n[{nomor}/{len(UJI)}] {nama} ...", flush=True)
        model = WhisperModel(str(folder), device="cpu", compute_type="int8", cpu_threads=thread)
        mulai = time.time()
        if kelompok:
            segmen, _ = BatchedInferencePipeline(model).transcribe(
                str(AUDIO), language="id", beam_size=beam, batch_size=kelompok, hotwords=PETUNJUK)
        else:
            segmen, _ = model.transcribe(str(AUDIO), language="id", vad_filter=True, beam_size=beam,
                                         condition_on_previous_text=False, hotwords=PETUNJUK)
        teks = " ".join(s.text for s in segmen)
        detik = time.time() - mulai
        wer = jiwer.wer(kunci, rapikan(teks)) * 100
        hasil.append((nama, detik, wer))
        print(f"      waktu {detik:.0f} detik ({209 / detik:.1f}x lebih cepat dari durasi audio), WER {wer:.1f}%", flush=True)
        del model

    print("\n=== HASIL ===", flush=True)
    dasar = hasil[0][1]
    for nama, detik, wer in hasil:
        print(f"{nama:38} {detik:6.0f} detik  {dasar / detik:4.1f}x dari sekarang  WER {wer:5.1f}%", flush=True)


if __name__ == "__main__":
    main()
