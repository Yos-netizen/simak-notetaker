"""Transkrip lewat layanan awan (Groq, OpenAI, Deepgram) dengan cadangan Whisper di laptop.

Ketahanan: hasil tiap potongan disimpan di titik simpan (titik_simpan.py) begitu selesai. Bila layanan awan gagal
di tengah jalan, potongan yang sudah jadi tetap dipakai dan hanya sisanya dikerjakan Whisper di laptop. Bila
transkrip terhenti, pekerjaan berikutnya melanjutkan dari potongan terakhir yang selesai.

Aturan keamanan (dikunci di sini dan di antrean, bukan di tampilan):
- Yang dikirim adalah rekaman suara, jadi persetujuannya terpisah dari persetujuan ringkasan (`awan_suara_setuju`).
- Awan dipakai hanya bila dipilih, disetujui untuk layanan itu, dan kunci ada. Rapat Rahasia tidak pernah dikirim (`hanya_lokal`).
- Awan gagal berarti sisanya dibuat di laptop; kebalikannya tidak pernah terjadi.
- Alamat dikunci per layanan (layanan.py); kunci dikirim lewat header dan dibersihkan dari pesan galat.
- Pemisahan pembicara tetap di laptop. Bagian jalur yang hening tidak dikirim.
"""

import json
import random
import re
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from urllib.parse import urlencode, urlparse

import av
import numpy as np

from notula import kunci as brankas
from notula import pengaturan
from notula.ai_lokal import HOST_LOKAL, AITidakTersedia, Dibatalkan
from notula.layanan import KODE_SEMENTARA, alamat_layanan, info_suara, nama_layanan
from notula.penyimpanan import Segmen
from notula.transkripsi import Dibatalkan as DibatalkanTranskrip
from notula.transkripsi import Transkriptor

SUARA = ("groq", "openai", "deepgram")  # groq dan openai berbentuk OpenAI; deepgram punya bentuk sendiri (TranskriptorDeepgram)
BAHASA_DEEPGRAM = ("id", "multi")
MAKS_KEYTERM = 50  # saran Deepgram 20 sampai 50 istilah; batas resminya 500 token
DETIK_POTONG = 600  # satu berkas paling lama 10 menit, jauh di bawah batas ukuran berkas layanan
JITTER = 0.25  # jeda coba ulang dikocok ±25% supaya permintaan yang gagal bersamaan tidak mengulang bersamaan
AMBANG_HENING = 0.01  # puncak suara di bawah ini berarti potongan tidak berisi ucapan
KBPS = 32
LAJU = 48000
POLA_MODEL_SUARA = re.compile(r"[A-Za-z0-9._\-]{3,60}")


class _TanpaPengalihan(urllib.request.HTTPRedirectHandler):
    """Layanan suara tidak pernah mengalihkan permintaan rekaman. urllib mengikuti pengalihan dan ikut membawa header
    Authorization ke alamat tujuan (bahkan http, host lain), jadi pengalihan ditolak: hasilnya galat HTTP biasa."""

    def redirect_request(self, *args, **kw):
        return None


_PEMBUKA = urllib.request.build_opener(_TanpaPengalihan)


def model_suara(kode, atur=None):
    atur = atur or pengaturan.baca()
    return (atur.get("model_suara") or {}).get(kode) or info_suara(kode)["suara_model"]


def suara_boleh(atur=None):
    """Transkrip awan dipakai hanya bila dipilih, disetujui untuk audio, dan kunci ada."""
    atur = atur or pengaturan.baca()
    kode = atur.get("transkrip_awan")
    if kode not in SUARA or kode not in (atur.get("awan_suara_setuju") or []) or alamat_layanan(kode, atur) is None:
        return False
    try:
        return brankas.ada(kode)
    except OSError:
        return False


class _Potongan:
    """Satu berkas Opus mono yang sedang ditulis."""

    def __init__(self, path):
        self.path = Path(path)
        self.keluar = av.open(str(self.path), "w", format="ogg")
        self.st = self.keluar.add_stream("libopus", rate=LAJU)
        self.st.layout = "mono"
        self.st.bit_rate = KBPS * 1000
        self.pengubah = av.AudioResampler(format=self.st.codec_context.format.name, layout="mono", rate=LAJU)
        self.sampel = 0
        self.puncak = 0.0

    def tulis(self, frame):
        data = frame.to_ndarray()
        skala = 32768.0 if data.dtype.kind in "iu" else 1.0
        self.puncak = max(self.puncak, float(np.abs(data).max()) / skala if data.size else 0.0)
        for f in self.pengubah.resample(frame):
            self.sampel += f.samples
            for paket in self.st.encode(f):
                self.keluar.mux(paket)

    def tutup(self):
        for f in self.pengubah.resample(None):
            self.sampel += f.samples
            for paket in self.st.encode(f):
                self.keluar.mux(paket)
        for paket in self.st.encode(None):
            self.keluar.mux(paket)
        self.keluar.close()


def potong_audio(wav, folder, detik=DETIK_POTONG):
    """Pecah audio menjadi potongan Opus mono. Hasil: [(path, mulai_detik, durasi_detik, ada_suara)]."""
    folder = Path(folder)
    hasil, nomor, mulai = [], 0, 0.0
    saat = _Potongan(folder / "p000.ogg")
    with av.open(str(wav)) as masuk:
        for frame in masuk.decode(audio=0):
            saat.tulis(frame)
            if saat.sampel >= detik * LAJU:
                saat.tutup()
                hasil.append((saat.path, mulai, saat.sampel / LAJU, saat.puncak >= AMBANG_HENING))
                mulai += saat.sampel / LAJU
                nomor += 1
                saat = _Potongan(folder / f"p{nomor:03d}.ogg")
    saat.tutup()
    if saat.sampel:
        hasil.append((saat.path, mulai, saat.sampel / LAJU, saat.puncak >= AMBANG_HENING))
    return hasil


def _multipart(medan, nama_berkas, isi):
    batas = uuid.uuid4().hex
    badan = b""
    for k, v in medan:
        badan += f'--{batas}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    badan += (f'--{batas}\r\nContent-Disposition: form-data; name="file"; filename="{nama_berkas}"\r\n'
              f"Content-Type: audio/ogg\r\n\r\n").encode() + isi + f"\r\n--{batas}--\r\n".encode()
    return badan, f"multipart/form-data; boundary={batas}"


class TranskriptorAwan(Transkriptor):
    """Transkrip jalur lewat awan, potongan demi potongan. Bila awan gagal, potongan yang sudah jadi dipakai dan
    sisanya dikerjakan Whisper di laptop. Dua jalur boleh berjalan bersamaan selama awan dipakai."""

    def __init__(self, kode, nama_model=None, bahasa="id", folder_model=None, petunjuk=None, kunci_api=None,
                 alamat=None, model=None, detik_potong=DETIK_POTONG, jeda=(3.0, 8.0), batas_waktu=300):
        super().__init__(nama_model, bahasa, folder_model, petunjuk)
        if kode not in SUARA:
            raise ValueError("Layanan ini tidak punya transkripsi")
        resmi = alamat_layanan(kode)
        if alamat:  # hanya tes dengan server tiruan di komputer sendiri
            if urlparse(alamat).hostname not in HOST_LOKAL:
                raise ValueError("Alamat khusus hanya boleh untuk tes lokal")
            resmi = alamat.rstrip("/")
        self.kode, self.nama_layanan, self.alamat = kode, nama_layanan(kode), resmi
        self.model_awan = model or model_suara(kode)
        if not POLA_MODEL_SUARA.fullmatch(self.model_awan):
            raise ValueError("Nama model tidak valid")
        self._kunci_api, self._jeda, self._detik_potong, self._batas_waktu = kunci_api, tuple(jeda), detik_potong, batas_waktu
        self._awan = True
        self.catatan_awan = ""
        self._kunci_status = threading.Lock()  # menjaga _awan dan catatan_awan bila dua jalur berjalan bersamaan
        self._kunci_lokal = threading.Lock()  # hanya satu Whisper di laptop pada satu waktu (memori dan prosesor)

    @property
    def memakai_awan(self):
        return self._awan

    def hanya_lokal(self):
        """Dipanggil antrean untuk rapat Rahasia: sesudah ini tidak ada suara yang bisa ke awan."""
        self._awan = False

    def _kunci(self):
        isi = self._kunci_api or brankas.baca(self.kode)
        if not isi:
            raise AITidakTersedia(f"Kunci {self.nama_layanan} belum disimpan.")
        return isi

    def _buka(self, req):
        for jeda in (*self._jeda, None):
            try:
                return _PEMBUKA.open(req, timeout=self._batas_waktu)
            except urllib.error.HTTPError as e:
                if e.code not in KODE_SEMENTARA or jeda is None:
                    raise
                e.close()
                time.sleep(jeda * random.uniform(1 - JITTER, 1 + JITTER))

    def _kirim(self, path, kunci_api, petunjuk):
        medan = [("model", self.model_awan), ("language", self.bahasa), ("response_format", "verbose_json"),
                 ("temperature", "0"), ("timestamp_granularities[]", "segment")]
        if petunjuk:
            medan.append(("prompt", petunjuk))
        badan, jenis = _multipart(medan, "potongan.ogg", Path(path).read_bytes())
        req = urllib.request.Request(f"{self.alamat}/audio/transcriptions", badan,
                                     {"Content-Type": jenis, "Authorization": f"Bearer {kunci_api}"})
        try:
            with self._buka(req) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                pesan = json.loads(e.read(2000)).get("error", {})
                pesan = pesan.get("message", "") if isinstance(pesan, dict) else str(pesan)
            except (ValueError, OSError, AttributeError):
                pesan = ""
            arti = {401: "Kunci ditolak.", 403: "Akses ditolak.", 402: "Saldo atau kuota habis.",
                    413: "Berkas terlalu besar.", 429: "Layanan membatasi permintaan atau kuota habis."}.get(e.code, "")
            raise AITidakTersedia(brankas.bersihkan(
                f"{self.nama_layanan} menolak transkrip (kode {e.code}). {arti} {pesan[:200]}".strip(), kunci_api)) from None
        except (urllib.error.URLError, OSError, ValueError):
            raise AITidakTersedia(f"{self.nama_layanan} tidak bisa dihubungi. Periksa internet.") from None

    def identitas_titik(self):
        return f"awan:{self.kode}:{self.model_awan}:{self.bahasa}:{self._detik_potong}:{self.sidik_petunjuk()}"

    def _gagal_awan(self, galat, selesai):
        """Awan dimatikan untuk sisa pekerjaan ini. Hanya alasan pertama yang dicatat."""
        with self._kunci_status:
            if not self._awan:
                return
            self._awan = False
            catatan = f"{self.nama_layanan} gagal ({galat}). Transkrip dibuat di laptop."
            if selesai:
                catatan += f" {selesai} potongan awal sudah selesai lewat {self.nama_layanan}."
            self.catatan_awan = catatan

    def _potongan_awan(self, berkas, mulai, lama, sumber, pembicara, kunci_api, petunjuk):
        data = self._kirim(berkas, kunci_api, petunjuk)
        hasil = []
        try:
            segmen = data.get("segments") or []
            if segmen:
                for s in segmen:
                    if s.get("no_speech_prob", 0) > 0.6 and s.get("avg_logprob", 0) < -1.0:
                        continue
                    teks = (s.get("text") or "").strip()
                    if teks:
                        hasil.append(Segmen(mulai + s["start"], mulai + s["end"], sumber, pembicara, teks))
            elif (data.get("text") or "").strip():  # layanan tanpa waktu per kalimat: satu segmen per potongan
                hasil.append(Segmen(mulai, mulai + lama, sumber, pembicara, data["text"].strip()))
        except (AttributeError, KeyError, TypeError):
            raise AITidakTersedia(f"Jawaban {self.nama_layanan} tidak bisa dibaca.") from None
        return hasil

    def _lokal(self, path, sumber, pembicara, kemajuan, batal):
        """Whisper di laptop untuk satu berkas. Satu per satu: dua model sekaligus membuat laptop kehabisan memori."""
        with self._kunci_lokal:
            return Transkriptor.transkrip_jalur(self, path, sumber, pembicara, kemajuan, batal)

    def _potongan_lokal(self, berkas, mulai, sumber, pembicara, kemajuan, batal):
        hasil = self._lokal(berkas, sumber, pembicara, kemajuan, batal)
        return [Segmen(mulai + s.mulai, mulai + s.selesai, sumber, pembicara, s.teks) for s in hasil]

    def _jalur_awan(self, path, sumber, pembicara, kemajuan, batal):
        kunci_api = self._kunci()
        petunjuk = self._kata_petunjuk()
        titik = self._titik
        hasil = []
        ringkas = self.ringkasan_kerja[sumber] = {"potongan_awan": 0, "potongan_lokal": 0, "potongan_titik": 0}
        with tempfile.TemporaryDirectory(prefix="simak-suara-") as sementara:
            potongan = potong_audio(path, sementara, self._detik_potong)
            jumlah = len(potongan)
            for i, (berkas, mulai, lama, ada_suara) in enumerate(potongan):
                if batal and batal():
                    raise Dibatalkan()
                isi = titik.ambil_potongan(sumber, path, i, pembicara) if titik else None
                if isi is not None:
                    ringkas["potongan_titik"] += 1
                elif not ada_suara:
                    isi = []
                else:
                    if self._awan:
                        try:
                            isi = self._potongan_awan(berkas, mulai, lama, sumber, pembicara, kunci_api, petunjuk)
                            ringkas["potongan_awan"] += 1
                        except AITidakTersedia as e:
                            self._gagal_awan(e, ringkas["potongan_awan"])
                    if isi is None and not (ringkas["potongan_awan"] or ringkas["potongan_titik"]):
                        # belum ada hasil awan sama sekali: kerjakan jalur utuh dari berkas asli (mutu terbaik), seperti dulu
                        raise AITidakTersedia("Layanan awan tidak dipakai untuk jalur ini.")
                    if isi is None:  # awan gagal di tengah jalan: potongan ini dan sisanya di laptop, hasil awan dipertahankan
                        isi = self._potongan_lokal(berkas, mulai, sumber, pembicara,
                                                   (lambda f, i=i: kemajuan((i + f) / jumlah)) if kemajuan else None, batal)
                        ringkas["potongan_lokal"] += 1
                    if titik:
                        titik.simpan_potongan(sumber, path, i, isi)
                hasil.extend(isi)
                if kemajuan:
                    kemajuan((i + 1) / jumlah)
        return hasil

    def transkrip_jalur(self, path, sumber, pembicara, kemajuan=None, batal=None):
        if self._awan:
            try:
                return self._jalur_awan(path, sumber, pembicara, kemajuan, batal)
            except AITidakTersedia as e:  # gagal sebelum ada potongan yang dikirim (mis. kunci hilang)
                self._gagal_awan(e, 0)
        return self._lokal(path, sumber, pembicara, kemajuan, batal)

    def _transkrip_semua(self, jalur, kemajuan, batal):
        """Dua jalur bersamaan selama awan dipakai (menunggu jaringan, bukan prosesor). Bila tidak, berurutan seperti biasa."""
        if not self._awan or len(jalur) < 2:
            return super()._transkrip_semua(jalur, kemajuan, batal)
        fraksi = [0.0] * len(jalur)
        berhenti = threading.Event()

        def batal_bersama():
            return berhenti.is_set() or bool(batal and batal())

        def kerjakan(urutan):
            path, sumber, pembicara = jalur[urutan]

            def lapor(f):
                fraksi[urutan] = f

            return sumber, self._jalur_dengan_titik(path, sumber, pembicara, lapor, batal_bersama)

        with ThreadPoolExecutor(max_workers=len(jalur), thread_name_prefix="transkrip-awan") as pekerja:
            kerja = [pekerja.submit(kerjakan, i) for i in range(len(jalur))]
            while True:
                _, belum = wait(kerja, timeout=0.5)
                if any(f.done() and f.exception() for f in kerja):
                    berhenti.set()  # satu jalur gagal: jalur lain berhenti di potongan berikutnya
                if kemajuan:  # hanya dari utas ini: koneksi database antrean tidak boleh dipakai utas lain
                    try:
                        kemajuan(sum(fraksi) / len(fraksi))
                    except BaseException:
                        berhenti.set()  # jangan biarkan dua jalur terus mengirim suara ke awan sementara galatnya menunggu
                        raise
                if not belum:
                    break
        galat = [f.exception() for f in kerja if f.exception()]
        if galat:  # galat asli didahulukan dari pembatalan yang hanya akibat jalur lain berhenti
            utama = [e for e in galat if not isinstance(e, (Dibatalkan, DibatalkanTranskrip))]
            raise (utama or galat)[0]
        return dict(f.result() for f in kerja)


def jalur_listen(parameter):
    """Jalur /v1/listen lengkap dengan parameternya. mip_opt_out=true SELALU ikut dan menimpa nilai lain: tanpa itu
    Deepgram menyimpan suara dan boleh memakainya melatih model (dibaca 5-12-2026). Semua permintaan ke Deepgram
    dibangun lewat fungsi ini, sehingga opt-out tidak mungkin terlupa."""
    return "/v1/listen?" + urlencode({**parameter, "mip_opt_out": "true"}, doseq=True)


def _keyterm(petunjuk):
    """Daftar istilah glosarium (kata petunjuk Whisper, dipisah koma) menjadi daftar keyterm Deepgram, tanpa ganda."""
    istilah = []
    for t in (petunjuk or "").split(","):
        t = t.strip()
        if t and t not in istilah:
            istilah.append(t)
    return istilah[:MAKS_KEYTERM]


class TranskriptorDeepgram(TranskriptorAwan):
    """Transkrip lewat Deepgram (Nova-3): rekaman Opus per potongan dikirim apa adanya, jawabannya `utterances` bertanda waktu.
    Titik simpan, cadangan Whisper, dua jalur, retry, dan aturan Rahasia diwarisi dari TranskriptorAwan.
    Pemisahan pembicara (diarisasi) Deepgram TIDAK dipakai: pembicara tetap ditentukan Simak di laptop."""

    def __init__(self, kode="deepgram", *args, bahasa_suara=None, **kw):
        if kode != "deepgram":
            raise ValueError("Kelas ini hanya untuk Deepgram")
        super().__init__(kode, *args, **kw)
        if bahasa_suara is None:  # pengaturan rusak jatuh ke id, bukan menggagalkan transkrip
            bahasa_suara = pengaturan.baca().get("bahasa_deepgram")
            bahasa_suara = bahasa_suara if bahasa_suara in BAHASA_DEEPGRAM else "id"
        elif bahasa_suara not in BAHASA_DEEPGRAM:
            raise ValueError("Bahasa Deepgram tidak dikenal")
        self.bahasa_suara = bahasa_suara

    def identitas_titik(self):
        # Potongan cadangan Whisper tersimpan di titik yang sama, jadi identitas mesin laptop ikut menjadi kunci.
        return (f"awan:{self.kode}:{self.model_awan}:{self.bahasa_suara}:{self._detik_potong}:{self.sidik_petunjuk()}:dg1"
                f"|{Transkriptor.identitas_titik(self)}")

    def _kirim(self, path, kunci_api, petunjuk):
        if not self._awan:  # lapis kedua untuk rapat Rahasia: tanpa izin awan, tidak ada yang keluar walau dipanggil langsung
            raise AITidakTersedia("Suara tidak dikirim ke awan untuk pekerjaan ini.")
        param = {"model": self.model_awan, "language": self.bahasa_suara, "smart_format": "true", "utterances": "true"}
        istilah = _keyterm(petunjuk)
        if istilah:
            param["keyterm"] = istilah
        req = urllib.request.Request(f"{self.alamat}{jalur_listen(param)}", Path(path).read_bytes(),
                                     {"Authorization": f"Token {kunci_api}", "Content-Type": "audio/ogg"})
        try:
            with self._buka(req) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                pesan = json.loads(e.read(2000)).get("err_msg", "")
            except (ValueError, OSError, AttributeError):
                pesan = ""
            arti = {401: "Kunci ditolak.", 402: "Saldo atau kredit habis.", 403: "Akses ditolak.",
                    413: "Berkas terlalu besar.", 429: "Layanan membatasi permintaan."}.get(e.code, "")
            raise AITidakTersedia(brankas.bersihkan(
                f"{self.nama_layanan} menolak transkrip (kode {e.code}). {arti} {str(pesan)[:200]}".strip(), kunci_api)) from None
        except (urllib.error.URLError, OSError, ValueError):
            raise AITidakTersedia(f"{self.nama_layanan} tidak bisa dihubungi. Periksa internet.") from None

    def _potongan_awan(self, berkas, mulai, lama, sumber, pembicara, kunci_api, petunjuk):
        data = self._kirim(berkas, kunci_api, petunjuk)
        hasil = []
        try:
            res = data["results"]
            kalimat = res.get("utterances") or []
            for u in kalimat:  # waktu relatif ke awal potongan
                teks = (u.get("transcript") or "").strip()
                if teks:
                    hasil.append(Segmen(mulai + u["start"], mulai + u["end"], sumber, pembicara, teks))
            if not kalimat:  # tanpa waktu per kalimat: satu segmen per potongan
                teks = ((res.get("channels") or [{}])[0].get("alternatives") or [{}])[0].get("transcript") or ""
                if teks.strip():
                    hasil.append(Segmen(mulai, mulai + lama, sumber, pembicara, teks.strip()))
        except (AttributeError, KeyError, TypeError, IndexError):
            raise AITidakTersedia(f"Jawaban {self.nama_layanan} tidak bisa dibaca.") from None
        return hasil


def _kelas_awan(kode):
    return TranskriptorDeepgram if kode == "deepgram" else TranskriptorAwan


def uji_suara(kode, kunci_api=None, alamat=None):
    """Satu permintaan kecil berisi nada tetap (bukan suara rapat). Mengembalikan teks hasil atau melempar AITidakTersedia."""
    t = _kelas_awan(kode)(kode, kunci_api=kunci_api, alamat=alamat, jeda=(), batas_waktu=40)
    with tempfile.TemporaryDirectory(prefix="simak-uji-") as folder:
        path = Path(folder) / "nada.wav"
        import wave
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes((np.sin(np.arange(16000) * 2 * np.pi * 440 / 16000) * 8000).astype("<i2").tobytes())
        potong = potong_audio(path, folder, 10)
        t._kirim(potong[0][0], t._kunci(), "")
    return True


def buat_transkriptor():
    """Transkriptor untuk satu pekerjaan: awan terpilih dengan cadangan Whisper bila diizinkan, selain itu Whisper di laptop."""
    atur = pengaturan.baca()
    lokal_nama = atur.get("model_whisper")
    if suara_boleh(atur):
        try:
            return _kelas_awan(atur["transkrip_awan"])(atur["transkrip_awan"], nama_model=lokal_nama)
        except ValueError:
            pass  # pengaturan rusak: tetap aman di laptop
    return Transkriptor(lokal_nama)
