"""Penghubung ke AI lokal (Ollama) yang berjalan di laptop ini.

Hanya alamat localhost yang diizinkan, supaya isi rapat tidak pernah terkirim keluar
dari laptop lewat modul ini. Jawaban diterima bertahap (streaming), sehingga tampilan
bisa menunjukkan kemajuan dan pekerjaan bisa dibatalkan di tengah jalan.
"""

import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from notula import pengaturan

ALAMAT_BAWAAN = "http://localhost:11434"
HOST_LOKAL = {"localhost", "127.0.0.1", "::1"}
# Tempat pemasang Ollama menaruh aplikasinya untuk satu akun Windows
PROGRAM_OLLAMA = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama app.exe"


class AITidakTersedia(Exception):
    """Ollama tidak berjalan atau model belum diunduh."""


class Dibatalkan(Exception):
    pass


def _bersihkan(teks):
    """Buang bagian 'berpikir' dan pagar kode yang kadang ditambahkan model."""
    teks = re.sub(r"<think>.*?</think>", "", teks, flags=re.S)
    teks = teks.strip()
    cocok = re.match(r"^```(?:markdown|md|json)?\s*\n(.*?)\n```\s*$", teks, flags=re.S)
    return (cocok.group(1) if cocok else teks).strip()


class AILokal:
    def __init__(self, model=None, alamat=ALAMAT_BAWAAN):
        host = urlparse(alamat).hostname
        if host not in HOST_LOKAL:
            raise ValueError(f"AI lokal hanya boleh di laptop ini, bukan {host}")
        self.alamat = alamat.rstrip("/")
        self.model = model or pengaturan.baca()["model_ai"]
        self.statistik = {}

    def _minta(self, jalur, data=None, timeout=5):
        req = urllib.request.Request(
            self.alamat + jalur,
            json.dumps(data).encode() if data is not None else None,
            {"Content-Type": "application/json"},
        )
        return urllib.request.urlopen(req, timeout=timeout)

    def tersedia(self):
        try:
            with self._minta("/api/version", timeout=2) as r:
                return r.status == 200
        except (urllib.error.URLError, OSError):
            return False

    def model_terpasang(self):
        try:
            with self._minta("/api/tags") as r:
                return [m["name"] for m in json.loads(r.read()).get("models", [])]
        except (urllib.error.URLError, OSError):
            return []

    def keadaan(self):
        """'siap', 'mati' (Ollama tidak menjawab), atau 'model' (model belum diunduh)."""
        if not self.tersedia():
            return "mati"
        terpasang = self.model_terpasang()
        return "siap" if self.model in terpasang or f"{self.model}:latest" in terpasang else "model"

    def periksa_siap(self):
        """Lempar AITidakTersedia dengan pesan yang bisa dimengerti pengguna."""
        k = self.keadaan()
        if k == "mati":
            raise AITidakTersedia(
                "AI lokal (Ollama) tidak berjalan. Tekan Jalankan Ollama, atau buka Ollama dari menu Start.")
        if k == "model":
            raise AITidakTersedia(f"Model AI '{self.model}' belum diunduh di Ollama.")

    def panaskan(self, keep_alive="20m"):
        """Muat model ke memori lebih dulu, supaya ringkasan pertama tidak menunggu model dimuat."""
        try:
            with self._minta("/api/generate", {"model": self.model, "keep_alive": keep_alive}, timeout=300) as r:
                r.read()
            return True
        except (urllib.error.URLError, OSError):
            return False

    def lepaskan(self):
        """Buang model dari memori sekarang (keep_alive 0), supaya RAM dan GPU kembali bebas."""
        return self.panaskan(keep_alive=0)

    def tanya(self, sistem, isi, json_saja=False, num_ctx=8192, kemajuan=None, batal=None, aliran=None):
        """Kirim satu pertanyaan, kembalikan jawaban teks.

        `kemajuan(jumlah_potongan)` dipanggil setiap potongan jawaban masuk;
        `aliran(teks_potongan)` menerima potongan teksnya, supaya jawaban bisa tampil sambil ditulis;
        `batal()` dicek setiap potongan, dan bila True pekerjaan dihentikan.
        """
        data = {
            "model": self.model,
            "stream": True,
            "think": False,
            "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": isi}],
            "options": {"temperature": 0.2, "num_ctx": num_ctx},
        }
        if json_saja:
            data["format"] = "json"
        potongan = []
        t = time.perf_counter()
        try:
            with self._minta("/api/chat", data, timeout=1800) as r:
                for baris in r:
                    if batal and batal():
                        raise Dibatalkan()
                    if not baris.strip():
                        continue
                    pesan = json.loads(baris)
                    if "error" in pesan:
                        raise AITidakTersedia(pesan["error"])
                    potongan.append(pesan.get("message", {}).get("content", ""))
                    if aliran and potongan[-1]:
                        aliran(potongan[-1])
                    if kemajuan:
                        kemajuan(len(potongan))
                    if pesan.get("done"):
                        self.statistik = {
                            "detik": time.perf_counter() - t,
                            "token_masuk": pesan.get("prompt_eval_count", 0),
                            "token_keluar": pesan.get("eval_count", 0),
                        }
        except urllib.error.URLError as e:
            raise AITidakTersedia(f"AI lokal tidak bisa dihubungi: {e.reason}") from e
        return _bersihkan("".join(potongan))


def jalankan_ollama(ai=None, program=None, tunggu=30, buka=subprocess.Popen):
    """Buka aplikasi Ollama (bila belum berjalan), lalu tunggu sampai menjawab. True bila berhasil."""
    ai = ai or AILokal()
    if ai.tersedia():
        return True
    program = Path(program or PROGRAM_OLLAMA)
    perintah = [str(program)] if program.exists() else ["ollama", "serve"]
    try:
        buka(perintah, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        return False
    batas = time.monotonic() + tunggu
    while time.monotonic() < batas:
        if ai.tersedia():
            return True
        time.sleep(0.5)
    return False
