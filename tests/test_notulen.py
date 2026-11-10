from datetime import date, datetime
from pathlib import Path

from notula import pengaturan
from notula.glosarium import (
    Istilah,
    baca_glosarium,
    betulkan_ejaan,
    kata_petunjuk,
    pilih_petunjuk,
    tambah_istilah,
    teks_untuk_perintah,
    urutkan_menurut_frekuensi,
)
from notula.template import ambil_template
from notula.notulen import nama_file, periksa_notulen, peserta, susun_paket, tampak_seperti_notulen
from notula.penyimpanan import Rapat, Segmen

RAPAT = Rapat(1, "Persiapan PRK", datetime(2026, 10, 23, 14, 40), 89.8, Path("x"), "ditranskrip")
SEGMEN = [
    Segmen(1.4, 6.4, "mikrofon", "Rangga", "Selamat siang, kita cek persiapan PRK."),
    Segmen(11.3, 15.3, "mikrofon", "Hendro", "Undangan sudah dikirim."),
    Segmen(20.6, 28.6, "mikrofon", "Rangga", "Siapa menyiapkan materi dana sentosa?"),
]
ISTILAH = [Istilah("YKN", "Yayasan Karya Nusantara"), Istilah("Dana Sentosa", "", ["dana sentosa"])]


def test_baca_glosarium(tmp_path):
    f = tmp_path / "glosarium.txt"
    f.write_text("# komentar\n\nYKN | Yayasan Karya Nusantara |\nGolf YKN | | GOV-YK, gov yk\nPRK\n", encoding="utf-8")
    assert baca_glosarium(f) == [
        Istilah("YKN", "Yayasan Karya Nusantara", []),
        Istilah("Golf YKN", "", ["GOV-YK", "gov yk"]),
        Istilah("PRK", "", []),
    ]


def test_glosarium_terbaca():
    istilah = baca_glosarium()
    assert any(i.benar == "Golf YKN" and "GOV-YK" in i.salah for i in istilah)


def test_kata_petunjuk_whisper():
    istilah = [Istilah("YKN"), Istilah("Marlina (Lina)", "", ["Linna"]), Istilah("Golf YKN")]
    assert kata_petunjuk(istilah) == "YKN, Marlina Lina, Golf YKN"


def test_teks_glosarium_untuk_perintah():
    assert teks_untuk_perintah(ISTILAH) == (
        "- YKN: Yayasan Karya Nusantara\n- Dana Sentosa (bisa tertulis salah sebagai: dana sentosa)")


def test_paket_berisi_semua_bagian():
    paket = susun_paket(RAPAT, SEGMEN, ISTILAH, perintah="PERINTAH NOTULEN YKN")
    assert paket.startswith("PERINTAH NOTULEN YKN\n\nDATA RAPAT\n")
    assert "- Judul: Persiapan PRK" in paket
    assert "- Tanggal: 23-10-2026" in paket
    assert "- Peserta: Rangga, Hendro" in paket
    assert "- Durasi rekaman: 01:29" in paket
    assert "- YKN: Yayasan Karya Nusantara" in paket
    assert "[00:11] Hendro: Undangan sudah dikirim." in paket
    assert paket.index("GLOSARIUM") < paket.index("TRANSKRIP")


def test_paket_bawaan_memakai_ringkasan_umum_dan_aturan_umum():
    paket = susun_paket(RAPAT, SEGMEN, ISTILAH)
    assert paket.startswith("ATURAN WAJIB")
    assert "Buat ringkasan rapat" in paket
    assert "—" not in paket


def test_paket_dengan_template_notulen():
    paket = susun_paket(RAPAT, SEGMEN, ISTILAH, template=ambil_template("notulen"))
    assert "Kamu adalah notulis rapat." in paket and "## Catatan Kerahasiaan" in paket
    assert "nama: Notulen" not in paket, "keterangan template tidak ikut dikirim ke AI"


def test_paket_mengikuti_template_bawaan_di_pengaturan():
    pengaturan.simpan({"template_bawaan": "rapat-proyek"})
    assert "## Hambatan" in susun_paket(RAPAT, SEGMEN, ISTILAH)


def test_betulkan_ejaan_hasil_ai():
    istilah = [Istilah("Dana Sentosa", "", ["dana sentosa"]), Istilah("Golf YKN", "", ["GOV-YK"]),
               Istilah("YKN"), Istilah("Marlina (Lina)", "", ["Linna"])]
    teks, jumlah = betulkan_ejaan("Materi dana sentosa untuk GOV-YK dan ykn, dikirim Linna. Dana Sentosa aman.", istilah)
    assert teks == "Materi Dana Sentosa untuk Golf YKN dan YKN, dikirim Marlina (Lina). Dana Sentosa aman."
    assert jumlah == 4


def test_betulkan_ejaan_tidak_mengubah_kata_lain():
    istilah = [Istilah("YKN"), Istilah("PRK")]
    teks = "Pelaian dan kalaidoskop BDAX tidak berubah."
    assert betulkan_ejaan(teks, istilah) == (teks, 0)


def test_urutkan_kamus_menurut_frekuensi():
    istilah = [Istilah("YKN"), Istilah("PRK"), Istilah("Dana Sentosa", "", ["dana sentosa"])]
    teks = "PRK dan PRK. dana sentosa, Dana Sentosa, dana sentosa."
    assert [i.benar for i in urutkan_menurut_frekuensi(istilah, teks)] == ["Dana Sentosa", "PRK", "YKN"]


def test_pilih_petunjuk_sesuai_batas_token():
    istilah = [Istilah(f"Istilah{n}") for n in range(10)]
    teks, tidak_muat = pilih_petunjuk(istilah, hitung_token=lambda t: len(t.split(", ")), batas=6)
    assert teks.count(",") == 5 and [i.benar for i in tidak_muat] == [f"Istilah{n}" for n in range(6, 10)]


def test_tambah_istilah_ke_kamus(tmp_path):
    f = tmp_path / "kamus.txt"
    f.write_text("YKN | Yayasan Karya Nusantara |\nDana Sentosa | | dana sentosa\n", encoding="utf-8")
    ditambah = tambah_istilah(["KMPD", "ykn", "dana sentosa", "  Sinode GPDN ", "KMPD", "a|b"], f, "Rapat PRK")
    assert ditambah == ["KMPD", "Sinode GPDN", "a b"]
    isi = baca_glosarium(f)
    assert [i.benar for i in isi] == ["YKN", "Dana Sentosa", "KMPD", "Sinode GPDN", "a b"]
    assert "# Ditambahkan" in f.read_text(encoding="utf-8") and "dari Rapat PRK" in f.read_text(encoding="utf-8")
    assert tambah_istilah(["YKN"], f) == []


def test_peserta_urut_kemunculan_tanpa_ganda():
    assert peserta(SEGMEN) == ["Rangga", "Hendro"]


def test_nama_file_notulen():
    assert nama_file("Rapat KRP / Dana Sentosa", date(2026, 10, 23)) == "Notulen-Rapat-KRP-Dana-Sentosa-23-10-2026"


def test_kenali_jawaban_yang_bukan_notulen():
    ykn = ambil_template("notulen")
    assert tampak_seperti_notulen("# Notulen\n## Keputusan\n1. x\n## Tindak Lanjut\n", ykn)
    assert not tampak_seperti_notulen("Maaf, saya tidak bisa membantu.", ykn)
    assert tampak_seperti_notulen("## Ringkasan\nIsi rapat.")


def test_periksa_notulen_memakai_waktu_transkrip():
    notulen = "## Keputusan\n1. Undangan dikirim. [00:11]\n## Tindak Lanjut\n| No | Tugas | PIC | Tenggat | Rujukan |\n|---|---|---|---|---|\n"
    assert periksa_notulen(notulen, SEGMEN, ISTILAH) == []
    assert periksa_notulen(notulen.replace("[00:11]", "[00:12]"), SEGMEN, ISTILAH) == [
        "Rujukan [00:12] tidak ada di transkrip"]
