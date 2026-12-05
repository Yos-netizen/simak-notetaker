"""Daftar layanan AI awan dan adapter untuk layanan berbentuk OpenAI (OpenAI, DeepSeek, Qwen, OpenRouter, Groq, Mistral).

Gemini punya adapter sendiri di penyedia.py. Aturan keamanan yang sama berlaku untuk semua layanan awan:
- alamat dikunci di sini (satu host per layanan); localhost hanya untuk tes dengan server tiruan;
- kunci dibaca dari Windows Credential Manager setiap kali dipakai, dikirim lewat header, dan dibersihkan dari pesan galat;
- awan hanya dipakai bila dipilih, disetujui, dan kunci ada; rapat Rahasia tidak pernah ke awan (lihat penyedia.py).
"""

import json
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

from notula import kunci as brankas
from notula import pengaturan
from notula.ai_lokal import HOST_LOKAL, AITidakTersedia, Dibatalkan, _bersihkan

KODE_SEMENTARA = (429, 500, 502, 503, 504)
POLA_MODEL_AWAN = re.compile(r"[A-Za-z0-9._:/\-]{3,80}")

# Urutan ini juga urutan tampil di Pengaturan. 'harga' sengaja umum: harga berubah, cek di situs layanan.
LAYANAN = {
    "gemini": {"nama": "Gemini (Google)", "jenis": "gemini", "alamat": "https://generativelanguage.googleapis.com",
               "model": "gemini-3.6-flash", "situs": "aistudio.google.com/apikey",
               "harga": "Ada jalur gratis dengan batas harian.",
               "catatan": "Pada jalur gratis Google AI Studio, isi yang dikirim bisa dipakai Google untuk meningkatkan produknya."},
    "openai": {"nama": "OpenAI", "jenis": "openai", "alamat": "https://api.openai.com/v1", "model": "gpt-6.1-terra", "suara_model": "whisper-1",
               "situs": "platform.openai.com/api-keys", "harga": "Berbayar sesuai pemakaian."},
    "claude": {"nama": "Claude (Anthropic)", "jenis": "anthropic", "alamat": "https://api.anthropic.com", "model": "claude-haiku-5-5",
               "situs": "console.anthropic.com/settings/keys", "harga": "Berbayar sesuai pemakaian."},
    "deepseek": {"nama": "DeepSeek", "jenis": "openai", "alamat": "https://api.deepseek.com", "model": "deepseek-flash",
                 "situs": "platform.deepseek.com/api_keys", "harga": "Berbayar, umumnya murah.", "catatan": "Server DeepSeek berada di Tiongkok."},
    "qwen": {"nama": "Qwen (Alibaba Cloud)", "jenis": "openai",
             "alamat": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "model": "qwen-plus",
             "situs": "modelstudio.console.alibabacloud.com", "harga": "Berbayar; akun baru kadang dapat kuota gratis.",
             "catatan": "Alibaba Cloud memproses data di luar Indonesia."},
    "openrouter": {"nama": "OpenRouter", "jenis": "openai", "alamat": "https://openrouter.ai/api/v1",
                   "model": "deepseek/deepseek-chat", "situs": "openrouter.ai/keys",
                   "harga": "Satu kunci untuk banyak model, bayar sesuai pemakaian.",
                   "catatan": "OpenRouter meneruskan isi rapat ke penyedia model yang Anda pilih."},
    "groq": {"nama": "Groq", "jenis": "openai", "alamat": "https://api.groq.com/openai/v1",
             "model": "llama-3.3-70b-versatile", "suara_model": "whisper-large-v3-turbo", "situs": "console.groq.com/keys", "harga": "Ada jalur gratis dengan batas."},
    "mistral": {"nama": "Mistral", "jenis": "openai", "alamat": "https://api.mistral.ai/v1",
                "model": "mistral-small-latest", "situs": "console.mistral.ai/api-keys", "harga": "Berbayar; ada jalur gratis terbatas."},
    "lainnya": {"nama": "Layanan lain (kompatibel OpenAI)", "jenis": "openai", "alamat": "", "model": "",
                "situs": "", "harga": "Isi alamat dan nama model dari layanan Anda."},
}

# Layanan khusus transkrip suara. Sengaja TERPISAH dari LAYANAN: bukan penyedia ringkasan, jadi tidak boleh muncul
# di pilihan ringkasan dan tidak boleh dipakai AIOpenAI. Kuncinya tetap di Credential Manager lewat kode layanan.
LAYANAN_SUARA = {
    "deepgram": {"nama": "Deepgram", "jenis": "suara", "alamat": "https://api.deepgram.com", "suara_model": "nova-3",
                 "situs": "console.deepgram.com",
                 "harga": "Berbayar sesuai pemakaian, sekitar US$0,5 sampai 0,8 per jam rapat dua jalur (dibaca 5-12-2026). Cek harga di situs.",
                 "catatan": "Simak meminta Deepgram tidak menyimpan suara dan tidak memakainya melatih model, tetapi Deepgram tetap "
                            "mencatat pemakaian sekitar 90 hari. Server berada di Amerika Serikat."},
}


def info_suara(kode):
    """Data layanan untuk transkrip suara: layanan khusus suara dulu, lalu layanan umum yang punya `suara_model`."""
    return LAYANAN_SUARA.get(kode) or LAYANAN[kode]


# Model yang sudah dihentikan layanannya: {kode: {model_lama: (pengganti, alasan)}}. Hanya yang terbukti dari dokumentasi
# resmi layanan (dicek 10-11-2026). Simak tidak mengganti sendiri: Pengaturan menampilkan spanduk, pemakai yang memutuskan.
MODEL_USANG = {
    "gemini": {
        "gemini-2.5-flash": ("gemini-3.6-flash",
                             "Google menghentikan model ini. Mulai 1 Desember 2026 permintaan dialihkan otomatis ke gemini-3.5-flash-lite."),
    },
}


def model_usang(kode, atur=None):
    """Keterangan bila model yang dipakai sudah usang dan pemakai belum memilih Biarkan; selain itu None."""
    atur = atur or pengaturan.baca()
    if kode not in LAYANAN:
        return None
    pakai = model_layanan(kode, atur)
    info = MODEL_USANG.get(kode, {}).get(pakai)
    if info is None or f"{kode}:{pakai}" in (atur.get("model_usang_diabaikan") or []):
        return None
    return {"model": pakai, "pengganti": info[0], "alasan": info[1]}


def nama_layanan(kode):
    return (LAYANAN.get(kode) or LAYANAN_SUARA.get(kode) or {}).get("nama", "Layanan awan")


def alamat_lainnya_valid(alamat):
    """Alamat buatan sendiri: wajib https, tanpa nama pengguna, bukan komputer lokal atau jaringan rumah."""
    alamat = (alamat or "").strip().rstrip("/")
    u = urlparse(alamat)
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not host or u.username or u.password or u.query or u.fragment:
        return None
    if host in HOST_LOKAL or host.endswith((".local", ".internal", ".lan")) or re.fullmatch(r"[\d.:\[\]a-f]+", host):
        return None  # alamat IP (termasuk 192.168.x.x) ditolak: hanya nama situs publik
    return alamat


def alamat_layanan(kode, atur=None):
    if kode in LAYANAN_SUARA:
        return LAYANAN_SUARA[kode]["alamat"]
    if kode == "lainnya":
        return alamat_lainnya_valid((atur or pengaturan.baca()).get("alamat_lainnya", ""))
    return LAYANAN[kode]["alamat"] or None


def model_layanan(kode, atur=None):
    atur = atur or pengaturan.baca()
    if kode == "gemini":
        return atur.get("model_gemini") or LAYANAN["gemini"]["model"]
    return (atur.get("model_layanan") or {}).get(kode) or LAYANAN[kode]["model"]


class AIOpenAI:
    """Layanan berbentuk OpenAI lewat REST (tanpa SDK): POST {alamat}/chat/completions dengan stream."""

    awan = True
    JENIS = "openai"

    def __init__(self, kode, model=None, kunci_api=None, alamat=None, jeda=(3.0, 8.0), batas_waktu=300):
        if kode not in LAYANAN or LAYANAN[kode]["jenis"] != self.JENIS:
            raise ValueError("Layanan tidak dikenal")
        self.kode = kode
        self.nama_layanan = LAYANAN[kode]["nama"]
        resmi = alamat_layanan(kode)
        if resmi is None:
            raise ValueError("Alamat layanan belum diisi atau tidak aman")
        if alamat:  # hanya tes dengan server tiruan di komputer sendiri
            if urlparse(alamat).hostname not in HOST_LOKAL:
                raise ValueError("Alamat khusus hanya boleh untuk tes lokal")
            resmi = alamat.rstrip("/")
        self.alamat = resmi
        self.model_nama = model or model_layanan(kode)
        if not POLA_MODEL_AWAN.fullmatch(self.model_nama):
            raise ValueError("Nama model tidak valid")
        self.model = f"awan:{kode}:{self.model_nama}"  # disimpan bersama ringkasan, untuk label sumber
        self._kunci_api = kunci_api
        self._jeda = tuple(jeda)
        self._batas_waktu = batas_waktu
        self.statistik = {}

    def _kunci(self):
        isi = self._kunci_api or brankas.baca(self.kode)
        if not isi:
            raise AITidakTersedia(f"Kunci {self.nama_layanan} belum disimpan.")
        return isi

    def keadaan(self):
        return "siap" if (self._kunci_api or brankas.ada(self.kode)) else "kunci"

    def periksa_siap(self):
        self._kunci()

    def panaskan(self, keep_alive=None):
        return True

    def _buka(self, req):
        for jeda in (*self._jeda, None):
            try:
                return urllib.request.urlopen(req, timeout=self._batas_waktu)
            except urllib.error.HTTPError as e:
                if e.code not in KODE_SEMENTARA or jeda is None:
                    raise
                e.close()
                time.sleep(jeda)

    def _galat_http(self, e, kunci_api):
        try:
            pesan = json.loads(e.read(2000)).get("error", {})
            pesan = pesan.get("message", "") if isinstance(pesan, dict) else str(pesan)
        except (ValueError, OSError, AttributeError):
            pesan = ""
        arti = {401: "Kunci ditolak. Periksa kunci di Pengaturan.", 403: "Akses ditolak. Periksa kunci dan hak akses akun.",
                402: "Saldo atau kuota habis. Isi saldo di situs layanan.", 404: "Model atau alamat tidak ditemukan. Periksa nama model.",
                429: "Layanan membatasi jumlah permintaan atau kuota habis. Coba lagi nanti."}.get(e.code, "")
        teks = f"{self.nama_layanan} menolak permintaan (kode {e.code}). {arti} {pesan[:200]}".strip()
        return AITidakTersedia(brankas.bersihkan(teks, kunci_api))

    def tanya(self, sistem, isi, json_saja=False, num_ctx=None, kemajuan=None, batal=None, aliran=None):
        kunci_api = self._kunci()
        if json_saja:
            sistem += "\nJawab hanya dengan satu objek JSON yang valid, tanpa teks lain."
        badan = {"model": self.model_nama, "stream": True, "temperature": 0.2,
                 "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": isi}]}
        req = urllib.request.Request(
            f"{self.alamat}/chat/completions", json.dumps(badan).encode(),
            {"Content-Type": "application/json", "Authorization": f"Bearer {kunci_api}"},
        )
        potongan, masuk, keluar = [], 0, 0
        t = time.perf_counter()
        try:
            with self._buka(req) as r:
                for baris in r:
                    if batal and batal():
                        raise Dibatalkan()
                    baris = baris.decode("utf-8", "replace").strip()
                    if not baris.startswith("data:"):
                        continue
                    isi_baris = baris[5:].strip()
                    if isi_baris == "[DONE]":
                        break
                    try:
                        data = json.loads(isi_baris)
                    except json.JSONDecodeError:
                        continue
                    if data.get("error"):
                        galat = data["error"]
                        pesan = galat.get("message", "galat") if isinstance(galat, dict) else str(galat)
                        raise AITidakTersedia(brankas.bersihkan(f"{self.nama_layanan}: {pesan[:200]}", kunci_api))
                    for pilihan in (data.get("choices") or [])[:1]:
                        teks = (pilihan.get("delta") or {}).get("content") or ""  # reasoning_content tidak dipakai
                        if teks:
                            potongan.append(teks)
                            if aliran:
                                aliran(teks)
                    pakai = data.get("usage") or {}
                    masuk = pakai.get("prompt_tokens", masuk)
                    keluar = pakai.get("completion_tokens", keluar)
                    if kemajuan:
                        kemajuan(len(potongan))
        except urllib.error.HTTPError as e:
            raise self._galat_http(e, kunci_api) from None
        except (urllib.error.URLError, OSError):
            raise AITidakTersedia(f"{self.nama_layanan} tidak bisa dihubungi. Periksa internet.") from None
        if not potongan:
            raise AITidakTersedia(f"{self.nama_layanan} tidak memberi jawaban.")
        self.statistik = {"detik": time.perf_counter() - t, "token_masuk": masuk, "token_keluar": keluar}
        return _bersihkan("".join(potongan))


class AIAnthropic(AIOpenAI):
    """Claude lewat REST (tanpa SDK): POST {alamat}/v1/messages dengan stream. Kunci lewat header x-api-key."""

    JENIS = "anthropic"
    VERSI_API = "2023-06-01"
    MAKS_TOKEN = 8192

    def tanya(self, sistem, isi, json_saja=False, num_ctx=None, kemajuan=None, batal=None, aliran=None):
        kunci_api = self._kunci()
        if json_saja:
            sistem += "\nJawab hanya dengan satu objek JSON yang valid, tanpa teks lain."
        badan = {"model": self.model_nama, "max_tokens": self.MAKS_TOKEN, "stream": True, "temperature": 0.2,
                 "system": sistem, "messages": [{"role": "user", "content": isi}]}
        req = urllib.request.Request(
            f"{self.alamat}/v1/messages", json.dumps(badan).encode(),
            {"Content-Type": "application/json", "x-api-key": kunci_api, "anthropic-version": self.VERSI_API})
        potongan, masuk, keluar = [], 0, 0
        t = time.perf_counter()
        try:
            with self._buka(req) as r:
                for baris in r:
                    if batal and batal():
                        raise Dibatalkan()
                    baris = baris.decode("utf-8", "replace").strip()
                    if not baris.startswith("data:"):
                        continue
                    try:
                        data = json.loads(baris[5:])
                    except json.JSONDecodeError:
                        continue
                    jenis = data.get("type")
                    if jenis == "error":
                        galat = data.get("error") or {}
                        pesan = galat.get("message", "galat") if isinstance(galat, dict) else str(galat)
                        raise AITidakTersedia(brankas.bersihkan(f"{self.nama_layanan}: {pesan[:200]}", kunci_api))
                    if jenis == "content_block_delta" and (data.get("delta") or {}).get("type") == "text_delta":
                        teks = data["delta"].get("text", "")
                        if teks:
                            potongan.append(teks)
                            if aliran:
                                aliran(teks)
                            if kemajuan:
                                kemajuan(len(potongan))
                    elif jenis == "message_start":
                        masuk = ((data.get("message") or {}).get("usage") or {}).get("input_tokens", masuk)
                    elif jenis == "message_delta":
                        keluar = (data.get("usage") or {}).get("output_tokens", keluar)
        except urllib.error.HTTPError as e:
            raise self._galat_http(e, kunci_api) from None
        except (urllib.error.URLError, OSError):
            raise AITidakTersedia(f"{self.nama_layanan} tidak bisa dihubungi. Periksa internet.") from None
        if not potongan:
            raise AITidakTersedia(f"{self.nama_layanan} tidak memberi jawaban.")
        self.statistik = {"detik": time.perf_counter() - t, "token_masuk": masuk, "token_keluar": keluar}
        return _bersihkan("".join(potongan))
