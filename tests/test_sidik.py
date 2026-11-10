"""Saran nama pembicara dari sidik suara yang pernah diberi nama di rapat lain (hanya saran, tidak pernah otomatis)."""

import sqlite3
from datetime import datetime

import numpy as np
import pytest

from notula import data_pindah, migrasi
from notula.jembatan import Jembatan
from notula.pembicara import PemisahPembicara
from notula.penyimpanan import Penyimpanan, Segmen


def vektor(arah, derau=0.0, dim=192, benih=0):
    """Vektor satuan bersudut `derau` dari sumbu `arah` (kosinus = cos(derau))."""
    v = np.zeros(dim)
    v[arah] = np.cos(derau)
    v[(arah + 1) % dim] = np.sin(derau)
    return v


@pytest.fixture
def simpan(tmp_path):
    s = Penyimpanan(tmp_path / "a.db", tmp_path / "rekaman")
    yield s
    s.tutup()


def rapat(simpan, judul, jam, sidik, nama=None):
    r = simpan.buat_rapat(judul, datetime(2026, 11, 1, jam, 0))
    simpan.simpan_segmen(r.id, [Segmen(0.0, 2.0, "sistem", l, "isi") for l in sidik])
    simpan.simpan_sidik(r.id, sidik)
    for label, n in (nama or {}).items():
        simpan.atur_nama(r.id, label, n)
    return r.id


def test_migrasi_membuat_tabel_sidik(simpan):
    assert migrasi.versi(simpan.db) == migrasi.VERSI_TERBARU == 4
    assert simpan.db.execute("SELECT COUNT(*) FROM sidik_pembicara").fetchone() == (0,)


def test_menyarankan_nama_dari_suara_yang_mirip(simpan):
    rapat(simpan, "Lama", 8, {"Pembicara 1": vektor(0), "Pembicara 2": vektor(10)}, {"Pembicara 1": "Budi", "Pembicara 2": "Sari"})
    baru = rapat(simpan, "Baru", 9, {"Pembicara 1": vektor(10, .2), "Pembicara 2": vektor(0, .25), "Pembicara 3": vektor(50)})
    saran = simpan.saran_nama(baru)
    assert saran["Pembicara 1"][0] == "Sari" and saran["Pembicara 2"][0] == "Budi"
    assert 0.9 < saran["Pembicara 1"][1] <= 1.0
    assert "Pembicara 3" not in saran, "suara yang tidak mirip siapa pun tidak disarankan"


def test_tidak_menyarankan_bila_di_bawah_ambang_atau_ragu(simpan):
    rapat(simpan, "Lama", 8, {"Pembicara 1": vektor(0)}, {"Pembicara 1": "Budi"})
    jauh = rapat(simpan, "Jauh", 9, {"Pembicara 1": vektor(0, 1.1)})  # kosinus sekitar 0,45
    assert simpan.saran_nama(jauh) == {}
    # dua nama berhimpitan: terlalu ragu, jadi tidak ada saran
    rapat(simpan, "Lama 2", 10, {"Pembicara 1": vektor(0, .05)}, {"Pembicara 1": "Tono"})
    ragu = rapat(simpan, "Ragu", 11, {"Pembicara 1": vektor(0, .02)})
    assert simpan.saran_nama(ragu) == {}


def test_label_yang_sudah_bernama_tidak_disarankan_dan_koreksi_langsung_berlaku(simpan):
    lama = rapat(simpan, "Lama", 8, {"Pembicara 1": vektor(0)}, {"Pembicara 1": "Budi"})
    baru = rapat(simpan, "Baru", 9, {"Pembicara 1": vektor(0, .1)})
    assert simpan.saran_nama(baru)["Pembicara 1"][0] == "Budi"
    simpan.atur_nama(lama, "Pembicara 1", "Bambang")  # pemakai mengoreksi nama di rapat lama
    assert simpan.saran_nama(baru)["Pembicara 1"][0] == "Bambang", "profil nama dihitung ulang, bukan disimpan beku"
    simpan.atur_nama(baru, "Pembicara 1", "Orang Lain")
    assert simpan.saran_nama(baru) == {}, "label yang sudah dinamai tidak disarankan lagi"


def test_satu_nama_tidak_disarankan_untuk_dua_label_di_rapat_sama(simpan):
    rapat(simpan, "Lama", 8, {"Pembicara 1": vektor(0)}, {"Pembicara 1": "Budi"})
    baru = rapat(simpan, "Baru", 9, {"Pembicara 1": vektor(0, .1), "Pembicara 2": vektor(0, .3)})
    saran = simpan.saran_nama(baru)
    assert list(saran) == ["Pembicara 1"], "hanya yang paling mirip yang dapat nama itu"


def test_rapat_yang_sama_tidak_menjadi_sumber_sarannya_sendiri(simpan):
    rid = rapat(simpan, "Satu", 8, {"Pembicara 1": vektor(0), "Pembicara 2": vektor(0, .1)}, {"Pembicara 1": "Budi"})
    assert simpan.saran_nama(rid) == {}


def test_rapat_tanpa_sidik_atau_sidik_nol_aman(simpan):
    r = simpan.buat_rapat("Tua", datetime(2026, 10, 1, 8, 0))
    assert simpan.saran_nama(r.id) == {}
    baru = rapat(simpan, "Nol", 9, {"Pembicara 1": np.zeros(192)})
    rapat(simpan, "Lama", 8, {"Pembicara 1": vektor(0)}, {"Pembicara 1": "Budi"})
    assert simpan.saran_nama(baru) == {}


def test_pemisah_menyimpan_sidik_rata_rata_tiap_label(simpan, tmp_path, monkeypatch):
    import faster_whisper

    pemisah = PemisahPembicara(model=tmp_path / "ada.onnx")
    (tmp_path / "ada.onnx").write_bytes(b"x")
    monkeypatch.setattr(faster_whisper, "decode_audio", lambda *a, **k: np.zeros(16000 * 20, dtype="float32"))
    arah = {0.0: 0, 4.0: 30}  # tiap kalimat punya arah suara sendiri
    monkeypatch.setattr(pemisah, "sidik_suara", lambda sampel, mulai, selesai: vektor(arah[mulai]))
    segmen = [Segmen(0.0, 3.0, "sistem", "x", "a"), Segmen(4.0, 7.0, "sistem", "x", "b")]
    label = pemisah.label_jalur("apa-saja.wav", segmen, jumlah=2)
    assert len(set(label)) == 2 and set(pemisah.sidik_label) == set(label)
    for v in pemisah.sidik_label.values():
        assert abs(np.linalg.norm(v) - 1.0) < 1e-6


def test_jembatan_menyertakan_saran_di_peserta(tmp_path):
    j = Jembatan(tmp_path / "a.db", tmp_path / "rekaman")
    s = j._buka()
    rapat(s, "Lama", 8, {"Pembicara 1": vektor(0)}, {"Pembicara 1": "Budi"})
    baru = rapat(s, "Baru", 9, {"Pembicara 1": vektor(0, .1)})
    s.tutup()
    p = j.ambil_rapat(baru)["peserta"][0]
    assert p["saran"]["nama"] == "Budi" and p["saran"]["persen"] >= 90
    j.atur_nama(baru, "Pembicara 1", "Budi")
    assert j.ambil_rapat(baru)["peserta"][0]["saran"] is None


def test_pemindahan_menerima_data_lama_versi_3_tanpa_tabel_sidik(tmp_path):
    lama = Penyimpanan(tmp_path / "lama" / "notula.db", tmp_path / "lama" / "rekaman")
    r = lama.buat_rapat("Rapat Tua", datetime(2026, 10, 1, 8, 0))
    lama.simpan_segmen(r.id, [Segmen(0.0, 1.0, "mikrofon", "Pembicara 1", "isi")])
    lama.db.execute("DROP TABLE sidik_pembicara")
    lama.db.execute("PRAGMA user_version = 3")
    lama.db.commit()
    lama.tutup()
    baru = Penyimpanan(tmp_path / "baru" / "notula.db", tmp_path / "baru" / "rekaman")
    baru.tutup()
    assert data_pindah.pindahkan(tmp_path / "lama" / "notula.db", tmp_path / "baru" / "notula.db", tmp_path / "baru" / "rekaman")["baru"] == 1
    c = sqlite3.connect(tmp_path / "baru" / "notula.db")
    assert c.execute("SELECT COUNT(*) FROM segmen").fetchone() == (1,)
    c.close()
