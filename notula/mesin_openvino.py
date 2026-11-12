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
REPO_MODEL = "OpenVINO/whisper-large-v3-turbo-int8-ov"  # lisensi MIT, bentuk stateful
# Versi tetap (commit) model yang sudah diuji 12-11-2026, supaya yang diunduh selalu berkas yang sama
REVISI_MODEL = "b568445dd5dc8c695bde596f8acbb4694fd6ba64"
BERKAS_MODEL = (  # (nama berkas, ukuran dalam byte); README dan .gitattributes tidak perlu
    ("added_tokens.json", 34648), ("config.json", 1192), ("generation_config.json", 3767), ("merges.txt", 493869),
    ("normalizer.json", 52666), ("openvino_config.json", 622), ("openvino_decoder_model.bin", 172534710),
    ("openvino_decoder_model.xml", 391642), ("openvino_detokenizer.bin", 736198), ("openvino_detokenizer.xml", 9779),
    ("openvino_encoder_model.bin", 645332592), ("openvino_encoder_model.xml", 1518660), ("openvino_tokenizer.bin", 1898973),
    ("openvino_tokenizer.xml", 27091), ("preprocessor_config.json", 357), ("special_tokens_map.json", 2186),
    ("tokenizer.json", 3930645), ("tokenizer_config.json", 282873), ("vocab.json", 835528),
)
UKURAN_MODEL_MB = round(sum(u for _, u in BERKAS_MODEL) / 1_000_000)
BATAS_POTONGAN = 28.0  # detik; Whisper bekerja dengan jendela 30 detik
JEDA_GABUNG = 2.0  # ucapan yang berjarak kurang dari ini digabung selama potongan belum melewati batas
BANTAL = 0.2  # detik hening yang disisakan di kiri dan kanan tiap potongan supaya kata tidak terpotong
PERANGKAT = ("GPU", "CPU", "NPU")


@dataclass
class HasilSegmen:
    mulai: float
    selesai: float
    teks: str


_paket_ada = None  # hasil pemeriksaan disimpan: memuat paket makan waktu sekitar satu detik


def paket_terpasang():
    """True bila openvino dan openvino_genai benar-benar bisa dimuat.

    Hanya mencari berkasnya tidak cukup: di Simak terpasang, kode Python paketnya ikut terbungkus walau komponen
    mesin cepat tidak dipasang, sedangkan pustaka aslinya (DLL) tidak ada. Karena itu paketnya dicoba dimuat.
    """
    global _paket_ada
    if _paket_ada is None:
        _paket_ada = False
        if importlib.util.find_spec("openvino_genai") is not None:
            try:
                import openvino  # noqa: F401
                import openvino_genai  # noqa: F401

                _paket_ada = True
            except (Exception, SystemExit):
                # ImportError, OSError bila DLL tidak cocok, atau SystemExit: paket OpenVINO tanpa pustakanya
                # menghentikan seluruh program dengan pesan "Please set the OPENVINO_LIB_PATHS"
                _paket_ada = False
    return _paket_ada


def model_terpasang(folder):
    """True bila semua berkas model ada. Unduhan baru diberi nama asli setelah utuh, jadi ada berarti lengkap."""
    folder = Path(folder)
    return all((folder / nama).exists() for nama, _ in BERKAS_MODEL)


def perangkat_tersedia():
    """Perangkat yang dikenali OpenVINO, misalnya ['CPU', 'GPU', 'NPU']. Kosong bila paket tidak ada atau gagal."""
    if not paket_terpasang():
        return []
    try:
        from openvino import Core

        return [d for d in Core().available_devices if d.split(".")[0] in PERANGKAT]
    except Exception:
        return []


def daftar_perangkat():
    """Perangkat OpenVINO beserta namanya: [{'kode': 'GPU', 'nama': 'Intel(R) Arc(TM) Graphics'}, ...]."""
    kode = perangkat_tersedia()
    if not kode:
        return []
    from openvino import Core

    inti = Core()
    hasil = []
    for k in kode:
        try:
            nama = str(inti.get_property(k, "FULL_DEVICE_NAME"))
        except Exception:
            nama = k
        hasil.append({"kode": k, "nama": nama})
    return hasil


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
