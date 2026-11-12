"""Mesin transkrip cepat lewat OpenVINO (GPU, CPU, atau NPU Intel), sebagai pilihan selain faster-whisper di CPU.

Hasil uji banding 12-11-2026 (lihat uji/HASIL-UJI-MESIN.md): pada potongan rapat nyata 152 detik, OpenVINO GPU
(Intel Arc) sama tepatnya dengan faster-whisper (WER 6,4% berbanding 6,4%) dan 4,5 kali lebih cepat.

Hal yang berbeda dari faster-whisper, dan ditangani di sini:
- OpenVINO tidak punya penyaring hening. Rekaman dipotong per ucapan dengan VAD Silero bawaan faster-whisper,
  lalu hanya potongan ucapan yang dikirim ke mesin. Bagian hening tidak dikerjakan sama sekali.
- GPU OpenVINO hanya mendukung beam 1, dan jendela kerja Whisper 30 detik, jadi potongan dibatasi sekitar 28 detik.
- Model harus berbentuk stateful (misalnya OpenVINO/whisper-large-v3-turbo-int8-ov); model komunitas bentuk lama gagal.

Semua bagian yang butuh paket openvino_genai diimpor saat dipakai, supaya Simak tetap jalan tanpa paket itu.
"""

import importlib.util
from dataclasses import dataclass
from pathlib import Path

LAJU = 16000
FOLDER_MODEL_BAWAAN = "openvino-whisper-large-v3-turbo-int8"
REPO_MODEL = "OpenVINO/whisper-large-v3-turbo-int8-ov"
BATAS_POTONGAN = 28.0  # detik; Whisper bekerja dengan jendela 30 detik
JEDA_GABUNG = 2.0  # ucapan yang berjarak kurang dari ini digabung selama potongan belum melewati batas
BANTAL = 0.2  # detik hening yang disisakan di kiri dan kanan tiap potongan supaya kata tidak terpotong
PERANGKAT = ("GPU", "CPU", "NPU")


@dataclass
class HasilSegmen:
    mulai: float
    selesai: float
    teks: str


def paket_terpasang():
    """True bila paket openvino_genai ada (tanpa mengimpornya)."""
    return importlib.util.find_spec("openvino_genai") is not None


def model_terpasang(folder):
    """True bila folder model memuat berkas utama OpenVINO."""
    folder = Path(folder)
    return (folder / "openvino_encoder_model.xml").exists() and (folder / "openvino_decoder_model.xml").exists()


def perangkat_tersedia():
    """Perangkat yang dikenali OpenVINO, misalnya ['CPU', 'GPU', 'NPU']. Kosong bila paket tidak ada atau gagal."""
    if not paket_terpasang():
        return []
    try:
        from openvino import Core

        return [d for d in Core().available_devices if d.split(".")[0] in PERANGKAT]
    except Exception:
        return []


def kelompokkan_ucapan(potongan, batas=BATAS_POTONGAN, jeda=JEDA_GABUNG, bantal=BANTAL, total=None):
    """Gabungkan potongan ucapan (daftar (mulai, selesai) dalam detik) menjadi kelompok tidak lebih dari `batas` detik.

    Dua ucapan digabung bila jaraknya kurang dari `jeda` dan hasilnya tidak melewati `batas`. Potongan yang sendiri
    sudah lebih panjang dari `batas` dibelah rata. Tiap kelompok diberi `bantal` di kiri dan kanan.
    """
    kelompok = []
    for mulai, selesai in sorted(potongan):
        while selesai - mulai > batas:  # ucapan tunggal terlalu panjang: belah
            kelompok.append([mulai, mulai + batas])
            mulai += batas
        if kelompok and mulai - kelompok[-1][1] < jeda and selesai - kelompok[-1][0] <= batas:
            kelompok[-1][1] = selesai
        else:
            kelompok.append([mulai, selesai])
    hasil = []
    for mulai, selesai in kelompok:
        a, b = max(0.0, mulai - bantal), selesai + bantal
        if total is not None:
            b = min(b, total)
        hasil.append((a, b))
    return hasil


def potong_ucapan(audio):
    """VAD Silero (bawaan faster-whisper): daftar (mulai, selesai) dalam detik untuk sampel mono 16 kHz."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    pilihan = VadOptions(max_speech_duration_s=BATAS_POTONGAN - 2.0)
    return [(p["start"] / LAJU, p["end"] / LAJU) for p in get_speech_timestamps(audio, pilihan)]


class MesinOpenVINO:
    """Satu pipa OpenVINO pada satu perangkat. Dimuat saat pertama dipakai (memuat GPU sekitar 6 sampai 8 detik)."""

    def __init__(self, folder_model, perangkat="GPU", bahasa="id"):
        self.folder_model = Path(folder_model)
        self.perangkat = perangkat
        self.bahasa = bahasa
        self._pipa = None

    def _muat(self):
        if self._pipa is None:
            import openvino_genai as ov

            self._pipa = ov.WhisperPipeline(str(self.folder_model), self.perangkat)
        return self._pipa

    def transkrip(self, path, petunjuk=None, kemajuan=None, batal=None):
        """Transkrip satu file audio. Mengembalikan daftar HasilSegmen dengan waktu relatif terhadap file.

        `kemajuan(fraksi)` dipanggil setelah tiap potongan; `batal()` dicek sebelum tiap potongan.
        """
        from faster_whisper.audio import decode_audio

        from notula.transkripsi import Dibatalkan

        audio = decode_audio(str(path), sampling_rate=LAJU)
        total = len(audio) / LAJU
        kelompok = kelompokkan_ucapan(potong_ucapan(audio), total=total)
        pipa = self._muat()
        opsi = {"language": f"<|{self.bahasa}|>", "task": "transcribe", "num_beams": 1, "return_timestamps": True}
        if petunjuk:
            opsi["hotwords"] = petunjuk
        hasil = []
        for i, (mulai, selesai) in enumerate(kelompok):
            if batal and batal():
                raise Dibatalkan()
            sampel = audio[int(mulai * LAJU):int(selesai * LAJU)].tolist()
            keluaran = pipa.generate(sampel, **opsi)
            for c in keluaran.chunks:
                teks = c.text.strip()
                if teks:
                    hasil.append(HasilSegmen(mulai + c.start_ts, min(mulai + c.end_ts, total), teks))
            if kemajuan:
                kemajuan((i + 1) / len(kelompok))
        if kemajuan:
            kemajuan(1.0)
        return hasil
