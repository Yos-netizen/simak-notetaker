"""Tes Tahap 5h: cari di semua transkrip, halaman Pengaturan, kamus istilah, sisa disk."""

from datetime import datetime

import pytest

from notula import glosarium, pengaturan
from notula.jembatan import Jembatan, cuplikan
from notula.penyimpanan import Penyimpanan, Segmen


class AIPalsu:
    model = "qwen3.5:4b"

    def model_terpasang(self):
        return ["qwen3.5:4b", "gemma:2b"]


@pytest.fixture
def jembatan(tmp_path, monkeypatch):
    kamus = tmp_path / "glosarium.txt"
    kamus.write_text("# Kamus uji\nPRK | Pekan Raya Komunitas | pe er ka\nDania | |\n", encoding="utf-8")
    monkeypatch.setattr(glosarium, "FILE_GLOSARIUM", kamus)
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    a = simpan.buat_rapat("Persiapan PRK", datetime(2026, 10, 23, 9, 30))
    simpan.simpan_segmen(a.id, [
        Segmen(5.0, 9.0, "mikrofon", "Pengguna 1", "Selamat pagi semua."),
        Segmen(34.0, 40.0, "sistem", "Pembicara 1", "Undangan PRK sudah dikirim ke sinode."),
        Segmen(61.0, 66.0, "sistem", "Pembicara 1", "Konsumsi untuk prk ditunda."),
    ])
    b = simpan.buat_rapat("Rapat 50% anggaran", datetime(2026, 10, 24, 9, 0))
    simpan.simpan_segmen(b.id, [Segmen(3.0, 6.0, "sistem", "Pembicara 1", "Anggaran naik 50% tahun ini.")])
    simpan.tutup()
    j = Jembatan(db, folder, buat_ai=AIPalsu)
    j.a, j.b, j.kamus = a.id, b.id, kamus
    return j


def test_cari_di_transkrip_tanpa_peduli_huruf_besar(jembatan):
    hasil = jembatan.cari("  prk ")
    assert hasil == [{"rapat_id": jembatan.a, "jumlah": 2, "waktu": "00:34",
                      "cuplikan": "Undangan PRK sudah dikirim ke sinode."}]
    assert jembatan.cari("x") == [] and jembatan.cari("tidak ada") == []
    # Tanda % dan _ dicari sebagai huruf biasa, bukan pola
    assert [h["rapat_id"] for h in jembatan.cari("50%")] == [jembatan.b]
    assert jembatan.cari("__") == [] and jembatan.cari("%%") == [], "bukan pola 'semua kalimat'"


def test_cuplikan_memotong_kalimat_panjang():
    teks = "awal " * 30 + "Dania kirim data" + " akhir" * 30
    c = cuplikan(teks, "dania")
    assert c.startswith("…") and c.endswith("…") and "Dania kirim data" in c and len(c) < 160


def test_pengaturan_terbaca_dan_tersimpan(jembatan):
    p = jembatan.ambil_pengaturan()
    assert p["nilai"]["nama_pemilik"] == "Pengguna 1" and p["nilai"]["proses_otomatis"] is True
    assert p["pilihan"]["model_ai"] == ["qwen3.5:4b", "gemma:2b"]
    assert "ringkasan-umum" in [t["kode"] for t in p["pilihan"]["template_bawaan"]]
    assert p["kamus"][0] == {"benar": "PRK", "arti": "Pekan Raya Komunitas", "salah": "pe er ka"}
    assert p["disk"]["gb"] > 0
    h = jembatan.simpan_pengaturan({"nama_pemilik": "  Rangga  ", "jendela_mini": 0, "sambutan_selesai": False, "asing": 1})
    assert h["ok"] and h["nilai"]["nama_pemilik"] == "Rangga" and h["nilai"]["jendela_mini"] is False
    tersimpan = pengaturan.baca()
    assert "asing" not in tersimpan and tersimpan["sambutan_selesai"] is False
    assert jembatan.simpan_pengaturan({"nama_pemilik": " "})["ok"] is False
    assert pengaturan.baca()["nama_pemilik"] == "Rangga"


def test_kamus_tambah_ubah_hapus_tanpa_merusak_baris_lain(jembatan):
    assert jembatan.simpan_istilah("", "x")["ok"] is False
    assert "sudah ada" in jembatan.simpan_istilah("prk")["pesan"]
    h = jembatan.simpan_istilah("Sinode Kupang", "GPDN", "sinode kupan, sinot kupang")
    assert h["kamus"][-1] == {"benar": "Sinode Kupang", "arti": "GPDN", "salah": "sinode kupan, sinot kupang"}
    h = jembatan.simpan_istilah("Dania Lanakaja", "staf DPK", "", lama="Dania")
    assert [i["benar"] for i in h["kamus"]] == ["PRK", "Dania Lanakaja", "Sinode Kupang"]
    h = jembatan.hapus_istilah("PRK")
    assert [i["benar"] for i in h["kamus"]] == ["Dania Lanakaja", "Sinode Kupang"]
    teks = jembatan.kamus.read_text(encoding="utf-8")
    assert teks.startswith("# Kamus uji\n"), "komentar tetap ada"
    assert glosarium.hapus_istilah("Tidak Ada") is False


def test_skala_tampilan_tersimpan_dan_dibatasi(jembatan):
    assert jembatan.info_aplikasi()["skala"] == 1.0
    assert jembatan.simpan_pengaturan({"skala_tampilan": 1.25})["nilai"]["skala_tampilan"] == 1.25
    assert jembatan.info_aplikasi()["skala"] == 1.25
    assert jembatan.simpan_pengaturan({"skala_tampilan": 9})["nilai"]["skala_tampilan"] == 1.5
    assert jembatan.simpan_pengaturan({"skala_tampilan": "besar"})["ok"] is False


def test_tema_terang_gelap_atau_ikut_windows(jembatan):
    assert jembatan.info_aplikasi()["tema"] == "ikut"
    assert jembatan.simpan_pengaturan({"tema": "gelap"})["nilai"]["tema"] == "gelap"
    assert jembatan.info_aplikasi()["tema"] == "gelap"
    assert jembatan.simpan_pengaturan({"tema": "ungu"})["ok"] is False
    assert pengaturan.baca()["tema"] == "gelap"


def test_info_rekam_membawa_sisa_disk(jembatan):
    d = jembatan.info_rekam()["disk"]
    assert set(d) == {"gb", "jam_rekam", "kurang"} and isinstance(d["kurang"], bool)


# Penyimpanan: rincian dan pembersihan

@pytest.fixture
def jembatan_bersih(tmp_path, monkeypatch):
    """Jembatan dengan folder Temp tiruan dan pembuang tiruan (Recycle Bin asli tidak tersentuh)."""
    import shutil
    from datetime import timedelta

    from notula import jembatan as modul

    temp = tmp_path / "temp"
    (temp / "simak-uji-ringkasan-abc").mkdir(parents=True)
    (temp / "simak-uji-ringkasan-abc" / "notula.db").write_bytes(b"x" * 2_000_000)
    (temp / "aplikasi-lain").mkdir()
    monkeypatch.setattr(modul, "FOLDER_SEMENTARA", str(temp))
    db, folder = tmp_path / "data" / "notula.db", tmp_path / "data" / "rekaman"
    cadangan = tmp_path / "data" / "cadangan"
    cadangan.mkdir(parents=True)
    for i in range(5):
        p = cadangan / f"notula-v{i}.db"
        p.write_bytes(b"c" * 1000)
        import os
        os.utime(p, (1_700_000_000 + i, 1_700_000_000 + i))
    simpan = Penyimpanan(db, folder)
    lama = simpan.buat_rapat("Rapat lama", datetime.now() - timedelta(days=100))
    baru = simpan.buat_rapat("Rapat baru", datetime.now() - timedelta(days=2))
    tanpa = simpan.buat_rapat("Belum ditranskrip", datetime.now() - timedelta(days=200))
    for r in (lama, baru, tanpa):
        (r.folder / "mikrofon.wav").write_bytes(b"a" * 1_000_000)
    for r in (lama, baru):
        simpan.simpan_segmen(r.id, [Segmen(1.0, 2.0, "mikrofon", "Pengguna 1", "Halo.")])
    simpan.tutup()
    dibuang = []

    def buang(p):
        dibuang.append(p.name)
        shutil.rmtree(p) if p.is_dir() else p.unlink()

    j = Jembatan(db, folder, buat_ai=AIPalsu, buang_berkas=buang)
    j.dibuang, j.temp, j.cadangan, j.lama, j.baru, j.tanpa = dibuang, temp, cadangan, lama, baru, tanpa
    return j


def test_rincian_penyimpanan(jembatan_bersih):
    r = jembatan_bersih.rincian_penyimpanan()
    assert len(r["audio"]) == 3 and r["audio_mb"] == 3.0
    assert r["cadangan"] == {"jumlah": 5, "mb": 0.0, "lebih": 2}
    assert r["sementara"] == {"jumlah": 1, "mb": 2.0}


def test_bersihkan_sementara_dan_cadangan_lama_saja(jembatan_bersih):
    j = jembatan_bersih
    h = j.bersihkan_sementara()
    assert h["ok"] and h["dibuang"] == 3 and h["dibuang_mb"] == 2.0
    assert sorted(j.dibuang) == ["notula-v0.db", "notula-v1.db", "simak-uji-ringkasan-abc"], "3 cadangan terbaru tetap"
    assert (j.temp / "aplikasi-lain").exists(), "folder aplikasi lain tidak disentuh"
    assert h["penyimpanan"]["sementara"]["jumlah"] == 0 and h["penyimpanan"]["cadangan"]["jumlah"] == 3


def test_hapus_audio_lama_hanya_yang_sudah_ditranskrip(jembatan_bersih):
    j = jembatan_bersih
    coba = j.hapus_audio_lama(30)
    assert (coba["jumlah"], coba["mb"]) == (1, 1.0) and j.dibuang == [], "coba saja: belum ada yang dibuang"
    assert j.hapus_audio_lama(0)["jumlah"] == 2, "rapat tanpa transkrip tidak pernah ikut"
    h = j.hapus_audio_lama(30, coba=False)
    assert h["ok"] and j.dibuang == ["mikrofon.wav"]
    assert not any(j.lama.folder.glob("*.wav")) and any(j.baru.folder.glob("*.wav")) and any(j.tanpa.folder.glob("*.wav"))
    assert j.ambil_rapat(j.lama.id)["ada_transkrip"] is True
    assert j.hapus_audio_lama("x")["ok"] is False


def test_mode_cepat_bawaan_mati_dan_bisa_diubah(jembatan):
    assert jembatan.ambil_pengaturan()["nilai"]["mode_cepat"] is False
    assert jembatan.simpan_pengaturan({"mode_cepat": 1})["nilai"]["mode_cepat"] is True


def test_pengaturan_tampilan_bawaan_valid_dan_tolak_nilai_asing(jembatan):
    t = jembatan.info_aplikasi()["tampilan"]
    assert t == {"ukuran_huruf": "normal", "kepadatan": "nyaman", "warna_aksen": "oranye", "lebar_transkrip": "normal",
                 "gaya": "bersih", "kurangi_efek": False}
    h = jembatan.simpan_pengaturan({"warna_aksen": "biru", "gaya": "gradien", "ukuran_huruf": "besar", "kepadatan": "ringkas",
                                    "lebar_transkrip": "lebar", "kurangi_efek": 1})
    assert h["ok"] and jembatan.info_aplikasi()["tampilan"] == {
        "ukuran_huruf": "besar", "kepadatan": "ringkas", "warna_aksen": "biru", "lebar_transkrip": "lebar",
        "gaya": "gradien", "kurangi_efek": True}
    for kunci, nilai in (("warna_aksen", "ungu"), ("gaya", "neon"), ("ukuran_huruf", "raksasa"), ("kepadatan", "padat")):
        assert jembatan.simpan_pengaturan({kunci: nilai})["ok"] is False


def test_nilai_tampilan_rusak_di_berkas_kembali_ke_bawaan(jembatan):
    from notula import pengaturan
    pengaturan.simpan({"warna_aksen": "<script>", "gaya": 5, "ukuran_huruf": None})
    t = jembatan.info_aplikasi()["tampilan"]
    assert (t["warna_aksen"], t["gaya"], t["ukuran_huruf"]) == ("oranye", "bersih", "normal")


def test_kamus_lama_digabung_tanpa_menimpa_yang_sudah_ada(tmp_path):
    from notula import glosarium

    lama, baru = tmp_path / "lama.txt", tmp_path / "baru.txt"
    lama.write_text("# kamus lama\nPRK | Pekan Raya | pe er ka\nSinode Kupang | | Sinot Kupang\n", encoding="utf-8")
    baru.write_text("# kamus baru\nPRK | arti saya | bede\n", encoding="utf-8")
    assert glosarium.gabung_dari(lama, baru) == 1
    isi = baru.read_text(encoding="utf-8")
    assert "PRK | arti saya | bede" in isi and "Pekan Raya" not in isi, "yang sudah ada tidak diubah"
    assert "Sinode Kupang |  | Sinot Kupang" in isi
    assert (tmp_path / "baru.txt.bak").read_text(encoding="utf-8").startswith("# kamus baru"), "cadangan dibuat"
    assert glosarium.gabung_dari(lama, baru) == 0
