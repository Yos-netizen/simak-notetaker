from notula import pengaturan


def test_bawaan_bila_belum_ada_file(tmp_path):
    hasil = pengaturan.baca(tmp_path / "tidak-ada.json")
    assert hasil == pengaturan.BAWAAN
    assert hasil["model_ai"] == "qwen3.5:4b"


def test_simpan_lalu_baca(tmp_path):
    f = tmp_path / "p.json"
    pengaturan.simpan({"nama_pemilik": "Rangga Saba"}, f)
    pengaturan.simpan({"model_ai": "sealion-e2b"}, f)
    hasil = pengaturan.baca(f)
    assert hasil["nama_pemilik"] == "Rangga Saba" and hasil["model_ai"] == "sealion-e2b"
    assert hasil["template_bawaan"] == "ringkasan-umum"


def test_file_rusak_tetap_bisa_dibuka(tmp_path):
    f = tmp_path / "p.json"
    f.write_text("{ini bukan json", encoding="utf-8")
    assert pengaturan.baca(f) == pengaturan.BAWAAN


def test_nama_pemilik_dipakai_sebagai_label_mikrofon():
    from notula.transkripsi import label_mikrofon

    assert label_mikrofon() == "Pengguna 1"  # bawaan, bukan nama orang tertentu
    pengaturan.simpan({"nama_pemilik": "Bu Dania"})
    assert label_mikrofon() == "Bu Dania"
