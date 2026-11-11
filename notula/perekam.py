"""Rekam mikrofon dan audio sistem (WASAPI loopback) bersamaan ke dua file WAV.

Audio sistem adalah suara yang keluar dari speaker atau earbuds, misalnya suara
peserta Zoom. Pola pencarian perangkat loopback mengikuti contoh resmi PyAudioWPatch.

Bagian yang tidak butuh perangkat audio (penulisan WAV, pengisian celah hening,
level suara, peringatan mikrofon pelan) dipisah supaya bisa dites otomatis.
"""

import array
import math
import queue
import threading
import time
import wave
from pathlib import Path

LEBAR_SAMPEL = 2  # 16-bit
BLOK = 1024
NAMA_MIKROFON = "mikrofon.wav"
NAMA_SISTEM = "sistem.wav"
AKHIRAN_PADAT = ".ogg"  # audio yang sudah dipadatkan (Opus), lihat putar.padatkan


def berkas_audio(folder, nama):
    """File satu jalur: WAV asli, atau versi padatnya bila WAV sudah dipadatkan."""
    wav = Path(folder) / nama
    padat = wav.with_suffix(AKHIRAN_PADAT)
    return padat if not wav.exists() and padat.exists() else wav


def file_audio(folder):
    """Semua file suara rapat: WAV dan yang sudah dipadatkan."""
    folder = Path(folder)
    return sorted([*folder.glob("*.wav"), *folder.glob("*" + AKHIRAN_PADAT)]) if folder.exists() else []


KBPS_REKAM = 32  # Opus mono: sekitar 14 MB per jam per jalur, WAV 48 kHz stereo sekitar 690 MB


class PenulisOpus:
    """Pengganti `wave.open` yang menulis langsung ke Opus (.ogg), bukan WAV.

    Callback audio hanya menaruh data ke antrean; pemadatan dikerjakan utas terpisah supaya
    rekaman tidak tersendat. Audio diubah ke mono 48 kHz (sama dengan pemadatan manual di
    putar.padatkan), jadi pemutaran dan transkrip memakai jalur yang sudah ada. Ogg ditulis
    halaman demi halaman: bila Simak mati mendadak, hanya sekitar satu detik terakhir yang hilang
    dan sisanya tetap bisa dibaca (lihat `perbaiki_opus`).
    """

    def __init__(self, path, kanal, laju):
        import av

        self.kanal = kanal
        self.laju = laju
        self.galat = None  # pesan bila pemadatan gagal di tengah rekaman
        self._total = 0
        self._tutup = False
        self._wadah = av.open(str(path), "w", format="ogg")
        try:
            self._st = self._wadah.add_stream("libopus", rate=48000)
            self._st.layout = "mono"
            self._st.bit_rate = KBPS_REKAM * 1000
            self._pengubah = av.AudioResampler(format=self._st.codec_context.format.name, layout="mono", rate=48000)
        except Exception:
            self._wadah.close()
            raise
        self._antre = queue.Queue()
        self._utas = threading.Thread(target=self._kerja, name="penulis-opus", daemon=True)
        self._utas.start()

    def writeframes(self, data):
        if not self._tutup:
            self._antre.put(bytes(data))

    def _kodekan(self, frame):
        for f in self._pengubah.resample(frame):
            for paket in self._st.encode(f):
                self._wadah.mux(paket)

    def _kerja(self):
        import av
        import numpy as np
        from fractions import Fraction

        while True:
            data = self._antre.get()
            if data is None:
                break
            if self.galat:
                continue  # setelah galat, antrean tetap dikuras supaya tidak menumpuk
            try:
                sampel = np.frombuffer(data, dtype=np.int16)
                sampel = sampel[: len(sampel) // self.kanal * self.kanal].reshape(-1, self.kanal)
                mono = (sampel.mean(axis=1) if self.kanal > 1 else sampel[:, 0]).astype(np.int16)
                frame = av.AudioFrame.from_ndarray(mono.reshape(1, -1), format="s16", layout="mono")
                frame.sample_rate = self.laju
                frame.time_base = Fraction(1, self.laju)
                frame.pts = self._total
                self._total += len(mono)
                self._kodekan(frame)
            except Exception as e:
                self.galat = str(e)
        try:
            if not self.galat:
                self._kodekan(None)
                for paket in self._st.encode(None):
                    self._wadah.mux(paket)
        except Exception as e:
            self.galat = str(e)
        finally:
            self._wadah.close()

    def close(self):
        """Selesaikan file. Aman dipanggil dua kali."""
        if self._tutup:
            return
        self._tutup = True
        self._antre.put(None)
        self._utas.join(timeout=60)


class PenulisJalur:
    """Menulis satu jalur audio (WAV, atau Opus bila path berakhiran .ogg) dan mencatat level suaranya.

    Loopback WASAPI tidak mengirim data saat tidak ada suara yang diputar. Dengan
    `isi_celah=True`, celah itu diisi hening berdasarkan jam supaya waktu di file
    tetap sama dengan waktu sebenarnya.
    """

    def __init__(self, path, kanal, laju, isi_celah, jam=time.monotonic):
        self.kanal = kanal
        self.laju = laju
        self.isi_celah = isi_celah
        self.jam = jam
        if Path(path).suffix.lower() == ".ogg":
            self.wav = PenulisOpus(path, kanal, laju)  # nama `wav` dipertahankan: yang dipakai hanya writeframes dan close
        else:
            self.wav = wave.open(str(path), "wb")
            self.wav.setnchannels(kanal)
            self.wav.setsampwidth(LEBAR_SAMPEL)
            self.wav.setframerate(laju)
        self.ditulis = 0
        self.level = 0.0  # puncak blok terakhir, 0 sampai 1
        self.rms = 0.0  # kekerasan rata-rata blok terakhir, 0 sampai 1
        self.t0 = None
        self.kunci = threading.Lock()
        self.jeda_mulai = None  # jam saat dijeda; None bila sedang merekam
        self.jeda_total = 0.0  # jumlah detik yang sudah dijeda

    def mulai(self, t0):
        self.t0 = t0

    @property
    def dijeda(self):
        return self.jeda_mulai is not None

    def jeda(self):
        """Berhenti menulis. Suara yang datang selama dijeda dibuang, bukan diisi hening."""
        with self.kunci:
            if self.jeda_mulai is None:
                self.jeda_mulai = self.jam()
                self.level = self.rms = 0.0

    def lanjut(self):
        with self.kunci:
            if self.jeda_mulai is not None:
                self.jeda_total += self.jam() - self.jeda_mulai
                self.jeda_mulai = None

    def _hening(self, jumlah_frame):
        if jumlah_frame > 0:
            self.wav.writeframes(b"\x00" * jumlah_frame * self.kanal * LEBAR_SAMPEL)
            self.ditulis += jumlah_frame

    def terima(self, data, jumlah_frame):
        """Tulis satu blok. Mengembalikan False bila dibuang karena sedang dijeda."""
        with self.kunci:
            if self.jeda_mulai is not None:
                return False
            if self.isi_celah:
                # Waktu jeda tidak dihitung: file hanya berisi waktu yang direkam
                harapan = int((self.jam() - self.t0 - self.jeda_total) * self.laju) - jumlah_frame
                if harapan - self.ditulis > self.laju // 10:
                    self._hening(harapan - self.ditulis)
            self.wav.writeframes(data)
            self.ditulis += jumlah_frame
            sampel = array.array("h", data)
            if sampel:
                self.level = max(abs(min(sampel)), max(sampel)) / 32767
                self.rms = math.sqrt(sum(s * s for s in sampel) / len(sampel)) / 32767
            return True

    def selesai(self, total_detik):
        with self.kunci:
            if self.isi_celah:
                self._hening(int(total_detik * self.laju) - self.ditulis)
            self.wav.close()
        return self.ditulis / self.laju


class PemantauUcapan:
    """Memeriksa apakah ada ucapan di mikrofon selama `masa_amat` detik pertama.

    Uji 23-10-2026 menunjukkan kekerasan suara saja tidak bisa membedakan "tidak ada
    ucapan" dari "ucapan pelan" pada mikrofon laptop. Karena itu dipakai VAD Silero
    bawaan faster-whisper, yang mengenali bentuk suara manusia. Audio diubah ke mono
    16 kHz, disimpan sampai `masa_amat` detik, lalu diperiksa sekali.
    """

    LAJU_VAD = 16000

    def __init__(self, laju, kanal, masa_amat=20.0):
        self.laju = laju
        self.kanal = kanal
        self.masa_amat = masa_amat
        self._potongan = []
        self._jumlah = 0
        self._hasil = None
        self.kunci = threading.Lock()

    def catat(self, data):
        if self._jumlah >= self.masa_amat * self.laju:
            return
        import numpy as np

        sampel = np.frombuffer(data, dtype=np.int16).reshape(-1, self.kanal).mean(axis=1) / 32768
        with self.kunci:
            self._potongan.append(sampel.astype(np.float32))
            self._jumlah += len(sampel)

    def _audio_16k(self):
        import numpy as np

        with self.kunci:
            audio = np.concatenate(self._potongan) if self._potongan else np.zeros(0, dtype=np.float32)
        if self.laju == self.LAJU_VAD or len(audio) == 0:
            return audio
        panjang = int(len(audio) * self.LAJU_VAD / self.laju)
        return np.interp(np.linspace(0, len(audio) - 1, panjang), np.arange(len(audio)), audio).astype(np.float32)

    def tidak_ada_ucapan(self, detik_berjalan):
        """True bila masa amat sudah lewat dan VAD tidak menemukan ucapan sama sekali."""
        if detik_berjalan < self.masa_amat or self._jumlah < self.masa_amat * self.laju * 0.9:
            return False
        if self._hasil is None:
            from faster_whisper.vad import VadOptions, get_speech_timestamps

            self._hasil = not get_speech_timestamps(self._audio_16k(), VadOptions())
            self._potongan = []
        return self._hasil


def perbaiki_wav(path):
    """Pulihkan WAV yang tidak ditutup dengan benar (aplikasi tertutup paksa saat merekam).

    Modul wave menulis ukuran data di kepala file hanya saat file ditutup. Bila
    aplikasi mati di tengah rekaman, audionya tetap ada di file tetapi kepalanya
    mencatat ukuran 0. Fungsi ini menulis ulang ukuran itu dari ukuran file sebenarnya.
    Mengembalikan durasi dalam detik, atau None bila file bukan WAV yang dikenali.
    """
    path = Path(path)
    ukuran = path.stat().st_size
    with open(path, "r+b") as f:
        kepala = f.read(44)
        if len(kepala) < 44 or kepala[:4] != b"RIFF" or kepala[8:12] != b"WAVE" or kepala[36:40] != b"data":
            return None
        kanal = int.from_bytes(kepala[22:24], "little")
        laju = int.from_bytes(kepala[24:28], "little")
        lebar = int.from_bytes(kepala[34:36], "little") // 8
        data = (ukuran - 44) // (kanal * lebar) * (kanal * lebar)
        f.seek(4)
        f.write((36 + data).to_bytes(4, "little"))
        f.seek(40)
        f.write(data.to_bytes(4, "little"))
    return data / (kanal * lebar * laju)


def perbaiki_opus(path):
    """Durasi (detik) file Opus yang mungkin terpotong karena Simak mati saat merekam.

    Ogg tidak menyimpan ukuran total di kepala file, jadi tidak ada yang perlu ditulis ulang:
    cukup dibaca sampai bagian terakhir yang utuh. Mengembalikan None bila file tidak bisa dibaca
    sama sekali (misalnya hanya berisi kepala file).
    """
    import av

    try:
        with av.open(str(path)) as wadah:
            if wadah.duration:
                return float(wadah.duration) / 1e6
            total = 0
            for frame in wadah.decode(audio=0):
                total += frame.samples / frame.sample_rate
            return total or None
    except Exception:
        return None


def _pyaudio():
    import pyaudiowpatch

    return pyaudiowpatch


def daftar_mikrofon():
    """Daftar mikrofon WASAPI sebagai [(indeks, nama)], mikrofon default di urutan pertama."""
    pa = _pyaudio()
    p = pa.PyAudio()
    try:
        wasapi = p.get_host_api_info_by_type(pa.paWASAPI)
        hasil = []
        for i in range(p.get_device_count()):
            d = p.get_device_info_by_index(i)
            if d["hostApi"] == wasapi["index"] and d["maxInputChannels"] > 0 and not d.get("isLoopbackDevice"):
                hasil.append((d["index"], d["name"]))
        hasil.sort(key=lambda x: x[0] != wasapi["defaultInputDevice"])
        return hasil
    finally:
        p.terminate()


def level_blok(data):
    """Puncak suara satu blok audio 16-bit, 0 sampai 1."""
    sampel = array.array("h", data)
    return max(abs(min(sampel)), max(sampel)) / 32767 if sampel else 0.0


class PencobaMikrofon:
    """Mendengarkan mikrofon tanpa menyimpan apa pun, untuk langkah 'Coba mikrofon' di sambutan."""

    def __init__(self):
        self.level = 0.0
        self.puncak = 0.0  # level tertinggi sejak mulai
        self._p = None
        self._stream = None

    def mulai(self, indeks_mikrofon=None):
        self.berhenti()
        pa = _pyaudio()
        self._p = pa.PyAudio()
        try:
            if indeks_mikrofon is None:
                indeks_mikrofon = self._p.get_host_api_info_by_type(pa.paWASAPI)["defaultInputDevice"]
            mik = self._p.get_device_info_by_index(indeks_mikrofon)

            def terima(data, jumlah_frame, info, status):
                self.level = level_blok(data)
                self.puncak = max(self.puncak, self.level)
                return (None, pa.paContinue)

            self.level = self.puncak = 0.0
            self._stream = self._p.open(format=pa.paInt16, channels=mik["maxInputChannels"],
                                        rate=int(mik["defaultSampleRate"]), input=True,
                                        input_device_index=indeks_mikrofon, frames_per_buffer=BLOK,
                                        stream_callback=terima)
        except Exception:
            self.berhenti()
            raise

    def berhenti(self):
        if self._stream is not None:
            try:
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        if self._p is not None:
            self._p.terminate()
            self._p = None
        self.level = 0.0


class Perekam:
    """Merekam dua jalur sekaligus. Dipakai: mulai(folder) lalu berhenti()."""

    def __init__(self):
        self.p = None
        self.jalur = {}
        self.stream = {}
        self.t0 = None
        self.pemantau = None
        self.nama_perangkat = {}
        self.jeda_sejak = None  # jam saat dijeda; None bila sedang merekam
        self.jeda_total = 0.0  # jumlah detik yang sudah dijeda
        self.opus = True  # False: rekam WAV mentah (pengaturan "rekam_wav"); besar, tapi tanpa pemadatan

    @property
    def merekam(self):
        return self.t0 is not None

    @property
    def dijeda(self):
        return self.jeda_sejak is not None

    @property
    def detik_berjalan(self):
        """Lama rekaman yang sungguh tersimpan: waktu jeda tidak dihitung."""
        if not self.t0:
            return 0.0
        sampai = self.jeda_sejak if self.dijeda else time.monotonic()
        return sampai - self.t0 - self.jeda_total

    def jeda(self):
        """Hentikan penulisan kedua jalur sementara. Aman dipanggil dua kali."""
        if not self.merekam:
            raise RuntimeError("Perekam tidak sedang berjalan")
        if self.dijeda:
            return
        self.jeda_sejak = time.monotonic()
        for penulis in self.jalur.values():
            penulis.jeda()

    def lanjut(self):
        if not self.merekam:
            raise RuntimeError("Perekam tidak sedang berjalan")
        if not self.dijeda:
            return
        self.jeda_total += time.monotonic() - self.jeda_sejak
        self.jeda_sejak = None
        for penulis in self.jalur.values():
            penulis.lanjut()

    def level(self, nama):
        j = self.jalur.get(nama)
        return j.level if j else 0.0

    def mikrofon_tanpa_ucapan(self):
        """Panggil dari tampilan (bukan dari callback audio): pemeriksaan VAD butuh sekitar 0,1 detik."""
        return self.merekam and self.pemantau.tidak_ada_ucapan(self.detik_berjalan)

    def _cari_loopback(self, p, pa):
        wasapi = p.get_host_api_info_by_type(pa.paWASAPI)
        keluaran = p.get_device_info_by_index(wasapi["defaultOutputDevice"])
        if keluaran.get("isLoopbackDevice"):
            return keluaran
        for perangkat in p.get_loopback_device_info_generator():
            if keluaran["name"] in perangkat["name"]:
                return perangkat
        raise RuntimeError(f"Perangkat loopback untuk '{keluaran['name']}' tidak ditemukan")

    def _buka(self, nama, perangkat, path, isi_celah):
        pa = _pyaudio()
        kanal, laju = perangkat["maxInputChannels"], int(perangkat["defaultSampleRate"])
        penulis = None
        if self.opus:
            try:
                penulis = PenulisJalur(Path(path).with_suffix(".ogg"), kanal, laju, isi_celah)
            except Exception:
                penulis = None  # pemadat Opus tidak tersedia: jatuh ke WAV supaya rekaman tetap jalan
                Path(path).with_suffix(".ogg").unlink(missing_ok=True)
        if penulis is None:
            penulis = PenulisJalur(path, kanal, laju, isi_celah)

        def terima(data, jumlah_frame, info, status):
            if penulis.terima(data, jumlah_frame) and nama == "mikrofon":
                self.pemantau.catat(data)
            return (None, pa.paContinue)

        self.jalur[nama] = penulis
        self.nama_perangkat[nama] = perangkat["name"]
        self.stream[nama] = self.p.open(
            format=pa.paInt16,
            channels=penulis.kanal,
            rate=penulis.laju,
            input=True,
            input_device_index=perangkat["index"],
            frames_per_buffer=BLOK,
            stream_callback=terima,
            start=False,
        )

    def mulai(self, folder, indeks_mikrofon=None):
        if self.merekam:
            raise RuntimeError("Perekam sedang berjalan")
        from notula import pengaturan

        self.opus = not pengaturan.baca().get("rekam_wav", False)
        pa = _pyaudio()
        folder = Path(folder)
        self.p = pa.PyAudio()
        try:
            wasapi = self.p.get_host_api_info_by_type(pa.paWASAPI)
            if indeks_mikrofon is None:
                indeks_mikrofon = wasapi["defaultInputDevice"]
            mik = self.p.get_device_info_by_index(indeks_mikrofon)
            self.pemantau = PemantauUcapan(int(mik["defaultSampleRate"]), mik["maxInputChannels"])
            self._buka("mikrofon", mik, folder / NAMA_MIKROFON, isi_celah=False)
            self._buka("sistem", self._cari_loopback(self.p, pa), folder / NAMA_SISTEM, isi_celah=True)
        except Exception:
            self._tutup_semua()
            raise
        self.t0 = time.monotonic()
        self.jeda_sejak, self.jeda_total = None, 0.0
        for nama, penulis in self.jalur.items():
            penulis.mulai(self.t0)
            self.stream[nama].start_stream()

    def berhenti(self):
        """Hentikan rekaman, tutup file, kembalikan durasi dalam detik (tanpa waktu jeda)."""
        if not self.merekam:
            raise RuntimeError("Perekam tidak sedang berjalan")
        total = self.detik_berjalan
        for s in self.stream.values():
            s.stop_stream()
            s.close()
        for penulis in self.jalur.values():
            penulis.selesai(total)
        self._tutup_semua()
        return total

    def _tutup_semua(self):
        for s in self.stream.values():
            try:
                s.close()
            except Exception:
                pass
        for penulis in self.jalur.values():
            penulis.wav.close()  # aman dipanggil dua kali
        if self.p:
            self.p.terminate()
        self.p = None
        self.stream = {}
        self.jalur = {}
        self.t0 = None
        self.jeda_sejak, self.jeda_total = None, 0.0
