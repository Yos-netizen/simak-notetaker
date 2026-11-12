"""Unduh model suara yang tidak ikut di pemasang.

Hanya dari alamat tetap di bawah, hanya setelah pemakai menekan Unduh, dan bisa dilanjutkan bila terputus.
Tidak ada data pemakai yang dikirim: yang dikirim hanya permintaan mengambil berkas.
"""

import os
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from notula import lokasi
from notula.ai_lokal import AITidakTersedia

PESAN_BELUM_ADA = "Model suara belum ada di laptop ini. Unduh dulu dari Beranda, lalu rapat dilanjutkan sendiri."

HF_WHISPER = "https://huggingface.co/Zoont/faster-whisper-large-v3-turbo-int8-ct2/resolve/main/"
GH_SIDIK = "https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/"
FOLDER_WHISPER = "faster-whisper-large-v3-turbo-int8"
BERKAS_SIDIK = "3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx"

# Hanya host ini (dan turunannya) yang boleh dihubungi, termasuk setelah pengalihan
HOST_BOLEH = ("huggingface.co", "hf.co", "github.com", "githubusercontent.com")


def _berkas(kelompok, label, url, tujuan, perkiraan_mb):
    return {"kelompok": kelompok, "label": label, "url": url, "tujuan": tujuan, "perkiraan_mb": perkiraan_mb}


def daftar_berkas():
    whisper = lokasi.MODEL / FOLDER_WHISPER
    return [
        _berkas("Transkrip (Whisper)", "model.bin", HF_WHISPER + "model.bin", whisper / "model.bin", 814),
        _berkas("Transkrip (Whisper)", "config.json", HF_WHISPER + "config.json", whisper / "config.json", 1),
        _berkas("Transkrip (Whisper)", "preprocessor_config.json", HF_WHISPER + "preprocessor_config.json",
                whisper / "preprocessor_config.json", 1),
        _berkas("Transkrip (Whisper)", "tokenizer.json", HF_WHISPER + "tokenizer.json", whisper / "tokenizer.json", 3),
        _berkas("Transkrip (Whisper)", "vocabulary.json", HF_WHISPER + "vocabulary.json", whisper / "vocabulary.json", 1),
        _berkas("Pemisah pembicara", BERKAS_SIDIK, GH_SIDIK + BERKAS_SIDIK,
                lokasi.MODEL / "diarization" / BERKAS_SIDIK, 28),
    ]


def daftar_berkas_openvino():
    """Model OpenVINO (mesin transkrip cepat), versi tetap dari Hugging Face. Terpisah dari model bawaan di atas."""
    from notula import mesin_openvino as mo

    dasar = f"https://huggingface.co/{mo.REPO_MODEL}/resolve/{mo.REVISI_MODEL}/"
    folder = lokasi.MODEL / mo.FOLDER_MODEL_BAWAAN
    return [_berkas("Mesin cepat (OpenVINO)", nama, dasar + nama, folder / nama, round(ukuran / 1_000_000, 1))
            for nama, ukuran in mo.BERKAS_MODEL]


class ModelBelumAda(AITidakTersedia):
    """Model suara belum diunduh: rapat ditahan, bukan gagal, dan dilanjutkan setelah unduhan selesai."""


def keadaan(berkas=None):
    kurang = [b for b in (berkas or daftar_berkas()) if not Path(b["tujuan"]).exists()]
    kelompok = {}
    for b in kurang:
        kelompok[b["kelompok"]] = kelompok.get(b["kelompok"], 0) + b["perkiraan_mb"]
    return {"lengkap": not kurang, "kurang": [{"nama": k, "mb": v} for k, v in kelompok.items()],
            "total_mb": sum(kelompok.values()),
            "alamat": sorted({urllib.parse.urlsplit(b["url"]).netloc for b in kurang})}


def host_boleh(url, boleh_lokal=False):
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if boleh_lokal and host in ("127.0.0.1", "localhost"):
        return True
    return any(host == h or host.endswith("." + h) for h in HOST_BOLEH)


class _Pengalihan(urllib.request.HTTPRedirectHandler):
    def __init__(self, boleh_lokal):
        self.boleh_lokal = boleh_lokal

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not host_boleh(newurl, self.boleh_lokal):
            raise urllib.error.URLError("Pengalihan ke alamat yang tidak dikenal ditolak.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Dibatalkan(Exception):
    pass


class Pengunduh:
    def __init__(self, berkas=None, boleh_lokal=False, saat_selesai=None, daftar=None):
        """`berkas`: daftar tetap; `daftar`: fungsi yang menyusun daftar saat dibutuhkan (bawaan: model suara dan pembicara)."""
        self._berkas = berkas
        self._daftar = daftar
        self._boleh_lokal = boleh_lokal
        self._saat_selesai = saat_selesai
        self._kunci = threading.Lock()
        self._batal = threading.Event()
        self._thread = None
        self._status = {"aktif": False, "selesai": False, "galat": "", "persen": 0, "berkas": ""}

    def status(self):
        with self._kunci:
            return dict(self._status)

    def _ubah(self, **nilai):
        with self._kunci:
            self._status.update(nilai)

    def mulai(self):
        with self._kunci:
            if self._status["aktif"]:
                return False
            self._status.update(aktif=True, selesai=False, galat="", persen=0, berkas="")
        self._batal.clear()
        self._thread = threading.Thread(target=self._kerjakan, daemon=True)
        self._thread.start()
        return True

    def batal(self):
        self._batal.set()

    def tunggu(self, detik=30):
        if self._thread:
            self._thread.join(detik)

    def _kerjakan(self):
        berkas = self._berkas or (self._daftar or daftar_berkas)()
        kurang = [b for b in berkas if not Path(b["tujuan"]).exists()]
        total = sum(b["perkiraan_mb"] for b in kurang) * 1_000_000 or 1
        selesai_byte = 0
        try:
            for b in kurang:
                self._ubah(berkas=b["label"])
                dasar = selesai_byte

                def lapor(n, dasar=dasar):
                    self._ubah(persen=min(99, int((dasar + n) * 100 / total)))

                selesai_byte += self._unduh_satu(b, lapor)
            self._ubah(aktif=False, selesai=True, persen=100, berkas="")
            if self._saat_selesai:
                self._saat_selesai()
        except Dibatalkan:
            self._ubah(aktif=False, galat="Unduhan dihentikan. Tekan Unduh lagi untuk melanjutkan.")
        except (urllib.error.URLError, OSError, ValueError) as e:
            self._ubah(aktif=False, galat=_jelaskan(e))

    def _unduh_satu(self, b, lapor):
        tujuan = Path(b["tujuan"])
        tujuan.parent.mkdir(parents=True, exist_ok=True)
        sebagian = tujuan.with_name(tujuan.name + ".part")
        if not host_boleh(b["url"], self._boleh_lokal):
            raise ValueError("Alamat unduhan tidak dikenal.")
        sudah = sebagian.stat().st_size if sebagian.exists() else 0
        permintaan = urllib.request.Request(b["url"], headers={"User-Agent": "Simak"})
        if sudah:
            permintaan.add_header("Range", f"bytes={sudah}-")
        buka = urllib.request.build_opener(_Pengalihan(self._boleh_lokal)).open
        try:
            tanggapan = buka(permintaan, timeout=60)
        except urllib.error.HTTPError as e:
            if e.code == 416 and sudah:  # sudah lengkap, tinggal diberi nama
                os.replace(sebagian, tujuan)
                return sudah
            raise
        with tanggapan:
            lanjut = sudah and tanggapan.status == 206
            if sudah and not lanjut:
                sudah = 0  # server tidak mendukung lanjutan: ulang dari awal
            sisa = tanggapan.headers.get("Content-Length")
            diharapkan = sudah + int(sisa) if sisa and sisa.isdigit() else None
            with open(sebagian, "ab" if lanjut else "wb") as f:
                ditulis = sudah
                while True:
                    if self._batal.is_set():
                        raise Dibatalkan()
                    potong = tanggapan.read(1024 * 256)
                    if not potong:
                        break
                    f.write(potong)
                    ditulis += len(potong)
                    lapor(ditulis)
        if diharapkan is not None and ditulis != diharapkan:
            raise OSError("Unduhan terputus sebelum selesai.")
        os.replace(sebagian, tujuan)
        return ditulis


def _jelaskan(e):
    if isinstance(e, urllib.error.HTTPError):
        return f"Server menolak unduhan (kode {e.code}). Coba lagi nanti."
    if isinstance(e, urllib.error.URLError):
        return "Tidak bisa terhubung ke internet. Periksa sambungan, lalu tekan Unduh lagi; unduhan dilanjutkan."
    if isinstance(e, OSError) and getattr(e, "errno", None) == 28:
        return "Ruang disk tidak cukup untuk mengunduh model."
    return f"{e} Tekan Unduh lagi untuk melanjutkan."
