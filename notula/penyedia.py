"""Penyedia AI untuk ringkasan: Ollama di laptop (bawaan) atau Gemini di awan, lewat antarmuka yang sama.

Aturan keamanan (dikunci di sini, bukan di tampilan):
- Awan hanya dipakai bila: penyedia dipilih Gemini, pemakai sudah menyetujui peringatan privasi, dan kunci ada.
- Rapat bertanda Rahasia tidak pernah dikirim ke awan (`hanya_lokal`, dipanggil antrean).
- Awan gagal berarti pindah ke Ollama. Kebalikannya tidak pernah terjadi.
- Alamat awan dikunci ke host resmi Google. Kunci dikirim lewat header, bukan alamat, dan dibaca saat dipakai.
- Pesan galat dibersihkan dari kunci sebelum keluar dari modul ini.
"""

import json
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

from notula import kunci as brankas
from notula import pengaturan
from notula.ai_lokal import HOST_LOKAL, AILokal, AITidakTersedia, Dibatalkan, _bersihkan
from notula.layanan import LAYANAN, AIAnthropic, AIOpenAI, alamat_layanan, model_layanan, nama_layanan

HOST_GEMINI = "generativelanguage.googleapis.com"
ALAMAT_GEMINI = "https://" + HOST_GEMINI
MODEL_GEMINI_BAWAAN = "gemini-3.6-flash"
NAMA_KUNCI_GEMINI = "gemini"
KODE_SEMENTARA = (429, 500, 502, 503, 504)
POLA_JEDA = re.compile(r"retry in (?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?")
JEDA_COBA_ULANG_MAKS = 30  # detik; permintaan yang baru boleh lagi lebih lama dari ini tidak ditunggu
# Kuota harian Gemini habis: untuk sementara tidak ada permintaan ke awan sama sekali (hemat waktu dan kuota)
_istirahat = {"sampai": 0.0, "pesan": ""}


def _jeda_detik(pesan):
    """Lama menunggu yang disebut Google di pesan 429 ('Please retry in 17h47m21.6s'), atau None."""
    cocok = POLA_JEDA.search(pesan or "")
    if not cocok or not any(cocok.groups()):
        return None
    j, m, d = cocok.groups()
    return int(j or 0) * 3600 + int(m or 0) * 60 + float(d or 0)


def _format_tunggu(detik):
    if detik >= 3600:
        return f"{int(detik // 3600)} jam {int(detik % 3600 // 60)} menit"
    return f"{max(1, int(detik // 60))} menit" if detik >= 60 else f"{int(detik)} detik"


def kuota_harian(pesan):
    return "PerDay" in (pesan or "") or "per day" in (pesan or "").lower()


def jelaskan_429(pesan, model):
    """Pesan 429 Google panjang dan penuh tautan; diringkas menjadi satu atau dua kalimat yang bisa dipahami."""
    jeda = _jeda_detik(pesan)
    tunggu = f" Coba lagi sekitar {_format_tunggu(jeda)} lagi." if jeda else ""
    if kuota_harian(pesan):
        batas = re.search(r"limit: (\d+)", pesan or "")
        rincian = f" ({batas.group(1)} permintaan per hari untuk {model})" if batas else ""
        return f"Kuota harian jalur gratis Gemini habis{rincian}.{tunggu}"
    return f"Gemini membatasi jumlah permintaan (kode 429).{tunggu}"


def awan_istirahat():
    """Pesan bila awan sedang diistirahatkan karena kuota harian habis, selain itu string kosong."""
    return _istirahat["pesan"] if time.time() < _istirahat["sampai"] else ""
POLA_MODEL = re.compile(r"[A-Za-z0-9._\-]{3,60}")


class AIGemini:
    """Gemini lewat REST (tanpa SDK): POST .../models/{model}:streamGenerateContent?alt=sse."""

    awan = True
    nama_layanan = "Gemini"

    def __init__(self, model=None, kunci_api=None, alamat=ALAMAT_GEMINI, jeda=(3.0, 8.0)):
        self._jeda = tuple(jeda)  # jeda sebelum mencoba lagi bila Gemini sedang sibuk
        host = urlparse(alamat).hostname
        if host != HOST_GEMINI and host not in HOST_LOKAL:  # localhost hanya untuk tes dengan server tiruan
            raise ValueError(f"Gemini hanya boleh dihubungi di {HOST_GEMINI}, bukan {host}")
        self.alamat = alamat.rstrip("/")
        self.model = model or pengaturan.baca().get("model_gemini") or MODEL_GEMINI_BAWAAN
        if not POLA_MODEL.fullmatch(self.model):
            raise ValueError("Nama model Gemini tidak valid")
        self._kunci_api = kunci_api  # None: dibaca dari Credential Manager setiap kali dipakai
        self.statistik = {}

    def _kunci(self):
        isi = self._kunci_api or brankas.baca(NAMA_KUNCI_GEMINI)
        if not isi:
            raise AITidakTersedia("Kunci Gemini belum disimpan.")
        return isi

    def _buka(self, req):
        """Buka sambungan. Gemini sering sibuk atau membatasi laju (429, 500, 502, 503, 504): coba lagi dua kali."""
        for jeda in (*self._jeda, None):
            try:
                return urllib.request.urlopen(req, timeout=300)
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    try:
                        pesan = json.loads(e.read(3000)).get("error", {}).get("message", "")
                    except (ValueError, OSError):
                        pesan = ""
                    tunggu = _jeda_detik(pesan)
                    harian = kuota_harian(pesan)
                    if harian or jeda is None or (tunggu and tunggu > JEDA_COBA_ULANG_MAKS):
                        # Menunggu tidak ada gunanya (kuota harian, atau jedanya terlalu lama): menyerah sekarang
                        ringkas = brankas.bersihkan(jelaskan_429(pesan, self.model), self._kunci_api or "")
                        if harian:
                            _istirahat.update(sampai=time.time() + min(tunggu or 6 * 3600, 24 * 3600), pesan=ringkas)
                        raise AITidakTersedia(ringkas) from None
                    e.close()
                    time.sleep(max(jeda, tunggu or 0))
                    continue
                if e.code not in KODE_SEMENTARA or jeda is None:
                    raise
                e.close()
                time.sleep(jeda)

    def keadaan(self):
        return "siap" if (self._kunci_api or brankas.ada(NAMA_KUNCI_GEMINI)) else "kunci"

    def periksa_siap(self):
        self._kunci()

    def panaskan(self, keep_alive=None):
        return True  # awan tidak perlu dipanaskan

    def tanya(self, sistem, isi, json_saja=False, num_ctx=None, kemajuan=None, batal=None, aliran=None):
        kunci_api = self._kunci()
        badan = {
            "systemInstruction": {"parts": [{"text": sistem}]},
            "contents": [{"role": "user", "parts": [{"text": isi}]}],
            "generationConfig": {"temperature": 0.2},
        }
        if json_saja:
            badan["generationConfig"]["responseMimeType"] = "application/json"
        req = urllib.request.Request(
            f"{self.alamat}/v1beta/models/{self.model}:streamGenerateContent?alt=sse",
            json.dumps(badan).encode(),
            {"Content-Type": "application/json", "x-goog-api-key": kunci_api},
        )
        potongan, masuk, keluar, alasan = [], 0, 0, ""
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
                    if "error" in data:
                        raise AITidakTersedia(brankas.bersihkan(f"Gemini: {data['error'].get('message', 'galat')}", kunci_api))
                    alasan = (data.get("promptFeedback") or {}).get("blockReason", alasan)
                    for kandidat in data.get("candidates", [])[:1]:
                        for bagian in (kandidat.get("content") or {}).get("parts", []):
                            if bagian.get("thought"):  # ringkasan "berpikir" model tidak ikut dipakai
                                continue
                            teks = bagian.get("text", "")
                            if teks:
                                potongan.append(teks)
                                if aliran:
                                    aliran(teks)
                    pakai = data.get("usageMetadata") or {}
                    masuk = pakai.get("promptTokenCount", masuk)
                    keluar = pakai.get("candidatesTokenCount", keluar)
                    if kemajuan:
                        kemajuan(len(potongan))
        except urllib.error.HTTPError as e:
            try:
                pesan = json.loads(e.read(2000)).get("error", {}).get("message", "")
            except (ValueError, OSError):
                pesan = ""
            raise AITidakTersedia(brankas.bersihkan(f"Gemini menolak permintaan (kode {e.code}). {pesan}".strip(), kunci_api)) from None
        except (urllib.error.URLError, OSError):
            raise AITidakTersedia("Gemini tidak bisa dihubungi. Periksa internet.") from None
        if not potongan:
            raise AITidakTersedia(f"Gemini tidak memberi jawaban{' (' + alasan + ')' if alasan else ''}.")
        self.statistik = {"detik": time.perf_counter() - t, "token_masuk": masuk, "token_keluar": keluar}
        return _bersihkan("".join(potongan))


class AIGabungan:
    """Awan dulu, Ollama bila awan gagal. Setelah jatuh ke Ollama, sisa pekerjaan rapat itu tetap di Ollama."""

    def __init__(self, awan, lokal):
        self._awan, self._lokal = awan, lokal
        self._nama = getattr(awan, "nama_layanan", "Gemini")
        self._alasan = ""
        self.catatan = ""  # alasan bila awan gagal, untuk ditampilkan
        self.statistik = {}

    @property
    def model(self):
        return (self._awan or self._lokal).model

    @property
    def memakai_awan(self):
        return self._awan is not None

    def hanya_lokal(self):
        """Dipanggil antrean untuk rapat Rahasia: sesudah ini tidak ada data yang bisa ke awan."""
        self._awan = None

    def _jatuh(self, galat):
        self._awan = None
        self._alasan = str(galat).strip().rstrip(".")  # dibungkus tanda kurung: titik akhir membuat '.).'
        self.catatan = f"{self._nama} gagal ({self._alasan}). Dipakai AI di laptop."

    def tersedia(self):
        return self._lokal.tersedia()

    def model_terpasang(self):
        return self._lokal.model_terpasang()

    def keadaan(self):
        return self._lokal.keadaan()

    def panaskan(self, keep_alive="20m"):
        return True if self._awan is not None else self._lokal.panaskan(keep_alive)

    def periksa_siap(self):
        if self._awan is not None:
            try:
                self._awan.periksa_siap()
                return
            except AITidakTersedia as e:
                self._jatuh(e)
        self._lokal.periksa_siap()

    def tanya(self, sistem, isi, json_saja=False, num_ctx=8192, kemajuan=None, batal=None, aliran=None):
        if self._awan is not None:
            try:
                hasil = self._awan.tanya(sistem, isi, json_saja=json_saja, num_ctx=num_ctx, kemajuan=kemajuan,
                                         batal=batal, aliran=aliran)
                self.statistik = self._awan.statistik
                return hasil
            except AITidakTersedia as e:
                self._jatuh(e)
                if aliran:
                    aliran(None)  # buang teks setengah jadi dari awan
        try:
            hasil = self._lokal.tanya(sistem, isi, json_saja=json_saja, num_ctx=num_ctx, kemajuan=kemajuan,
                                      batal=batal, aliran=aliran)
        except AITidakTersedia as e:
            if self.catatan:  # awan sudah gagal lebih dulu: sebutkan keduanya, jangan hanya yang terakhir
                raise AITidakTersedia(f"{self._nama} gagal ({self._alasan}). AI di laptop juga belum siap: {e}") from None
            raise
        self.statistik = self._lokal.statistik
        return hasil


def disetujui(kode, atur):
    """Pemakai sudah menyetujui peringatan privasi untuk layanan ini (Gemini juga mengenali tanda lama)."""
    return kode in (atur.get("awan_setuju") or []) or (kode == "gemini" and bool(atur.get("awan_dikonfirmasi")))


def awan_boleh(atur=None):
    """Awan dipakai hanya bila dipilih, sudah disetujui untuk layanan itu, kunci ada, dan alamatnya aman."""
    atur = atur or pengaturan.baca()
    kode = atur.get("penyedia")
    if kode not in LAYANAN or not disetujui(kode, atur) or alamat_layanan(kode, atur) is None:
        return False
    try:
        return brankas.ada(NAMA_KUNCI_GEMINI if kode == "gemini" else kode)
    except OSError:
        return False


def buat_ai():
    """AI untuk satu pekerjaan: layanan awan terpilih dengan cadangan Ollama bila diizinkan, selain itu Ollama saja."""
    atur = pengaturan.baca()
    lokal = AILokal()
    if awan_boleh(atur):
        kode = atur["penyedia"]
        try:
            if kode == "gemini":
                awan = AIGemini(model=atur.get("model_gemini"))
            else:
                kelas = AIAnthropic if LAYANAN[kode]["jenis"] == "anthropic" else AIOpenAI
                awan = kelas(kode, model=model_layanan(kode, atur))
            ai = AIGabungan(awan, lokal)
        except ValueError:
            return lokal  # nama model atau alamat di pengaturan rusak: tetap aman di lokal
        habis = awan_istirahat() if kode == "gemini" else ""
        if habis:  # kuota harian sudah habis: langsung AI laptop, tanpa membuang waktu mencoba awan lagi
            ai._jatuh(AITidakTersedia(habis))
        return ai
    return lokal
