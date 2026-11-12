import math
import struct
import types
import wave

import numpy as np
import pytest

from notula.lokasi import AKAR
from notula.perekam import (
    BLOK,
    NAMA_MIKROFON,
    NAMA_SISTEM,
    PemantauUcapan,
    PenulisJalur,
    Perekam,
    perbaiki_wav,
)

LAJU = 16000


class JamPalsu:
    """Jam yang bisa dimajukan sendiri, supaya tes tidak perlu menunggu sungguhan."""

    def __init__(self):
        self.sekarang = 0.0

    def __call__(self):
        return self.sekarang


def blok_sinus(jumlah_frame, kanal=1, amplitudo=0.5):
    nilai = [int(amplitudo * 32767 * math.sin(2 * math.pi * 440 * i / LAJU)) for i in range(jumlah_frame)]
    return struct.pack(f"<{jumlah_frame * kanal}h", *[v for v in nilai for _ in range(kanal)])


def baca_wav(path):
    with wave.open(str(path)) as w:
        return w.getnchannels(), w.getframerate(), w.getnframes()


def test_menulis_wav_dengan_format_benar(tmp_path):
    jam = JamPalsu()
    p = PenulisJalur(tmp_path / "a.wav", 2, LAJU, isi_celah=False, jam=jam)
    p.mulai(0.0)
    p.terima(blok_sinus(1600, kanal=2), 1600)
    durasi = p.selesai(0.1)
    assert baca_wav(tmp_path / "a.wav") == (2, LAJU, 1600)
    assert durasi == pytest.approx(0.1)


def test_celah_tanpa_suara_diisi_hening(tmp_path):
    """Loopback diam 2 detik di tengah: file tetap mengikuti jam sebenarnya."""
    jam = JamPalsu()
    p = PenulisJalur(tmp_path / "s.wav", 1, LAJU, isi_celah=True, jam=jam)
    p.mulai(0.0)
    jam.sekarang = 0.1
    p.terima(blok_sinus(1600), 1600)  # 0,0 sampai 0,1 detik
    jam.sekarang = 2.2
    p.terima(blok_sinus(1600), 1600)  # data berikutnya baru datang di 2,1 sampai 2,2 detik
    assert p.ditulis == int(2.2 * LAJU)


def test_akhir_rekaman_diisi_sampai_durasi_total(tmp_path):
    jam = JamPalsu()
    p = PenulisJalur(tmp_path / "s.wav", 1, LAJU, isi_celah=True, jam=jam)
    p.mulai(0.0)
    jam.sekarang = 0.1
    p.terima(blok_sinus(1600), 1600)
    assert p.selesai(5.0) == pytest.approx(5.0)
    assert baca_wav(tmp_path / "s.wav")[2] == 5 * LAJU


def test_jalur_mikrofon_tidak_diisi_celah(tmp_path):
    jam = JamPalsu()
    p = PenulisJalur(tmp_path / "m.wav", 1, LAJU, isi_celah=False, jam=jam)
    p.mulai(0.0)
    jam.sekarang = 3.0
    p.terima(blok_sinus(1600), 1600)
    assert p.ditulis == 1600


def test_suara_saat_dijeda_dibuang_dan_waktu_jeda_tidak_diisi_hening(tmp_path):
    """Jeda 60 detik di tengah: file tidak berisi hening 60 detik, dan blok yang datang saat jeda tidak ditulis."""
    jam = JamPalsu()
    p = PenulisJalur(tmp_path / "s.wav", 1, LAJU, isi_celah=True, jam=jam)
    p.mulai(0.0)
    jam.sekarang = 0.1
    assert p.terima(blok_sinus(1600), 1600) is True
    p.jeda()
    assert p.dijeda
    jam.sekarang = 30.0
    assert p.terima(blok_sinus(1600), 1600) is False, "blok saat jeda dibuang"
    assert p.level == 0.0 and p.rms == 0.0, "meter kembali ke nol saat jeda"
    jam.sekarang = 60.1
    p.lanjut()
    assert not p.dijeda and p.jeda_total == pytest.approx(60.0)
    jam.sekarang = 60.2
    assert p.terima(blok_sinus(1600), 1600) is True
    assert p.ditulis == 3200, "dua blok, tanpa hening dari waktu jeda"
    assert p.selesai(0.2) == pytest.approx(0.2)
    assert baca_wav(tmp_path / "s.wav")[2] == 3200


def test_hening_asli_sebelum_dan_sesudah_jeda_tetap_diisi(tmp_path):
    """Loopback diam 2 detik setelah lanjut: celah itu nyata, jadi tetap diisi, tetapi jeda tidak ikut."""
    jam = JamPalsu()
    p = PenulisJalur(tmp_path / "s.wav", 1, LAJU, isi_celah=True, jam=jam)
    p.mulai(0.0)
    jam.sekarang = 1.0
    p.jeda()
    jam.sekarang = 11.0
    p.lanjut()  # 10 detik dijeda
    jam.sekarang = 13.1  # 2,1 detik aktif sejak lanjut, tanpa data
    p.terima(blok_sinus(1600), 1600)
    assert abs(p.ditulis - int(3.1 * LAJU)) <= 1, "1 detik sebelum jeda + 2,1 detik sesudahnya (selisih 1 frame karena pembulatan)"


def test_jeda_dua_kali_tidak_menghitung_ganda(tmp_path):
    jam = JamPalsu()
    p = PenulisJalur(tmp_path / "m.wav", 1, LAJU, isi_celah=False, jam=jam)
    p.mulai(0.0)
    jam.sekarang = 1.0
    p.jeda()
    jam.sekarang = 3.0
    p.jeda()  # tombol ditekan lagi: tetap jeda yang sama sejak detik 1
    jam.sekarang = 5.0
    p.lanjut()
    p.lanjut()
    assert p.jeda_total == pytest.approx(4.0)


def test_perekam_detik_berjalan_tidak_menghitung_jeda(monkeypatch):
    jam = JamPalsu()
    monkeypatch.setattr("notula.perekam.time", types.SimpleNamespace(monotonic=jam))
    perekam = Perekam()
    perekam.t0 = 100.0  # seolah sudah mulai merekam
    jam.sekarang = 110.0
    assert perekam.detik_berjalan == pytest.approx(10.0)
    perekam.jeda()
    jam.sekarang = 150.0
    assert perekam.dijeda and perekam.detik_berjalan == pytest.approx(10.0), "waktu berhenti saat jeda"
    perekam.jeda()  # aman dipanggil dua kali
    perekam.lanjut()
    jam.sekarang = 155.0
    assert not perekam.dijeda and perekam.detik_berjalan == pytest.approx(15.0), "40 detik jeda tidak dihitung"


def test_perekam_jeda_menjeda_kedua_jalur(monkeypatch, tmp_path):
    jam = JamPalsu()
    monkeypatch.setattr("notula.perekam.time", types.SimpleNamespace(monotonic=jam))
    perekam = Perekam()
    perekam.t0 = 0.0
    perekam.jalur = {"mikrofon": PenulisJalur(tmp_path / "m.wav", 1, LAJU, False, jam),
                     "sistem": PenulisJalur(tmp_path / "s.wav", 1, LAJU, True, jam)}
    for j in perekam.jalur.values():
        j.mulai(0.0)
    perekam.jeda()
    assert all(j.dijeda for j in perekam.jalur.values())
    perekam.lanjut()
    assert not any(j.dijeda for j in perekam.jalur.values())
    for j in perekam.jalur.values():
        j.wav.close()


def test_perekam_jeda_menolak_bila_tidak_merekam():
    perekam = Perekam()
    with pytest.raises(RuntimeError):
        perekam.jeda()
    with pytest.raises(RuntimeError):
        perekam.lanjut()


def test_celah_kecil_tidak_diisi(tmp_path):
    """Keterlambatan wajar di bawah 0,1 detik tidak boleh menambah hening."""
    jam = JamPalsu()
    p = PenulisJalur(tmp_path / "s.wav", 1, LAJU, isi_celah=True, jam=jam)
    p.mulai(0.0)
    jam.sekarang = 0.15
    p.terima(blok_sinus(1600), 1600)
    assert p.ditulis == 1600


def test_level_dan_rms_suara(tmp_path):
    p = PenulisJalur(tmp_path / "a.wav", 1, LAJU, isi_celah=False, jam=JamPalsu())
    p.mulai(0.0)
    p.terima(blok_sinus(1600, amplitudo=0.5), 1600)
    assert p.level == pytest.approx(0.5, abs=0.01)
    assert p.rms == pytest.approx(0.5 / math.sqrt(2), abs=0.01)
    p.terima(b"\x00\x00" * 1600, 1600)
    assert p.level == 0 and p.rms == 0
    p.selesai(0.2)


CONTOH_UCAPAN = AKAR / "models" / "diarization" / "contoh-dua-pembicara-en.wav"


def isi_pemantau(pemantau, sampel, laju):
    for i in range(0, len(sampel), BLOK):
        pemantau.catat(sampel[i:i + BLOK].astype(np.int16).tobytes())


def test_desis_tanpa_ucapan_memicu_peringatan():
    rng = np.random.default_rng(0)
    m = PemantauUcapan(LAJU, 1, masa_amat=5)
    isi_pemantau(m, rng.normal(0, 0.01 * 32767, 5 * LAJU), LAJU)
    assert not m.tidak_ada_ucapan(3)  # belum lewat masa amat
    assert m.tidak_ada_ucapan(5)


def test_klik_singkat_tidak_dianggap_ucapan():
    rng = np.random.default_rng(1)
    sampel = rng.normal(0, 0.006 * 32767, 5 * LAJU)
    sampel[LAJU:LAJU + 300] = 0.6 * 32767  # ketukan keyboard
    m = PemantauUcapan(LAJU, 1, masa_amat=5)
    isi_pemantau(m, sampel, LAJU)
    assert m.tidak_ada_ucapan(5)


@pytest.mark.skipif(not CONTOH_UCAPAN.exists(), reason="contoh ucapan resmi sherpa-onnx belum diunduh")
def test_ucapan_sungguhan_tidak_memicu_peringatan():
    with wave.open(str(CONTOH_UCAPAN)) as w:
        laju = w.getframerate()
        sampel = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64)
    m = PemantauUcapan(laju, 1, masa_amat=10)
    isi_pemantau(m, sampel, laju)
    assert not m.tidak_ada_ucapan(10)


def test_ucapan_dari_48khz_stereo_tetap_dikenali():
    """Mikrofon laptop memberi 48 kHz stereo; pemantau harus mengubahnya ke 16 kHz mono."""
    if not CONTOH_UCAPAN.exists():
        pytest.skip("contoh ucapan resmi sherpa-onnx belum diunduh")
    with wave.open(str(CONTOH_UCAPAN)) as w:
        asli = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64)
    tinggi = np.repeat(asli, 3)  # 16 kHz ke 48 kHz
    stereo = np.column_stack([tinggi, tinggi]).ravel()
    m = PemantauUcapan(48000, 2, masa_amat=10)
    for i in range(0, len(stereo), BLOK * 2):
        m.catat(stereo[i:i + BLOK * 2].astype(np.int16).tobytes())
    assert not m.tidak_ada_ucapan(10)


def test_wav_yang_kepalanya_rusak_bisa_dipulihkan(tmp_path):
    """Tiru listrik padam: audio 3 detik ada di file, tetapi ukuran di kepala WAV tercatat 0."""
    path = tmp_path / "terputus.wav"
    p = PenulisJalur(path, 2, LAJU, isi_celah=False, jam=JamPalsu())
    p.mulai(0.0)
    for _ in range(30):
        p.terima(blok_sinus(1600, kanal=2), 1600)
    p.selesai(3.0)
    isi = bytearray(path.read_bytes())
    isi[4:8] = (36).to_bytes(4, "little")
    isi[40:44] = (0).to_bytes(4, "little")
    path.write_bytes(bytes(isi))
    assert baca_wav(path)[2] == 0

    assert perbaiki_wav(path) == pytest.approx(3.0)
    assert baca_wav(path) == (2, LAJU, 3 * LAJU)


def test_perbaiki_wav_menolak_file_bukan_wav(tmp_path):
    path = tmp_path / "bukan.wav"
    path.write_bytes(b"bukan audio" * 10)
    assert perbaiki_wav(path) is None
    assert path.read_bytes() == b"bukan audio" * 10


def rekam_satu_detik(tmp_path, monkeypatch, rekam_wav):
    monkeypatch.setattr("notula.pengaturan.baca", lambda: {"rekam_wav": rekam_wav})
    perekam = Perekam()
    try:
        perekam.mulai(tmp_path)
    except Exception as e:
        pytest.skip(f"Perangkat audio tidak tersedia: {e}")
    import time

    time.sleep(1.0)
    durasi = perekam.berhenti()
    assert durasi == pytest.approx(1.0, abs=0.3)
    assert not perekam.merekam
    return durasi


def test_rekam_sungguhan_satu_detik_wav(tmp_path, monkeypatch):
    """Pengaturan rekam_wav: merekam 1 detik dengan perangkat asli ke WAV. Dilewati bila tidak ada perangkat WASAPI."""
    durasi = rekam_satu_detik(tmp_path, monkeypatch, rekam_wav=True)
    for nama in (NAMA_MIKROFON, NAMA_SISTEM):
        kanal, laju, frame = baca_wav(tmp_path / nama)
        assert frame / laju == pytest.approx(durasi, abs=0.3)
    assert not list(tmp_path.glob("*.ogg"))


def test_rekam_sungguhan_satu_detik_opus_bawaan(tmp_path, monkeypatch):
    """Bawaan: merekam 1 detik dengan perangkat asli langsung ke Opus, tanpa WAV sama sekali."""
    durasi = rekam_satu_detik(tmp_path, monkeypatch, rekam_wav=False)
    assert not list(tmp_path.glob("*.wav")), "tidak ada WAV yang ditulis"
    for nama in ("mikrofon.ogg", "sistem.ogg"):
        detik, _, kanal, laju = baca_ogg(tmp_path / nama)
        assert detik == pytest.approx(durasi, abs=0.4) and kanal == 1 and laju == 48000


# Merekam langsung ke Opus (.ogg), bukan WAV

def baca_ogg(path):
    """(detik, jumlah sampel, kanal, laju) hasil membaca file Opus sampai habis."""
    import av

    with av.open(str(path)) as wadah:
        st = wadah.streams.audio[0]
        total = sum(f.samples for f in wadah.decode(audio=0))
        return total / st.rate, total, st.channels, st.rate


def sinus_stereo(jumlah_frame, laju=48000):
    nilai = [int(0.4 * 32767 * math.sin(2 * math.pi * 440 * i / laju)) for i in range(jumlah_frame)]
    return struct.pack(f"<{jumlah_frame * 2}h", *[v for v in nilai for _ in range(2)])


def test_opus_mono_durasi_sama_dan_jauh_lebih_kecil_dari_wav(tmp_path):
    jam = JamPalsu()
    p = PenulisJalur(tmp_path / "m.ogg", 1, LAJU, isi_celah=False, jam=jam)
    p.mulai(0.0)
    for _ in range(30):  # 30 blok 0,1 detik = 3 detik
        p.terima(blok_sinus(1600), 1600)
    assert p.selesai(3.0) == pytest.approx(3.0)
    detik, _, kanal, laju = baca_ogg(tmp_path / "m.ogg")
    assert detik == pytest.approx(3.0, abs=0.1) and kanal == 1 and laju == 48000
    assert (tmp_path / "m.ogg").stat().st_size < 3 * LAJU * 2 / 4, "jauh di bawah ukuran WAV 3 detik"


def test_opus_stereo_48khz_dijadikan_mono(tmp_path):
    """Mikrofon laptop biasanya 48 kHz stereo: hasilnya mono 48 kHz dengan durasi yang sama."""
    p = PenulisJalur(tmp_path / "m.ogg", 2, 48000, isi_celah=False, jam=JamPalsu())
    p.mulai(0.0)
    for _ in range(20):
        p.terima(sinus_stereo(4800), 4800)  # 20 x 0,1 detik
    p.selesai(2.0)
    detik, _, kanal, laju = baca_ogg(tmp_path / "m.ogg")
    assert detik == pytest.approx(2.0, abs=0.1) and kanal == 1 and laju == 48000


def test_opus_celah_sistem_diisi_hening_dan_jeda_tidak_ikut(tmp_path):
    jam = JamPalsu()
    p = PenulisJalur(tmp_path / "s.ogg", 1, LAJU, isi_celah=True, jam=jam)
    p.mulai(0.0)
    jam.sekarang = 0.1
    p.terima(blok_sinus(1600), 1600)
    p.jeda()
    jam.sekarang = 30.0
    p.lanjut()  # 29,9 detik dijeda
    jam.sekarang = 32.2  # 2,2 detik aktif sejak jeda mulai, termasuk celah 2 detik tanpa data
    p.terima(blok_sinus(1600), 1600)
    assert p.selesai(2.3) == pytest.approx(2.3, abs=0.01)
    detik, *_ = baca_ogg(tmp_path / "s.ogg")
    assert detik == pytest.approx(2.3, abs=0.1), "jeda 30 detik tidak masuk ke file"


def test_opus_file_terpotong_tetap_bisa_dibaca_dan_dipulihkan(tmp_path):
    """Simak mati mendadak: file dipotong di tengah, durasinya tetap terbaca dari bagian yang utuh."""
    from notula.perekam import perbaiki_opus

    p = PenulisJalur(tmp_path / "m.ogg", 1, LAJU, isi_celah=False, jam=JamPalsu())
    p.mulai(0.0)
    rng = np.random.default_rng(1)
    for _ in range(100):  # 10 detik derau supaya ukuran file cukup besar untuk dipotong
        p.terima((rng.integers(-8000, 8000, 1600)).astype("<i2").tobytes(), 1600)
    p.selesai(10.0)
    utuh = (tmp_path / "m.ogg").read_bytes()
    terpotong = tmp_path / "potong.ogg"
    terpotong.write_bytes(utuh[: int(len(utuh) * 0.6)])
    durasi = perbaiki_opus(terpotong)
    assert durasi is not None and 3.0 < durasi < 8.0, "sebagian besar bagian awal tetap terselamatkan"
    assert perbaiki_opus(tmp_path / "tidak-ada.ogg") is None


def test_opus_file_tanpa_audio_dikenali_kosong(tmp_path):
    from notula.perekam import perbaiki_opus

    p = PenulisJalur(tmp_path / "m.ogg", 1, LAJU, isi_celah=False, jam=JamPalsu())
    p.selesai(0.0)
    ada = (tmp_path / "m.ogg").exists()
    assert not ada or (tmp_path / "m.ogg").stat().st_size < 2048, "kosong atau kepala file saja, supaya hapus_rapat_kosong bisa membuangnya"
    assert not perbaiki_opus(tmp_path / "m.ogg")


def test_opus_ditulis_bisa_dibaca_pemutar_dan_transkrip(tmp_path):
    """Jalur lama (berkas_audio, putar) menemukan .ogg tanpa perubahan: namanya tetap mikrofon/sistem."""
    from notula.perekam import berkas_audio

    p = PenulisJalur(tmp_path / "mikrofon.ogg", 1, LAJU, isi_celah=False, jam=JamPalsu())
    p.mulai(0.0)
    p.terima(blok_sinus(16000), 16000)
    p.selesai(1.0)
    assert berkas_audio(tmp_path, NAMA_MIKROFON) == tmp_path / "mikrofon.ogg"
