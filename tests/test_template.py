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
