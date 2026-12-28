"""Baca paket yang ditulis kode Swift dengan pembaca Simak Windows, lalu ubah suaranya.

    python tests/periksa_paket_ios.py siapkan suara.aac
    python tests/periksa_paket_ios.py baca hasil.simak
"""

import sys
import tempfile
import zipfile
from pathlib import Path

import av
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notula import impor, paket_hp  # noqa: E402


def siapkan(path):
    """Suara AAC ADTS 2 detik yang ekornya terpotong, seperti rekaman saat aplikasi dihentikan paksa."""
    with av.open(str(path), "w", format="adts") as f:
        s = f.add_stream("aac", rate=16000, layout="mono")
        gelombang = (np.sin(np.arange(32000) / 12) * 0.3).astype(np.float32)
        for i in range(0, 32000, 1024):
            blok = gelombang[i:i + 1024]
            bingkai = av.AudioFrame.from_ndarray(blok[None, :], format="fltp", layout="mono")
            bingkai.sample_rate = 16000
            f.mux(s.encode(bingkai))
        f.mux(s.encode(None))
    data = Path(path).read_bytes()
    Path(path).write_bytes(data[:-50])


def baca(path):
    assert zipfile.ZipFile(path).testzip() is None
    p = paket_hp.baca_paket(path)
    assert (p.judul, p.rahasia, p.perangkat, p.audio_nama) == ("Rapat iPhone 📱", True, "iPhone", "audio.aac")
    assert [m.teks for m in p.momen] == ["Catatan uji"]
    with tempfile.TemporaryDirectory() as t:
        durasi = impor.ubah_ke_wav(paket_hp.salin_audio(path, p, t), Path(t) / "hasil.wav")
    assert 1.7 < durasi < 2.2, durasi
    print(f"Paket iOS terbaca di sisi Windows, suara {durasi:.2f} detik")


if __name__ == "__main__":
    {"siapkan": siapkan, "baca": baca}[sys.argv[1]](sys.argv[2])
