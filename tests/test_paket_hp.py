"""Paket `.simak` dari Simak Android: pembacaan yang tidak mempercayai isi paket, dan impor ke rapat."""

import json
import math
import struct
import tempfile
import wave
import zipfile
from datetime import datetime

import pytest

from notula import paket_hp
from notula.jembatan import Jembatan
from notula.paket_hp import PaketTidakValid, baca_paket, salin_audio
from notula.penyimpanan import Penyimpanan


def wav_sunyi(path, detik=2.0, laju=16000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(laju)
        w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(i / 20))) for i in range(int(detik * laju))))
    return path


def rapat_json(**ubah):
    data = {
        "format": "simak-paket", "versi": 1, "uid": "0b7e4a52-6c1d-4c7e-9f33-5b2e8a1d9c40",
        "judul": "Rapat panitia contoh", "mulai": "2026-12-13T09:30:00", "durasi_detik": 2.0,
        "jenis": "tatap_muka", "rahasia": False, "perangkat": "Android",
        "momen": [{"detik": 0.5, "jenis": "tanda"}, {"detik": 1.0, "jenis": "catatan", "teks": "Anggaran  naik\n10%"}],
        "audio": {"berkas": "audio.wav", "tipe": "audio/wav"},
    }
    data.update(ubah)
    return data


def buat_paket(tmp_path, data=None, audio=True, nama="paket.simak", mentah=None):
    path = tmp_path / nama
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("rapat.json", mentah if mentah is not None else json.dumps(data if data is not None else rapat_json()))
        if audio:
            wav = wav_sunyi(tmp_path / "asal.wav")
            z.write(wav, "audio.wav")
    return path


def test_paket_yang_benar_dibaca_lengkap(tmp_path):
    p = baca_paket(buat_paket(tmp_path))
    assert (p.judul, p.jenis, p.rahasia, p.audio_nama) == ("Rapat panitia contoh", "tatap_muka", False, "audio.wav")
    assert p.mulai == datetime(2026, 12, 13, 9, 30) and p.durasi_detik == 2.0
    assert [(m.detik, m.jenis, m.teks) for m in p.momen] == [(0.5, "tanda", ""), (1.0, "catatan", "Anggaran naik 10%")]


def test_waktu_dengan_zona_diubah_ke_waktu_lokal_komputer(tmp_path):
    p = baca_paket(buat_paket(tmp_path, rapat_json(mulai="2026-12-13T09:30:00+07:00")))
    assert p.mulai == datetime.fromisoformat("2026-12-13T09:30:00+07:00").astimezone().replace(tzinfo=None)


@pytest.mark.parametrize("ubah,potongan", [
    ({"format": "lain"}, "bukan paket"),
    ({"versi": 2}, "lebih baru"),
    ({"versi": True}, "Versi paket"),
    ({"versi": 0}, "Versi paket"),
    ({"jenis": "rahasia-besar"}, "Jenis rapat"),
    ({"mulai": "kemarin"}, "Waktu mulai"),
    ({"durasi_detik": -1}, "durasi"),
    ({"durasi_detik": "dua"}, "durasi"),
    ({"uid": "../../x"}, "Id paket"),
    ({"audio": {"berkas": "../audio.wav"}}, "tidak aman"),
    ({"audio": {"berkas": "a/b.wav"}}, "tidak aman"),
    ({"audio": {"berkas": "C:\\audio.wav"}}, "tidak aman"),
    ({"audio": {"berkas": "audio.exe"}}, "tidak aman"),
    ({"audio": {"berkas": "tidak-ada.wav"}}, "tidak ada"),
    ({"audio": "audio.wav"}, "tidak aman"),
    ({"momen": [{"detik": 1, "jenis": "perintah"}]}, "jenis yang tidak dikenal"),
    ({"momen": ["a"]}, "rusak"),
    ({"momen": [{"detik": -3, "jenis": "tanda"}]}, "waktu momen"),
    ({"momen": [{"detik": 1, "jenis": "tanda"}] * (paket_hp.BATAS_MOMEN + 1)}, "terlalu panjang"),
])
def test_paket_yang_tidak_wajar_ditolak_dengan_pesan_jelas(tmp_path, ubah, potongan):
    with pytest.raises(PaketTidakValid) as galat:
        baca_paket(buat_paket(tmp_path, rapat_json(**ubah)))
    assert potongan in str(galat.value)


def test_bukan_zip_tanpa_rapat_json_dan_json_rusak_ditolak(tmp_path):
    bukan = tmp_path / "x.simak"
    bukan.write_bytes(b"bukan zip")
    with pytest.raises(PaketTidakValid, match="utuh"):
        baca_paket(bukan)
    kosong = tmp_path / "kosong.simak"
    with zipfile.ZipFile(kosong, "w") as z:
        z.writestr("lain.txt", "x")
    with pytest.raises(PaketTidakValid, match="rapat.json tidak ada"):
        baca_paket(kosong)
    with pytest.raises(PaketTidakValid, match="rusak"):
        baca_paket(buat_paket(tmp_path, mentah="{tidak json", nama="rusak.simak"))
    with pytest.raises(PaketTidakValid, match="tidak masuk akal"):
        baca_paket(buat_paket(tmp_path, mentah=json.dumps(rapat_json()).replace('"durasi_detik": 2.0', '"durasi_detik": NaN'),
                              nama="nan.simak"))
    with pytest.raises(PaketTidakValid, match="tidak ditemukan"):
        baca_paket(tmp_path / "tidak-ada.simak")


def test_audio_kosong_dan_catatan_kosong(tmp_path):
    path = tmp_path / "kosong.simak"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("rapat.json", json.dumps(rapat_json()))
        z.writestr("audio.wav", b"")
    with pytest.raises(PaketTidakValid, match="kosong"):
        baca_paket(path)
    p = baca_paket(buat_paket(tmp_path, rapat_json(momen=[{"detik": 1, "jenis": "catatan", "teks": "   "}])))
    assert p.momen == []


def test_judul_dan_teks_dipotong_dan_dirapikan(tmp_path):
    p = baca_paket(buat_paket(tmp_path, rapat_json(
        judul="  A  " + "x" * 500, momen=[{"detik": 1, "jenis": "catatan", "teks": "y" * 900}])))
    assert len(p.judul) == paket_hp.BATAS_JUDUL and p.judul.startswith("A x")
    assert len(p.momen[0].teks) == paket_hp.BATAS_TEKS_MOMEN


def test_salin_audio_membatasi_ukuran_yang_terbaca(tmp_path, monkeypatch):
    path = buat_paket(tmp_path)
    p = baca_paket(path)
    ok = salin_audio(path, p, tmp_path / "s1")
    assert ok.read_bytes()[:4] == b"RIFF"
    monkeypatch.setattr(paket_hp, "BATAS_AUDIO", 1000)
    with pytest.raises(PaketTidakValid, match="terlalu besar"):
        salin_audio(path, p, tmp_path / "s2")
    assert not (tmp_path / "s2" / "audio.wav").exists()


class AntreanPalsu:
    def __init__(self):
        self.tambah_dipanggil = []

    def tambah(self, rapat_id, jenis="", **kw):
        self.tambah_dipanggil.append((rapat_id, jenis))


@pytest.fixture
def jembatan(tmp_path):
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    Penyimpanan(db, folder).tutup()
    j = Jembatan(db, folder, antrean=AntreanPalsu())
    j.folder_uji = folder
    return j


def rapat_pertama(jembatan):
    daftar = jembatan.daftar_rapat()
    assert len(daftar) == 1
    return jembatan.ambil_rapat(daftar[0]["id"])


def test_impor_paket_membuat_rapat_tatap_muka_dengan_momen_dan_antre(jembatan, tmp_path):
    h = jembatan.impor_file(buat_paket(tmp_path, rapat_json(rahasia=True)))
    assert h["ok"] and h["diproses"] and h["momen"] == 2 and h["rahasia"] is True
    r = rapat_pertama(jembatan)
    assert (r["judul"], r["jenis"], r["rahasia"], r["asal"]) == ("Rapat panitia contoh", "tatap_muka", True, "impor")
    simpan = jembatan._buka()
    try:
        rapat = simpan.ambil_rapat(h["rapat_id"])
        momen = [(m.detik, m.jenis, m.teks) for m in simpan.ambil_momen(rapat.id)]
    finally:
        simpan.tutup()
    assert (rapat.folder / "mikrofon.wav").exists() and not (rapat.folder / "sistem.wav").exists()
    assert momen == [(0.5, "tanda", ""), (1.0, "catatan", "Anggaran naik 10%")]
    assert jembatan._antrean.tambah_dipanggil == [(h["rapat_id"], "tatap_muka")]


def test_jenis_online_disimpan_sebagai_jalur_sistem_dan_momen_tidak_melewati_durasi(jembatan, tmp_path):
    data = rapat_json(jenis="online", momen=[{"detik": 9999, "jenis": "tanda"}])
    h = jembatan.impor_paket(buat_paket(tmp_path, data))
    assert h["ok"]
    simpan = jembatan._buka()
    try:
        rapat = simpan.ambil_rapat(h["rapat_id"])
        momen = simpan.ambil_momen(rapat.id)
    finally:
        simpan.tutup()
    assert (rapat.folder / "sistem.wav").exists() and not (rapat.folder / "mikrofon.wav").exists()
    assert momen[0].detik <= 2.1 and jembatan._antrean.tambah_dipanggil[-1][1] == "online"


def test_jenis_campuran_atau_kosong_dari_satu_jalur_dianggap_tatap_muka(jembatan, tmp_path):
    for jenis, ubah in (("campuran", "a"), ("", "b")):
        h = jembatan.impor_paket(buat_paket(tmp_path, rapat_json(jenis=jenis, judul="Rapat " + ubah), nama=f"{ubah}.simak"))
        assert h["ok"]
    assert [j for _, j in jembatan._antrean.tambah_dipanggil] == ["tatap_muka", "tatap_muka"]


def test_paket_yang_sama_tidak_diimpor_dua_kali(jembatan, tmp_path):
    paket = buat_paket(tmp_path)
    assert jembatan.impor_paket(paket)["ok"]
    ulang = jembatan.impor_paket(paket)
    assert ulang["ok"] is False and "sudah pernah diimpor" in ulang["pesan"]
    assert len(jembatan.daftar_rapat()) == 1


def test_paket_rusak_tidak_meninggalkan_rapat_atau_folder_sementara(jembatan, tmp_path, monkeypatch):
    sementara = tmp_path / "sementara"
    sementara.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(sementara))
    path = tmp_path / "rusak.simak"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("rapat.json", json.dumps(rapat_json()))
        z.writestr("audio.wav", b"ini bukan suara sungguhan" * 10)
    h = jembatan.impor_paket(path)
    assert h["ok"] is False and h["pesan"]
    assert jembatan.daftar_rapat() == []
    assert list(sementara.iterdir()) == []
    assert not any(jembatan.folder_uji.iterdir())


def test_paket_tidak_valid_dikembalikan_sebagai_pesan_bukan_galat(jembatan, tmp_path):
    h = jembatan.impor_file(buat_paket(tmp_path, rapat_json(versi=9)))
    assert h["ok"] is False and "lebih baru" in h["pesan"]


def test_impor_tanpa_antrean_tetap_berhasil(tmp_path):
    db, folder = tmp_path / "u.db", tmp_path / "r"
    Penyimpanan(db, folder).tutup()
    j = Jembatan(db, folder)
    h = j.impor_paket(buat_paket(tmp_path))
    assert h["ok"] and h["diproses"] is False


def test_contoh_kontrak_bersama_android_terbaca(tmp_path):
    """kontrak/contoh/rapat.json juga dibandingkan dengan keluaran Android di PaketSimakTest.kt."""
    akar = __import__("pathlib").Path(__file__).resolve().parent.parent
    path = tmp_path / "contoh.simak"
    with zipfile.ZipFile(path, "w") as z:
        z.write(akar / "kontrak" / "contoh" / "rapat.json", "rapat.json")
        z.writestr("audio.ogg", b"OggS" + b"\0" * 64)
    p = baca_paket(path)
    assert (p.judul, p.jenis, p.rahasia, p.audio_nama, p.perangkat) == ("Rapat panitia contoh", "tatap_muka", False, "audio.ogg", "Android")
    assert p.durasi_detik == 125.0
    assert [(m.detik, m.jenis, m.teks) for m in p.momen] == [(12.5, "tanda", ""), (47.0, "catatan", "Anggaran naik 10 persen")]
    assert p.mulai == datetime.fromisoformat("2026-12-13T09:30:00+07:00").astimezone().replace(tzinfo=None)


# Hasil uji coba merusak (verify, 25-12-2026): setiap kasus di bawah dulu menimbulkan galat atau salah tolak.

def test_emoji_terpotong_dan_karakter_kontrol_dibersihkan(tmp_path):
    data = rapat_json(judul="Rapat \ud83d akhir\x00\x07", momen=[{"detik": 1, "jenis": "catatan", "teks": "halo \ude00 ok\x01"}])
    p = baca_paket(buat_paket(tmp_path, data))
    assert p.judul == "Rapat ? akhir" and p.momen[0].teks == "halo ? ok"


def test_impor_dengan_emoji_terpotong_berhasil_dan_tersimpan(jembatan, tmp_path):
    data = rapat_json(judul="Rapat \ud83d", momen=[{"detik": 1, "jenis": "catatan", "teks": "x \ud83d y"}])
    assert jembatan.impor_paket(buat_paket(tmp_path, data))["ok"]
    assert len(jembatan.daftar_rapat()) == 1


def test_json_bersarang_sangat_dalam_ditolak_dengan_pesan(tmp_path):
    with pytest.raises(PaketTidakValid, match="rusak"):
        baca_paket(buat_paket(tmp_path, mentah="[" * 400_000))


def test_json_berawalan_bom_diterima(tmp_path):
    assert baca_paket(buat_paket(tmp_path, mentah="\ufeff" + json.dumps(rapat_json()))).judul == "Rapat panitia contoh"


@pytest.mark.parametrize("mulai", ["9999-12-31T23:59:59-12:00", "0001-01-01T00:00:00+14:00", "1500-01-01T00:00:00", "2500-01-01T00:00:00"])
def test_tanggal_ekstrem_ditolak_dengan_pesan_bukan_galat(tmp_path, mulai):
    with pytest.raises(PaketTidakValid, match="Waktu mulai"):
        baca_paket(buat_paket(tmp_path, rapat_json(mulai=mulai)))


def test_paket_sah_terbesar_menurut_kontrak_diterima(tmp_path):
    momen = [{"detik": i / 10, "jenis": "catatan", "teks": "a" * paket_hp.BATAS_TEKS_MOMEN} for i in range(paket_hp.BATAS_MOMEN)]
    assert len(baca_paket(buat_paket(tmp_path, rapat_json(momen=momen))).momen) == paket_hp.BATAS_MOMEN


def test_dua_rekaman_berbeda_sejudul_semenit_sama_boleh_masuk_tapi_rekaman_sama_tidak(jembatan, tmp_path):
    a = buat_paket(tmp_path, rapat_json(durasi_detik=2.0), nama="a.simak")
    b = buat_paket(tmp_path, rapat_json(durasi_detik=900.0), nama="b.simak")
    assert jembatan.impor_paket(a)["ok"]
    assert jembatan.impor_paket(b)["ok"], "rekaman berbeda tidak boleh dianggap duplikat"
    assert jembatan.impor_paket(a)["ok"] is False
    assert len(jembatan.daftar_rapat()) == 2


def test_impor_yang_gagal_di_tengah_jalan_membuang_rapat_setengah_jadi(jembatan, tmp_path, monkeypatch):
    def rusak(self, *a, **kw):
        raise OSError("disk penuh")

    monkeypatch.setattr(Penyimpanan, "tambah_momen", rusak)
    paket = buat_paket(tmp_path)
    h = jembatan.impor_paket(paket)
    assert h["ok"] is False and "dibuang" in h["pesan"] and "paketnya tidak diubah" in h["pesan"]
    assert jembatan.daftar_rapat() == []
    assert not any(jembatan.folder_uji.iterdir())
    assert paket.is_file()
    monkeypatch.undo()
    assert jembatan.impor_paket(paket)["ok"], "setelah masalahnya hilang, paket yang sama bisa diimpor lagi"
