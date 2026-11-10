"""Salinan notulen lengkap dan pemeriksaan nama dan lembaga sebelum disalin."""

from datetime import datetime

import pytest

from notula import glosarium
from notula.jembatan import Jembatan
from notula.notulen_lengkap import (cari_kandidat, koreksi_valid, markdown_ke_teks, susun_salinan, terapkan_koreksi)
from notula.penyimpanan import Bab, Penyimpanan, Segmen

RINGKASAN = """# Persiapan PRK

## Identitas Rapat
Tanggal: 23 Okt 2026. Peserta: Budi dan Sari.

## Keputusan
- Rapat sepakat mengundang Yayasan Karya Nusantara [00:12] dan Sinot Kupang.
- Panitia memakai Zoom untuk rapat berikutnya.

## Tindak Lanjut
| Tugas | Penanggung jawab |
|---|---|
| Kirim undangan ke Sinot Kupang | Budi |
| Siapkan anggaran | Sari |
"""


def kandidat(teks, **kw):
    return {k["teks"]: k for k in cari_kandidat(teks, **kw)}


def test_mencari_nama_dan_lembaga_serta_melewati_kata_biasa():
    k = kandidat(RINGKASAN)
    assert "Yayasan Karya Nusantara" in k and "Sinot Kupang" in k and k["Sinot Kupang"]["jumlah"] == 2
    for biasa in ("Rapat", "Panitia", "Keputusan", "Tindak", "Tanggal", "Okt", "Tugas"):
        assert biasa not in k, "kata biasa di awal kalimat atau judul bukan nama"
    assert "Zoom" in k, "nama di tengah kalimat tetap diperiksa"
    assert all("cuplikan" in x and x["alasan"] for x in k.values())


def test_yang_sudah_pasti_benar_tidak_ditanyakan_dan_yang_mirip_kamus_didahulukan():
    k = cari_kandidat(RINGKASAN, kenal=["Yayasan Karya Nusantara", "Budi", "Sari"], kamus=["Sinode Kupang", "PRK"])
    teks = [x["teks"] for x in k]
    assert "Yayasan Karya Nusantara" not in teks and "Budi" not in teks
    assert teks[0] == "Sinot Kupang" and k[0]["alasan"] == ["mirip kamus: Sinode Kupang"]


def test_penulisan_berbeda_untuk_hal_yang_sama_ditandai():
    k = kandidat("Kami bertemu Marlina kemarin. Lalu Marlini hadir. Tim kerja bersama Marlina dan Lina.")
    assert any("mirip penulisan lain" in a for a in k["Marlina"]["alasan"] + k["Marlini"]["alasan"])


def test_singkatan_dan_kata_di_awal_kalimat_yang_juga_muncul_di_tengah():
    k = kandidat("GPK mengundang kami. Kami datang ke Kupang. Kupang sangat ramai.")
    assert "GPK" in k and "Kupang" in k and k["Kupang"]["jumlah"] == 2


def test_koreksi_hanya_kata_utuh_dan_tidak_berantai():
    assert terapkan_koreksi("Budi dan Budiman, Sinot Kupang", {"Budi": "Bambang", "Sinot": "Sinode"}) == "Bambang dan Budiman, Sinode Kupang"
    assert terapkan_koreksi("A B", {"A": "B", "B": "C"}) == "B C", "satu putaran, tidak A -> B -> C"
    assert terapkan_koreksi("tetap", {}) == "tetap"
    assert koreksi_valid({"a": "b", "": "x", "x": "", "y": "y", "p": "a|b", 3: "x", "q": "z" * 90}) == {"a": "b"}


def test_markdown_ke_teks_lengkap_tabel_dan_tanda_selesai():
    teks = markdown_ke_teks(RINGKASAN.split("\n", 1)[1], selesai={"kirim undangan ke sinot kupang"})
    assert "*Keputusan*" in teks and "• Rapat sepakat" in teks and "[00:12]" not in teks
    assert "Kirim undangan ke Sinot Kupang | Budi [selesai]" in teks
    assert "Siapkan anggaran | Sari" in teks and "Siapkan anggaran | Sari [selesai]" not in teks
    assert "|---|" not in teks and "---" not in teks


def test_susun_salinan_memuat_semua_bagian():
    teks = susun_salinan("Persiapan PRK", "23 Okt 2026 · 09.30 · 01:30", ["Budi", "Sari"], RINGKASAN,
                         [{"waktu": "00:01", "judul": "Undangan", "ringkas": "30 konfirmasi"}], set(), "[00:01] Budi: halo\n")
    urutan = [teks.index(x) for x in ("*Persiapan PRK*", "Peserta: Budi, Sari", "*Keputusan*", "*Bab rapat*", "• 00:01 Undangan: 30 konfirmasi", "*Transkrip*", "[00:01] Budi: halo")]
    assert urutan == sorted(urutan)
    assert teks.count("Persiapan PRK") == 1, "judul ringkasan tidak dobel"
    assert "Tanpa" not in teks and susun_salinan("J", "k", [], "", [], set(), "").strip() == "*J*\nk"


@pytest.fixture
def siap(tmp_path, monkeypatch):
    monkeypatch.setattr(glosarium, "FILE_GLOSARIUM", tmp_path / "glosarium.txt")
    (tmp_path / "glosarium.txt").write_text("# kamus\nSinode Kupang | | \n", encoding="utf-8")
    j = Jembatan(tmp_path / "a.db", tmp_path / "rekaman")
    s = Penyimpanan(tmp_path / "a.db", tmp_path / "rekaman")
    r = s.buat_rapat("Persiapan PRK", datetime(2026, 10, 23, 9, 30))
    s.selesaikan_rekaman(r.id, 5400.0)
    s.simpan_segmen(r.id, [Segmen(1.0, 5.0, "sistem", "Pembicara 1", "Kita undang Sinot Kupang."),
                           Segmen(6.0, 9.0, "sistem", "Pembicara 2", "Setuju.")])
    s.atur_nama(r.id, "Pembicara 1", "Budi")
    s.simpan_ringkasan(r.id, "notulen", RINGKASAN, "qwen")
    s.simpan_bab(r.id, [Bab(1.0, "Undangan Sinot", "Daftar undangan")])
    s.tandai_tugas(r.id, "Siapkan anggaran")
    s.tutup()
    return j, r.id


def test_jembatan_periksa_nama_memakai_kamus_dan_nama_peserta(siap):
    j, rid = siap
    k = {x["teks"]: x for x in j.periksa_nama(rid, "notulen")["kandidat"]}
    assert k["Sinot Kupang"]["alasan"] == ["mirip kamus: Sinode Kupang"] and "Budi" not in k


def test_salin_lengkap_tanpa_menyimpan_tidak_mengubah_data(siap):
    j, rid = siap
    h = j.salin_lengkap(rid, "notulen", {"Sinot": "Sinode"}, True, False)
    assert "Sinode Kupang" in h["teks"] and "Sinot" not in h["teks"] and h["dikoreksi"] == 1
    assert "Peserta: Budi, Pembicara 2" in h["teks"] and "[00:01] Budi: Kita undang Sinode Kupang." in h["teks"]
    assert "*Bab rapat*" in h["teks"] and "Undangan Sinode: Daftar undangan" in h["teks"]
    assert "Siapkan anggaran | Sari [selesai]" in h["teks"]
    assert "Sinot" in j.ambil_ringkasan(rid, "notulen")["isi"], "belum disimpan: ringkasan tetap"
    assert "Sinot" in j.teks_transkrip(rid)


def test_salin_lengkap_tanpa_transkrip_dan_menyimpan_koreksi_ke_rapat_dan_kamus(siap, tmp_path):
    j, rid = siap
    h = j.salin_lengkap(rid, "notulen", {"Sinot Kupang": "Sinode Kupang"}, False, True)
    assert "*Transkrip*" not in h["teks"] and "Sinode Kupang" in h["teks"]
    assert "Sinot" not in j.ambil_ringkasan(rid, "notulen")["isi"] and "Sinot" not in j.teks_transkrip(rid)
    assert j.ambil_rapat(rid)["bab"][0]["judul"] == "Undangan Sinot", "hanya kata yang cocok persis yang diganti"
    kamus = (tmp_path / "glosarium.txt").read_text(encoding="utf-8")
    assert "Sinode Kupang |  | Sinot Kupang" in kamus or "Sinode Kupang | | Sinot Kupang" in kamus
    assert j.periksa_nama(rid, "notulen")["kandidat"] == [] or all("Sinot Kupang" != x["teks"] for x in j.periksa_nama(rid, "notulen")["kandidat"])


def test_salin_lengkap_menolak_koreksi_aneh_dan_tahan_tanpa_ringkasan(siap, tmp_path):
    j, rid = siap
    h = j.salin_lengkap(rid, "notulen", {"Sinot": "a|b", "": "x", "Zoom": "Z" * 200}, False, True)
    assert h["dikoreksi"] == 0 and "Sinot" in h["teks"]
    s = Penyimpanan(tmp_path / "a.db", tmp_path / "rekaman")
    kosong = s.buat_rapat("Kosong", datetime(2026, 10, 24, 9, 0)).id
    s.tutup()
    assert j.periksa_nama(kosong, "notulen")["kandidat"] == []
    assert j.salin_lengkap(kosong, "notulen")["teks"].startswith("*Kosong*")


def test_daftar_nama_umum_dimuat_dengan_tambahan_pengguna(tmp_path, monkeypatch):
    from notula import lokasi
    from notula.notulen_lengkap import muat_nama_umum

    monkeypatch.setattr(lokasi, "KONFIGURASI", tmp_path)
    (tmp_path / "nama-tambahan.txt").write_text("# nama tambahan\nDania\nWibowo\n", encoding="utf-8")
    nama = muat_nama_umum()
    assert {"Budi", "Yohanes", "Siregar", "Dania"} <= nama and len(nama) > 400


def test_nama_umum_yang_konsisten_tidak_ditanyakan_tetapi_penulisan_ganda_ditandai():
    umum = {"Budi", "Marlini", "Marlina"}
    assert kandidat("Kami bertemu Budi kemarin. Lalu Budi hadir.", nama_umum=umum) == {}
    k = kandidat("Kami bertemu Marlina kemarin. Lalu Marlini hadir.", nama_umum=umum)
    assert set(k) == {"Marlina", "Marlini"} and any("mirip penulisan lain" in a for a in k["Marlina"]["alasan"])


def test_nama_yang_tidak_ada_di_daftar_tetapi_mirip_diberi_saran_bukan_diganti():
    umum = {"Marlini", "Rumengan", "Kusuma"}
    k = kandidat("Kami dihubungi Marlinie Rumengan kemarin dan Kusuma ikut.", nama_umum=umum)
    assert k["Marlinie Rumengan"]["saran"] == ["Marlini Rumengan"]
    assert "Kusuma" not in k, "nama yang ada di daftar tidak ditanyakan"
    asing = kandidat("Kami memakai Zoom hari ini dan Kupang ramai.", nama_umum=umum)
    assert asing["Zoom"]["saran"] == [] and asing["Kupang"]["saran"] == [], "bukan nama orang: tidak ada saran"


def test_tanpa_daftar_nama_perilaku_lama_tetap():
    k = kandidat("Kami bertemu Marlina kemarin dan Zoom dipakai.")
    assert "Marlina" in k and k["Marlina"]["saran"] == []
