"""Tes: putar potongan audio, betulkan transkrip dengan usulan kamus, pemberitahuan saat proses selesai."""

import base64
import io
import math
import wave
from datetime import datetime

import pytest

from notula import glosarium
from notula.jembatan import Jembatan, usulan_kamus
from notula.penyimpanan import Penyimpanan, Segmen


def tulis_wav(path, detik, laju, kanal, nada):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(kanal)
        w.setsampwidth(2)
        w.setframerate(laju)
        w.writeframes(b"".join(int(6000 * math.sin(2 * math.pi * nada * i / laju)).to_bytes(2, "little", signed=True) * kanal
                               for i in range(int(detik * laju))))


@pytest.fixture
def jembatan(tmp_path, monkeypatch):
    kamus = tmp_path / "glosarium.txt"
    kamus.write_text("PRK | Pekan Raya Komunitas |\n", encoding="utf-8")
    monkeypatch.setattr(glosarium, "FILE_GLOSARIUM", kamus)
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    r = simpan.buat_rapat("Rapat", datetime(2026, 10, 25, 9, 0))
    tulis_wav(r.folder / "mikrofon.wav", 6, 48000, 1, 300)
    tulis_wav(r.folder / "sistem.wav", 6, 48000, 2, 500)
    simpan.selesaikan_rekaman(r.id, 6.0)
    simpan.simpan_segmen(r.id, [Segmen(1.0, 2.0, "mikrofon", "Pengguna 1", "Danya kirim data hari Jumat."),
                                Segmen(3.0, 4.0, "sistem", "Pembicara 1", "Baik.")])
    simpan.tutup()
    pesan = []
    j = Jembatan(db, folder, beri_tahu=lambda judul, isi: pesan.append((judul, isi)))
    j.rid, j.pesan, j.db, j.folder = r.id, pesan, db, folder
    return j


def test_potong_audio_campur_dua_jalur_mono_16k(jembatan):
    h = jembatan.potong_audio(jembatan.rid, 2.0, 20)
    assert h["ok"] and h["lama"] == pytest.approx(4.0, abs=0.01) and h["habis"] is True
    wav = base64.b64decode(h["data"].split(",", 1)[1])
    with wave.open(io.BytesIO(wav)) as w:
        assert (w.getnchannels(), w.getframerate(), w.getnframes()) == (1, 16000, 64000)
    assert jembatan.potong_audio(jembatan.rid, 2.0, 1)["habis"] is False
    assert jembatan.potong_audio(9999, 0)["ok"] is False


def test_betulkan_kalimat_dan_usulan_kamus(jembatan):
    h = jembatan.ubah_teks_segmen(jembatan.rid, 0, "  Dania kirim data hari Jumat. ")
    assert h["ok"] and h["rapat"]["segmen"][0]["teks"] == "Dania kirim data hari Jumat."
    assert h["usul"] == {"benar": "Dania", "salah": "Danya"}
    assert jembatan.ubah_teks_segmen(jembatan.rid, 1, " ")["ok"] is False
    assert jembatan.ubah_teks_segmen(jembatan.rid, 7, "x")["ok"] is False


def test_usulan_kamus_hanya_untuk_satu_istilah_pendek():
    assert usulan_kamus("acara pe er ka minggu depan", "acara PRK minggu depan") is None, "sudah ada di kamus"
    assert usulan_kamus("kita rapat lagi", "kita rapat lagi besok") is None, "menambah kata, bukan mengganti"
    assert usulan_kamus("satu dua tiga", "satu empat lima enam tujuh delapan tiga") is None, "terlalu panjang"
    assert usulan_kamus("pak edi datang", "Pak Edi datang") is None, "hanya beda huruf besar"
    assert usulan_kamus("hubungi sinot kupang", "hubungi Sinode Kupang") == {"benar": "Sinode Kupang", "salah": "sinot kupang"}


def test_pemberitahuan_sekali_saat_selesai(jembatan):
    simpan = Penyimpanan(jembatan.db, jembatan.folder)
    simpan.antre(jembatan.rid, "ringkas")
    jembatan._saat_antrean_berubah(jembatan.rid)
    assert jembatan.pesan == [], "masih menunggu: belum ada pemberitahuan"
    simpan.perbarui_antrean(jembatan.rid, status="selesai")
    simpan.tutup()
    jembatan._saat_antrean_berubah(jembatan.rid)
    jembatan._saat_antrean_berubah(jembatan.rid)
    assert jembatan.pesan == [("Ringkasan siap", "Rapat")], "satu kali saja"


def test_padatkan_audio_lalu_tetap_bisa_diputar(jembatan):
    import shutil

    r = jembatan.ambil_rapat(jembatan.rid)
    # Rekaman uji hanya 6 detik: perkiraan ukuran padatnya di bawah 0,1 MB
    assert r["ada_audio"] and not r["audio_padat"] and r["perkiraan_padat_mb"] == 0.0
    dibuang = []
    jembatan._buang = lambda p: (dibuang.append(p.name), p.unlink())
    h = jembatan.padatkan_audio(jembatan.rid)
    assert h["ok"] and h["sesudah_mb"] < h["sebelum_mb"] / 5
    assert sorted(dibuang) == ["mikrofon.wav", "sistem.wav"]
    r = h["rapat"]
    assert r["ada_audio"] and r["audio_padat"]
    folder = jembatan.folder
    assert sorted(p.name for p in next(folder.iterdir()).iterdir()) == ["mikrofon.ogg", "sistem.ogg"]
    # Pemutar membaca file padat: potongan dari detik 2 tetap sekitar 4 detik, mono 16 kHz
    p = jembatan.potong_audio(jembatan.rid, 2.0, 20)
    assert p["ok"] and p["lama"] == pytest.approx(4.0, abs=0.1)
    assert jembatan.padatkan_audio(jembatan.rid)["ok"] is False, "tidak ada WAV lagi"
    from notula.perekam import NAMA_MIKROFON, berkas_audio
    assert berkas_audio(next(folder.iterdir()), NAMA_MIKROFON).suffix == ".ogg", "transkrip ulang memakai file padat"
    shutil.rmtree(folder)
