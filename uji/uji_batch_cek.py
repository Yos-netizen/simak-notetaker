"""Cek apakah mode berkelompok faster-whisper berjalan di laptop ini (sebelumnya berhenti tanpa pesan)."""

import sys
import time
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

from faster_whisper import BatchedInferencePipeline, WhisperModel  # noqa: E402

from notula import lokasi  # noqa: E402

model = WhisperModel(str(lokasi.MODEL / "faster-whisper-large-v3-turbo-int8"), device="cpu", compute_type="int8", cpu_threads=12)
mulai = time.time()
segmen, _ = BatchedInferencePipeline(model).transcribe(
    str(AKAR / "rekaman" / "uji" / "Uji-Mikrofon-24-10-2026_213738.wav"), language="id", beam_size=5, batch_size=8)
print("selesai", round(time.time() - mulai), "detik, huruf:", len(" ".join(s.text for s in segmen)), flush=True)
