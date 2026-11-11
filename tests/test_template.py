from notula.template import ATURAN_UMUM, KODE_BAWAAN, ambil_template, baca_template, daftar_template


def test_lima_template_bawaan_terbaca_dan_ringkasan_umum_pertama():
    daftar = daftar_template()
    assert daftar[0].kode == KODE_BAWAAN
    assert {t.kode for t in daftar} >= {"ringkasan-umum", "notulen", "rapat-proyek", "satu-lawan-satu", "wawancara"}


def test_setiap_template_lengkap_dan_tanpa_em_dash():
    for t in daftar_template():
        assert t.nama and t.deskripsi and t.bagian, t.kode
        for b in t.bagian:
            assert f"## {b}" in t.isi, f"{t.kode}: bagian '{b}' tidak ada di format"
        assert "—" not in t.isi + t.nama + t.deskripsi
        assert not t.isi.lstrip().startswith("---"), "keterangan di atas file tidak boleh ikut ke perintah"


def test_notulen_gabungan_umum_dengan_catatan_kerahasiaan():
    t = ambil_template("notulen")
    assert t.nama == "Notulen"
    assert "Yayasan Karya" not in t.isi, "template untuk umum, ciri YKN cukup di kamus"
    assert "Catatan Kerahasiaan" in t.bagian and "Keputusan" in t.bagian


def test_kode_template_lama_diarahkan_ke_notulen():
    assert ambil_template("notulen-lai").kode == "notulen"
    assert ambil_template("notulen-formal").kode == "notulen"


def test_aturan_umum_selalu_di_depan_dan_membedakan_tugas_dari_keputusan():
    perintah = ambil_template("ringkasan-umum").perintah()
    assert perintah.startswith(ATURAN_UMUM)
    assert "adalah TUGAS, bukan keputusan" in ATURAN_UMUM
    assert "—" not in ATURAN_UMUM


def test_template_buatan_sendiri_tanpa_keterangan(tmp_path):
    f = tmp_path / "rapat-gereja.md"
    f.write_text("Catat rapat majelis.\n\n## Pokok Bahasan\n- ...\n\n## Tindak Lanjut\n- ...\n", encoding="utf-8")
    t = baca_template(f)
    assert t.kode == "rapat-gereja" and t.nama == "Rapat gereja"
    assert t.bagian == ["Pokok Bahasan", "Tindak Lanjut"]


def test_template_tidak_ada():
    assert ambil_template("tidak-ada") is None


# Katalog tipe notulen: kategori, "cocok untuk", dan kecocokan dengan pemeriksa

import re

from notula.template import URUTAN_KATEGORI


def test_setiap_template_bawaan_punya_kategori_dan_contoh_pemakaian():
    for t in daftar_template():
        assert t.kategori in URUTAN_KATEGORI, f"{t.kode}: kategori '{t.kategori}' tidak dikenal"
        assert len(t.cocok_untuk) >= 2 and all(len(c) > 8 for c in t.cocok_untuk), t.kode
        assert "—" not in " ".join(t.cocok_untuk) + t.kategori


def test_katalog_diurutkan_ringkasan_umum_lalu_per_kategori():
    daftar = daftar_template()
    assert daftar[0].kode == KODE_BAWAAN
    urutan = [URUTAN_KATEGORI.index(t.kategori) for t in daftar[1:]]
    assert urutan == sorted(urutan), "setelah Ringkasan umum, tipe dikelompokkan sesuai urutan kategori"
    assert len({t.kode for t in daftar}) == len(daftar) >= 10


def test_template_tanpa_kategori_ditaruh_di_akhir(tmp_path):
    for nama, kat in (("a-punya", "Kerja tim"), ("b-polos", "")):
        (tmp_path / f"{nama}.md").write_text(f"---\nnama: {nama}\nkategori: {kat}\n---\n## Ringkasan\n- x\n", encoding="utf-8")
    daftar = daftar_template(tmp_path)
    assert [t.kode for t in daftar] == ["a-punya", "b-polos"]
    assert daftar[1].cocok_untuk == [] and daftar[1].kategori == ""


def test_cocok_untuk_dipisah_titik_koma(tmp_path):
    f = tmp_path / "x.md"
    f.write_text("---\ncocok_untuk: Rapat A, termasuk yang panjang; Rapat B;  ; Rapat C\n---\n## Bagian\n", encoding="utf-8")
    assert baca_template(f).cocok_untuk == ["Rapat A, termasuk yang panjang", "Rapat B", "Rapat C"]


def test_format_setiap_template_cocok_dengan_pemeriksa():
    """Pemeriksa mewajibkan rujukan [mm:ss] di tiap keputusan bernomor dan tiap butir Tindak Lanjut."""
    for t in daftar_template():
        judul = re.findall(r"^## (.+?)\s*$", t.isi, flags=re.M)
        assert judul == t.bagian or set(t.bagian) <= set(judul), t.kode
        if "Keputusan" in judul:
            bagian = re.search(r"^## Keputusan\s*$(.*?)(?=^## |\Z)", t.isi, flags=re.M | re.S).group(1)
            assert re.search(r"^\d+\.\s+.*\[mm:ss\]", bagian, flags=re.M), f"{t.kode}: contoh keputusan tanpa [mm:ss]"
        if "Tindak Lanjut" in judul:
            bagian = re.search(r"^## Tindak Lanjut\s*$(.*?)(?=^## |\Z)", t.isi, flags=re.M | re.S).group(1)
            assert "[mm:ss]" in bagian and ("PIC" in bagian), f"{t.kode}: Tindak Lanjut perlu PIC dan [mm:ss]"


def test_tipe_baru_menjaga_aturan_angka_dan_komitmen():
    t = ambil_template("mitra-donatur")
    assert "jangan membulatkan" in t.isi and "Tidak ada komitmen yang disebut." in t.isi
    assert "TETAP dicatat" in t.isi and "Kepastian:" in t.isi, "komitmen bersyarat tidak boleh dibuang, hanya diberi label"
    assert ambil_template("rapat-keputusan").bagian[2] == "Keputusan"


def test_saran_template_mencantumkan_semua_tipe_ke_ai():
    import json

    from notula.ringkasan import sarankan_template
    from notula.penyimpanan import Segmen

    dilihat = {}

    class AIPalsu:
        def tanya(self, sistem, isi, **kw):
            dilihat["sistem"] = sistem
            return json.dumps({"kode": "mitra-donatur"})

    kode = sarankan_template(AIPalsu(), [Segmen(0.0, 3.0, "mikrofon", "Pengguna 1", "Selamat siang.")])
    assert kode == "mitra-donatur"
    assert all(t.kode in dilihat["sistem"] for t in daftar_template())
