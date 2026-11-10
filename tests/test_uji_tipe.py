"""Tes data skenario fiktif dan penilai jebakan untuk uji/uji_tipe_notulen.py (tanpa AI sungguhan)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "uji"))

import uji_tipe_notulen as uji  # noqa: E402
from skenario_fiktif import SKENARIO  # noqa: E402

from notula.template import ambil_template, daftar_template  # noqa: E402

PENGENAL_ASLI = ("Hendro", "PRK", "Sinode", "Kupang", "Fathom")


def test_setiap_skenario_konsisten_dengan_template():
    kode_ada = {t.kode for t in daftar_template()}
    for kode, s in SKENARIO.items():
        assert kode in kode_ada and s["saran"] in kode_ada, kode
        bagian = ambil_template(kode).bagian
        for judul, kata in s["harus_ada"] + s["tidak_boleh"]:
            assert judul in bagian and kata, f"{kode}: bagian '{judul}' tidak ada di template"
        waktu = [d for d, _, _ in s["kalimat"]]
        assert waktu == sorted(waktu) and len(set(waktu)) == len(waktu) and len(waktu) >= 8, kode
        assert all(t.strip() for _, _, t in s["kalimat"])


def test_skenario_fiktif_tanpa_em_dash_dan_pengenal_asli():
    teks = json.dumps(SKENARIO, ensure_ascii=False)
    assert "—" not in teks
    assert not [p for p in PENGENAL_ASLI if p in teks]


def test_penilai_jebakan_menangkap_keputusan_dikarang_dan_komitmen_salah():
    s = SKENARIO["mitra-donatur"]
    baik = ("## Komitmen yang Disebut\n- Ibu Sinta berjanji mendukung seratus dua puluh lima juta rupiah, dua tahap. Kepastian: bersyarat [00:58]\n\n"
            "## Pertanyaan yang Perlu Dijawab\n- Jumlah penerima dan yang lulus [01:52]\n\n## Tindak Lanjut\n- Draf perjanjian [02:45]")
    assert uji.cek_jebakan(baik, s) == []
    buruk = baik.replace("seratus dua puluh lima juta rupiah", "laporan dampak tahunan")
    masalah = uji.cek_jebakan(buruk, s)
    assert any("tidak memuat" in m for m in masalah) and any("tidak boleh memuat 'laporan dampak'" in m for m in masalah)


def test_penilai_membedakan_bagian_gagasan_dari_gagasan_terpilih():
    s = SKENARIO["curah-gagasan"]
    teks = "## Gagasan\n- podcast [00:42]\n- kotak buku keliling [00:58]\n\n## Gagasan Terpilih\n- lomba foto [02:05]\n"
    assert uji.cek_jebakan(teks, s) == []
    bocor = teks.replace("- lomba foto", "- lomba foto dan podcast")
    assert any("tidak boleh memuat 'podcast'" in m for m in uji.cek_jebakan(bocor, s))


def test_uji_satu_dengan_ai_palsu_menilai_lulus_dan_menyimpan_hasil(tmp_path):
    s = SKENARIO["rapat-keputusan"]
    jawaban = ("## Masalah yang Diputuskan\nMemilih lokasi. [00:05]\n\n## Opsi dan Pertimbangan\n### Gedung Serbaguna\n- Kelebihan: muat 400 [01:15]\n\n"
               "## Keputusan\n1. Memilih Gedung Serbaguna karena kapasitas [03:10]\n\n"
               "## Tindak Lanjut\n- Cek tarif parkir, PIC: Dania, tenggat: Jumat [02:20]")

    class AIPalsu:
        model, statistik = "palsu", {"detik": 1.0}

        def tanya(self, sistem, isi, json_saja=False, **kw):
            return json.dumps({"kode": "rapat-keputusan"}) if json_saja else jawaban

    h = uji.uji_satu(AIPalsu(), "rapat-keputusan", s, tmp_path)
    assert h["lulus"] and h["saran_cocok"] and (tmp_path / "rapat-keputusan.md").read_text(encoding="utf-8") == jawaban


def test_cetak_dan_main_menolak_skenario_tak_dikenal(capsys):
    assert uji.main(["tidak-ada"]) == 2
    assert "tersedia:" in capsys.readouterr().out


def test_bagian_terkait_mengambil_isi_bagian_yang_disebut_masalah():
    teks = "## Komitmen yang Disebut\n- Tidak jelas [00:58]\n\n## Tindak Lanjut\n- x [01:00]"
    masalah = uji.cek_jebakan(teks, SKENARIO["mitra-donatur"])
    isi = uji.bagian_terkait(teks, masalah)
    assert isi["Komitmen yang Disebut"] == "- Tidak jelas [00:58]"
    assert "Pertanyaan yang Perlu Dijawab" in isi and "tidak ditemukan" in isi["Pertanyaan yang Perlu Dijawab"]


def test_skenario_donatur_tidak_memuat_janji_laporan_dampak():
    teks = " ".join(t for _, _, t in SKENARIO["mitra-donatur"]["kalimat"])
    assert "kami kirim" not in teks.split("laporan dampak", 1)[1][:60], "janji kirim laporan akan membuat jebakan tidak adil"
