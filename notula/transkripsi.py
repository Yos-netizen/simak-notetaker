"""Transkripsi lokal dengan faster-whisper: dua jalur ditranskrip terpisah, lalu digabung.

Jalur mikrofon diberi label nama pemilik laptop, jalur audio sistem diberi label
peserta online. Bila speaker laptop dipakai (bukan earbuds), suara peserta bisa ikut
tertangkap mikrofon; segmen mikrofon yang isinya sama dengan segmen sistem pada waktu
yang sama dianggap gema dan dibuang.
"""

import os
from pathlib import Path

from rapidfuzz import fuzz

from notula import lokasi, pengaturan
from notula.glosarium import FILE_GLOSARIUM, baca_glosarium, pilih_petunjuk, urutkan_menurut_frekuensi
from notula.penyimpanan import Segmen
from notula.unduh import PESAN_BELUM_ADA, ModelBelumAda
from notula.perekam import NAMA_MIKROFON, NAMA_SISTEM, berkas_audio

LABEL_SISTEM = "Peserta online"
# Uji WER 24-10-2026 (bacaan Lukas 15, dengan kamus): turbo int8 10,7% dalam 74 detik, 818 MB;
# medium 14,5% dalam 105 detik, 1,5 GB. Turbo lebih tepat, lebih cepat, dan lebih kecil.
MODEL_BAWAAN = "large-v3-turbo-int8"


def label_mikrofon():
    """Label jalur mikrofon: nama pemilik laptop dari pengaturan."""
    return pengaturan.nama_pemilik()
AMBANG_GEMA = 70  # kemiripan teks 0 sampai 100


class Dibatalkan(Exception):
    pass


def jam(detik):
    """Format waktu untuk rujukan: mm:ss, atau hh:mm:ss bila lebih dari satu jam."""
    m, d = divmod(int(detik), 60)
    j, m = divmod(m, 60)
    return f"{j:02d}:{m:02d}:{d:02d}" if j else f"{m:02d}:{d:02d}"


def teks_berlabel(segmen):
    return "".join(f"[{jam(s.mulai)}] {s.pembicara}: {s.teks}\n" for s in segmen)


def buang_gema(segmen_mikrofon, segmen_sistem):
    """Buang segmen mikrofon yang hanya gema dari speaker (waktu bertumpuk dan teks mirip)."""
    hasil = []
    for m in segmen_mikrofon:
        gema = any(
            min(m.selesai, s.selesai) > max(m.mulai, s.mulai)
            and fuzz.partial_ratio(m.teks.lower(), s.teks.lower()) >= AMBANG_GEMA
            for s in segmen_sistem
        )
        if not gema:
            hasil.append(m)
    return hasil


def gabung(*kelompok):
    return sorted((s for k in kelompok for s in k), key=lambda s: (s.mulai, s.sumber))


def jumlah_thread():
    """Delapan thread sudah cukup: lebih banyak tidak mempercepat (uji 29-10-2026), karena yang menahan adalah memori."""
    return max(2, min(8, (os.cpu_count() or 4) // 2))


class Transkriptor:
    def __init__(self, nama_model=None, bahasa="id", folder_model=None, petunjuk=None):
        """`petunjuk`: kata petunjuk Whisper. None berarti diambil dari glosarium setiap kali
        mentranskrip (jadi suntingan glosarium langsung berlaku); string kosong mematikannya."""
        nama_model = nama_model or MODEL_BAWAAN
        self.nama_model = nama_model
        self.bahasa = bahasa
        self.folder_model = Path(folder_model or lokasi.MODEL) / f"faster-whisper-{nama_model}"
        self.petunjuk = petunjuk
        self.teks_rapat_lalu = ""  # untuk mengurutkan kamus menurut istilah yang sering muncul
        self.petunjuk_tidak_muat = []  # istilah yang tidak muat di batas Whisper, untuk peringatan
        self._model = None

    def _hitung_token(self, teks):
        tokenizer = getattr(self.model, "hf_tokenizer", None)
        if tokenizer is None:
            return len(teks) // 3  # perkiraan kasar bila tokenizer tidak tersedia
        return len(tokenizer.encode(" " + teks.strip()).ids)

    def _kata_petunjuk(self):
        if self.petunjuk is not None:
            return self.petunjuk or None
        if not FILE_GLOSARIUM.exists():
            return None
        istilah = urutkan_menurut_frekuensi(baca_glosarium(), self.teks_rapat_lalu)
        teks, self.petunjuk_tidak_muat = pilih_petunjuk(istilah, self._hitung_token)
        return teks or None

    @property
    def model(self):
        if self._model is None:
            if not (self.folder_model / "model.bin").exists():
                raise ModelBelumAda(PESAN_BELUM_ADA)
            from faster_whisper import WhisperModel

            self._model = WhisperModel(str(self.folder_model), device="cpu", compute_type="int8", cpu_threads=jumlah_thread())
        return self._model

    def transkrip_jalur(self, path, sumber, pembicara, kemajuan=None, batal=None):
        """Transkrip satu file audio. `kemajuan(fraksi)` dipanggil berkala, `batal()` dicek per segmen."""
        segmen_mentah, info = self.model.transcribe(
            str(path),
            language=self.bahasa,
            vad_filter=True,
            beam_size=1 if pengaturan.baca().get("mode_cepat") else 5,
            condition_on_previous_text=False,  # mengurangi pengulangan dan halusinasi di rekaman panjang
            hotwords=self._kata_petunjuk(),
        )
        hasil = []
        for s in segmen_mentah:
            if batal and batal():
                raise Dibatalkan()
            # Aturan bawaan Whisper untuk bagian yang kemungkinan besar bukan ucapan
            if s.no_speech_prob > 0.6 and s.avg_logprob < -1.0:
                continue
            teks = s.text.strip()
            if teks:
                hasil.append(Segmen(s.start, s.end, sumber, pembicara, teks))
            if kemajuan and info.duration:
                kemajuan(min(s.end / info.duration, 1.0))
        if kemajuan:
            kemajuan(1.0)
        return hasil

    def transkrip_rapat(self, penyimpanan, rapat_id, kemajuan=None, batal=None):
        """Transkrip kedua jalur rapat dan simpan hasilnya. Mengembalikan daftar segmen."""
        rapat = penyimpanan.ambil_rapat(rapat_id)
        self.teks_rapat_lalu = penyimpanan.semua_teks()
        jalur = [
            (berkas_audio(rapat.folder, NAMA_MIKROFON), "mikrofon", label_mikrofon()),
            (berkas_audio(rapat.folder, NAMA_SISTEM), "sistem", LABEL_SISTEM),
        ]
        jalur = [j for j in jalur if j[0].exists()]
        hasil = {}
        for urutan, (path, sumber, pembicara) in enumerate(jalur):
            def lapor(f, urutan=urutan):
                if kemajuan:
                    kemajuan((urutan + f) / len(jalur))

            hasil[sumber] = self.transkrip_jalur(path, sumber, pembicara, lapor, batal)

        segmen = gabung(buang_gema(hasil.get("mikrofon", []), hasil.get("sistem", [])), hasil.get("sistem", []))
        penyimpanan.simpan_segmen(rapat_id, segmen)
        return segmen
