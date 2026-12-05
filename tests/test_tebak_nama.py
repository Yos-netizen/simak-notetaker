"""Tebakan nama pembicara dari isi transkrip (tanpa AI). Semua nama dan kalimat fiktif."""

from notula.penyimpanan import Segmen
from notula.tebak_nama import tebak


def S(mulai, selesai, label, teks):
    return Segmen(float(mulai), float(selesai), "sistem", label, teks)


def hasil(segmen, **kw):
    return {t.label: t for t in tebak(segmen, **kw)}


def test_dipersilakan_bicara_nama_dipasang_ke_pembicara_berikutnya():
    h = hasil([
        S(0, 5, "Pembicara 1", "Baik, kita mulai. Silakan Pak Rangga."),
        S(6, 20, "Pembicara 2", "Terima kasih. Laporan bulan ini sudah selesai."),
    ])
    assert h["Pembicara 2"].nama == "Pak Rangga" and h["Pembicara 2"].sumber == "panggil"
    assert "Silakan Pak Rangga" in h["Pembicara 2"].bukti
    assert "Pembicara 1" not in h, "yang memanggil bukan yang dipanggil"


def test_pertanyaan_bagaimana_menurut_juga_dihitung():
    h = hasil([
        S(0, 4, "Pembicara 1", "Bagaimana menurut Bu Dania soal anggaran?"),
        S(5, 15, "Pembicara 2", "Menurut saya cukup."),
    ])
    assert h["Pembicara 2"].nama == "Bu Dania"


def test_menyebut_nama_tanpa_ajakan_tidak_dianggap():
    h = hasil([
        S(0, 6, "Pembicara 1", "Kemarin Pak Rangga sudah mengirim datanya."),
        S(7, 15, "Pembicara 2", "Oh begitu."),
    ])
    assert h == {}


def test_jeda_terlalu_lama_tidak_dianggap():
    h = hasil([
        S(0, 4, "Pembicara 1", "Silakan Pak Rangga."),
        S(60, 70, "Pembicara 2", "Terima kasih."),
    ])
    assert h == {}


def test_pembicara_sama_yang_melanjutkan_tidak_dianggap():
    h = hasil([
        S(0, 4, "Pembicara 1", "Silakan Pak Rangga."),
        S(5, 9, "Pembicara 1", "Eh, sebentar dulu."),
    ])
    assert h == {}


def test_terima_kasih_menunjuk_pembicara_sebelumnya_tetapi_lemah_sendirian():
    h = hasil([
        S(0, 30, "Pembicara 2", "Jadi itu tadi laporannya."),
        S(31, 36, "Pembicara 1", "Terima kasih Pak Rangga."),
    ])
    assert h == {}, "satu terima kasih saja belum cukup yakin"
    h = hasil([
        S(0, 30, "Pembicara 2", "Jadi itu tadi laporannya."),
        S(31, 36, "Pembicara 1", "Terima kasih Pak Rangga."),
        S(37, 80, "Pembicara 2", "Sekarang bagian kedua."),
        S(81, 85, "Pembicara 3", "Terima kasih Pak Rangga, lanjut ke Bu Dania."),
    ])
    assert h["Pembicara 2"].nama == "Pak Rangga" and h["Pembicara 2"].yakin >= 0.5


def test_ajakan_dan_terima_kasih_bersama_satu_kalimat_tidak_tertukar():
    h = hasil([
        S(0, 20, "Pembicara 1", "Jadi begitu laporannya."),
        S(21, 27, "Pembicara 2", "Terima kasih Pak Rangga, silakan dilanjutkan Bu Dania."),
        S(28, 50, "Pembicara 3", "Baik, saya lanjutkan."),
    ])
    assert h["Pembicara 3"].nama == "Bu Dania"
    assert "Pembicara 1" not in h, "satu terima kasih tidak cukup"


def test_memperkenalkan_diri_cukup_yakin():
    h = hasil([S(0, 8, "Pembicara 3", "Perkenalkan, nama saya Dania dari bagian keuangan.")])
    assert h["Pembicara 3"].nama == "Dania" and h["Pembicara 3"].sumber == "perkenalan"


def test_jabatan_bukan_nama():
    h = hasil([
        S(0, 8, "Pembicara 3", "Saya adalah Kepala Bagian Keuangan."),
        S(9, 12, "Pembicara 1", "Silakan Pak Ketua."),
        S(13, 20, "Pembicara 2", "Terima kasih."),
    ])
    assert h == {}


def test_nama_yang_sudah_diisi_pengguna_tidak_ditebak_lagi():
    segmen = [S(0, 4, "Pembicara 1", "Silakan Pak Rangga."), S(5, 15, "Pembicara 2", "Terima kasih.")]
    assert hasil(segmen, sudah_nama={"Pembicara 2": "Ibu Sari"}) == {}


def test_label_pemilik_dan_bukan_umum_tidak_ditebak():
    segmen = [S(0, 4, "Pembicara 1", "Silakan Pak Rangga."), S(5, 15, "Yos", "Terima kasih.")]
    assert hasil(segmen) == {}


def test_dua_nama_bersaing_tidak_menebak():
    h = hasil([
        S(0, 4, "Pembicara 1", "Silakan Pak Rangga."),
        S(5, 15, "Pembicara 2", "Ya."),
        S(40, 44, "Pembicara 1", "Silakan Bu Dania."),
        S(45, 55, "Pembicara 2", "Baik."),
    ])
    assert h == {}


def test_dua_petunjuk_sama_menaikkan_keyakinan():
    satu = hasil([S(0, 4, "Pembicara 1", "Silakan Pak Rangga."), S(5, 15, "Pembicara 2", "Ya.")])
    dua = hasil([
        S(0, 4, "Pembicara 1", "Silakan Pak Rangga."), S(5, 15, "Pembicara 2", "Ya."),
        S(40, 44, "Pembicara 1", "Pak Rangga, bagaimana tanggapannya?"), S(45, 55, "Pembicara 2", "Setuju."),
    ])
    assert dua["Pembicara 2"].yakin > satu["Pembicara 2"].yakin


def test_nama_dikenal_dari_rapat_lain_tanpa_sapaan():
    segmen = [S(0, 4, "Pembicara 1", "Silakan Rangga."), S(5, 15, "Pembicara 2", "Terima kasih.")]
    assert hasil(segmen) == {}
    assert hasil(segmen, dikenal=["Rangga"])["Pembicara 2"].nama == "Rangga"


def test_sapaan_diganti_nama_dikenal():
    segmen = [S(0, 4, "Pembicara 1", "Silakan Pak Rangga."), S(5, 15, "Pembicara 2", "Terima kasih.")]
    assert hasil(segmen, dikenal=["Rangga"])["Pembicara 2"].nama == "Rangga"


def test_tanpa_segmen_atau_tanpa_label_umum():
    assert tebak([]) == []
    assert tebak([S(0, 4, "Yos", "Silakan Pak Rangga.")]) == []


def test_bukti_dipotong_dan_berisi_waktu_pemanggil():
    panjang = "Silakan Pak Rangga " + "kata " * 80
    t = tebak([S(12, 20, "Pembicara 1", panjang), S(21, 40, "Pembicara 2", "Ya.")])[0]
    assert len(t.bukti) <= 160 and t.waktu == 12.0


# Skenario dari tinjauan: orang yang hanya dibicarakan, jabatan, gelar, nama dikenal

def _tak_menebak(kalimat):
    return hasil([S(0, 6, "Pembicara 1", kalimat), S(7, 20, "Pembicara 2", "Baik, saya sampaikan laporan bulan ini.")]) == {}


def test_orang_yang_hanya_dibicarakan_tidak_ditebak():
    for k in ("Apakah Bu Dania bisa hadir minggu depan?",
              "Menurut Pak Budi anggaran kurang.",
              "Mohon tunggu Bu Dania, beliau masih di jalan.",
              "Kami minta Pak Budi mengirim datanya."):
        assert _tak_menebak(k), k


def test_saya_adalah_jabatan_atau_kelompok_bukan_nama():
    for k in ("Saya adalah Kabag PDU.", "Saya adalah Orang Batak.", "Saya adalah Pegawai Negeri."):
        assert hasil([S(0, 8, "Pembicara 3", k)]) == {}, k


def test_gelar_bertitik_dan_kata_berikutnya():
    h = hasil([S(0, 4, "Pembicara 1", "Silakan Pak Dr. Rangga."), S(5, 20, "Pembicara 2", "Ya.")])
    assert h["Pembicara 2"].nama == "Pak Dr. Rangga"
    h = hasil([S(0, 6, "Pembicara 1", "Silakan Pak Budi Bagaimana kabarnya?"), S(7, 20, "Pembicara 2", "Baik.")])
    assert h["Pembicara 2"].nama == "Pak Budi"


def test_ibu_kota_dan_pak_rt_bukan_orang():
    assert _tak_menebak("Silakan Ibu Kota Nusantara.")
    assert _tak_menebak("Silakan Pak RT.")


def test_nama_dua_kata_dari_rapat_lain_tidak_dipotong():
    segmen = [S(0, 4, "Pembicara 1", "Silakan Siti Aminah."), S(5, 15, "Pembicara 2", "Terima kasih.")]
    assert hasil(segmen, dikenal=["Siti Aminah"])["Pembicara 2"].nama == "Siti Aminah"


def test_nama_dikenal_berupa_jabatan_atau_kata_biasa_diabaikan():
    segmen = [S(0, 4, "Pembicara 1", "Silakan Moderator."), S(5, 15, "Pembicara 2", "Terima kasih.")]
    assert hasil(segmen, dikenal=["Moderator", "Bagus"]) == {}


def test_terima_kasih_sudah_hadir_bukan_paparan():
    h = hasil([S(0, 30, "Pembicara 2", "Laporan selesai."), S(31, 36, "Pembicara 1", "Terima kasih Bu Dania sudah hadir.")])
    assert h == {}
