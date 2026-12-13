"""Transkripsi lokal dengan faster-whisper: dua jalur ditranskrip terpisah, lalu digabung.

Jalur mikrofon diberi label nama pemilik laptop, jalur audio sistem diberi label
peserta online. Bila speaker laptop dipakai (bukan earbuds), suara peserta bisa ikut
tertangkap mikrofon; segmen mikrofon yang isinya sama dengan segmen sistem pada waktu
yang sama dianggap gema dan dibuang.
"""

import hashlib
import os
import threading
import time
from pathlib import Path

from rapidfuzz import fuzz

from notula import lokasi, mesin_openvino, pengaturan
from notula.glosarium import FILE_GLOSARIUM, baca_glosarium, pilih_petunjuk, urutkan_menurut_frekuensi
from notula.penyimpanan import Segmen
from notula.titik_simpan import TitikSimpan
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
        self.mesin_aktif = "cpu"  # mesin yang dipakai pada transkrip terakhir: "cpu", "openvino-gpu", atau "openvino-cpu"
        self.catatan_mesin = ""  # pesan untuk pemakai bila mesin pilihan tidak siap atau gagal lalu jatuh ke CPU
        self.ringkasan_kerja = {}  # per jalur: detik, dan asal hasilnya; untuk laporan dan pengukuran
        self._titik = None  # TitikSimpan rapat yang sedang dikerjakan
        self._kunci_model = threading.Lock()  # dua jalur yang berjalan bersamaan tidak boleh memuat model dua kali
        self._model = None
        self._mesin_ov = None
        self._perangkat_ov = None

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
            with self._kunci_model:
                if self._model is None:
                    if not (self.folder_model / "model.bin").exists():
                        raise ModelBelumAda(PESAN_BELUM_ADA)
                    from faster_whisper import WhisperModel

                    self._model = WhisperModel(str(self.folder_model), device="cpu", compute_type="int8", cpu_threads=jumlah_thread())
        return self._model

    def _mesin_cepat(self):
        """Mesin OpenVINO sesuai pengaturan `mesin_transkrip`, atau None bila CPU yang dipilih atau mesinnya belum siap.

        Bawaan adalah "cpu" (faster-whisper): pilihan lain hanya dipakai bila pemakai memilihnya, dan selalu ada
        jalan kembali ke CPU supaya transkrip tidak pernah gagal hanya karena mesin cepatnya bermasalah.
        """
        pilihan = pengaturan.baca().get("mesin_transkrip", "cpu")
        otomatis = pilihan == "otomatis"  # GPU bila siap; bila tidak, CPU tanpa pesan (pemakai tidak meminta GPU secara khusus)
        if otomatis:
            pilihan = "openvino-gpu"
        if pilihan not in ("openvino-gpu", "openvino-cpu"):
            return None
        perangkat = "GPU" if pilihan.endswith("gpu") else "CPU"
        folder = lokasi.MODEL / mesin_openvino.FOLDER_MODEL_BAWAAN
        if self._perangkat_ov is None:
            self._perangkat_ov = mesin_openvino.perangkat_tersedia()
        if not (mesin_openvino.paket_terpasang() and mesin_openvino.model_terpasang(folder) and perangkat in self._perangkat_ov):
            if not otomatis:
                self.catatan_mesin = "Mesin cepat belum siap di laptop ini, jadi Simak memakai CPU."
            return None
        if self._mesin_ov is None or self._mesin_ov.perangkat != perangkat:
            self._mesin_ov = mesin_openvino.MesinOpenVINO(folder, perangkat, self.bahasa)
        return self._mesin_ov

    def _transkrip_cepat(self, path, sumber, pembicara, kemajuan, batal):
        """Coba mesin cepat. Mengembalikan daftar segmen, atau None bila tidak dipakai atau gagal (CPU mengambil alih)."""
        mesin = self._mesin_cepat()
        if mesin is None:
            return None
        try:
            hasil = mesin.transkrip(path, self._kata_petunjuk(), kemajuan, batal)
        except Dibatalkan:
            raise
        except Exception as e:
            self._mesin_ov = None
            self.catatan_mesin = f"Mesin cepat gagal ({type(e).__name__}), jadi Simak memakai CPU."
            return None
        self.mesin_aktif = f"openvino-{mesin.perangkat.lower()}"
        self.catatan_mesin = ""
        return [Segmen(s.mulai, s.selesai, sumber, pembicara, s.teks) for s in hasil]

    def transkrip_jalur(self, path, sumber, pembicara, kemajuan=None, batal=None):
        """Transkrip satu file audio. `kemajuan(fraksi)` dipanggil berkala, `batal()` dicek per segmen."""
        cepat = self._transkrip_cepat(path, sumber, pembicara, kemajuan, batal)
        if cepat is not None:
            return cepat
        self.mesin_aktif = "cpu"
        return self.transkrip_cpu(path, sumber, pembicara, kemajuan, batal)

    def transkrip_cpu(self, path, sumber, pembicara, kemajuan=None, batal=None):
        """Jalur Standar (faster-whisper di CPU). Dipanggil juga oleh uji kecepatan mesin, yang membandingkannya dengan mesin cepat."""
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

    def sidik_petunjuk(self):
        """Ciri kata petunjuk: berubah bila glosarium disunting, supaya hasil lama tidak dipakai untuk kamus yang baru."""
        if self.petunjuk is not None:
            return "p" + hashlib.sha1(self.petunjuk.encode("utf-8")).hexdigest()[:12]
        try:
            st = FILE_GLOSARIUM.stat()
        except OSError:
            return "tanpa-glosarium"
        return f"g{st.st_size}:{st.st_mtime_ns}"

    def identitas_titik(self):
        """Pengenal mesin dan pengaturan yang memengaruhi hasil. Titik simpan hanya dipakai bila ini sama."""
        atur = pengaturan.baca()
        return (f"lokal:{self.nama_model}:{self.bahasa}:{atur.get('mesin_transkrip', 'cpu')}:"
                f"{int(bool(atur.get('mode_cepat')))}:{self.sidik_petunjuk()}")

    def _jalur_dengan_titik(self, path, sumber, pembicara, lapor, batal):
        """Transkrip satu jalur, atau ambil hasilnya dari titik simpan bila jalur ini sudah selesai sebelumnya."""
        mulai = time.monotonic()
        tersimpan = self._titik.ambil_jalur(sumber, path, pembicara) if self._titik else None
        if tersimpan is not None:
            lapor(1.0)
            self.ringkasan_kerja[sumber] = {"detik": round(time.monotonic() - mulai, 2), "dari_titik_simpan": True}
            return tersimpan
        hasil = self.transkrip_jalur(path, sumber, pembicara, lapor, batal)
        if self._titik:
            self._titik.simpan_jalur(sumber, path, hasil)
        self.ringkasan_kerja.setdefault(sumber, {}).update({"detik": round(time.monotonic() - mulai, 2), "dari_titik_simpan": False})
        return hasil

    def _transkrip_semua(self, jalur, kemajuan, batal):
        """Kerjakan semua jalur. Di laptop berurutan: satu model Whisper sudah memakai seluruh prosesor dan memori."""
        hasil = {}
        for urutan, (path, sumber, pembicara) in enumerate(jalur):
            def lapor(f, urutan=urutan):
                if kemajuan:
                    kemajuan((urutan + f) / len(jalur))

            hasil[sumber] = self._jalur_dengan_titik(path, sumber, pembicara, lapor, batal)
        return hasil

    def transkrip_rapat(self, penyimpanan, rapat_id, kemajuan=None, batal=None):
        """Transkrip kedua jalur rapat dan simpan hasilnya. Mengembalikan daftar segmen.

        Selama berjalan, hasil tiap jalur disimpan di titik simpan (folder rapat). Bila terhenti, pekerjaan
        berikutnya melanjutkan dari sana. Titik simpan dihapus setelah transkrip resmi tersimpan.
        """
        rapat = penyimpanan.ambil_rapat(rapat_id)
        self.teks_rapat_lalu = penyimpanan.semua_teks()
        jalur = [
            (berkas_audio(rapat.folder, NAMA_MIKROFON), "mikrofon", label_mikrofon()),
            (berkas_audio(rapat.folder, NAMA_SISTEM), "sistem", LABEL_SISTEM),
        ]
        jalur = [j for j in jalur if j[0].exists()]
        self.ringkasan_kerja = {}
        self._titik = TitikSimpan(rapat.folder, self.identitas_titik())
        try:
            hasil = self._transkrip_semua(jalur, kemajuan, batal)
            segmen = gabung(buang_gema(hasil.get("mikrofon", []), hasil.get("sistem", [])), hasil.get("sistem", []))
            penyimpanan.simpan_segmen(rapat_id, segmen)
            self._titik.bersihkan()
        finally:
            self._titik = None
        return segmen
