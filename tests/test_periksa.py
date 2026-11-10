import pytest

from notula.glosarium import Istilah
from notula.periksa import periksa

ISTILAH = [
    Istilah("Dana Sentosa", "", ["dana sentosa"]),
    Istilah("Golf YKN", "", ["GOV-YK"]),
    Istilah("Marlina (Lina)", "", ["Linna"]),
]
WAKTU = {"00:01", "00:28", "00:34", "00:47"}

NOTULEN_BAIK = """# Notulen: Persiapan PRK

## Identitas Rapat
- Judul: Persiapan PRK

## Keputusan
1. Pembahasan konsumsi ditunda ke rapat berikutnya. [00:47]

## Tindak Lanjut
| No | Tugas | PIC | Tenggat | Rujukan |
|---|---|---|---|---|
| 1 | Menyiapkan materi Dana Sentosa | Hendro | BELUM DITENTUKAN | [00:28] |
| 2 | Mengirim data keuangan | Dania | Hari Jumat | [00:34] |

## Hal yang Belum Jelas
- Tanggal acara PRK belum disebut. [00:01]
"""


def test_notulen_baik_lulus():
    assert periksa(NOTULEN_BAIK, WAKTU, ISTILAH) == []


@pytest.mark.parametrize("ubah, pesan", [
    (("| [00:28] |", "| [00:29] |"), "Rujukan [00:29] tidak ada di transkrip"),
    (("| Hendro |", "|  |"), "PIC kosong: Menyiapkan materi Dana Sentosa"),
    (("| Hari Jumat |", "|  |"), "Tenggat kosong: Mengirim data keuangan"),
    (("| [00:34] |", "|  |"), "Tugas tanpa rujukan waktu: Mengirim data keuangan"),
    (("berikutnya. [00:47]", "berikutnya."), "Keputusan tanpa rujukan waktu"),
    (("materi Dana Sentosa", "materi dana sentosa"), "Istilah salah eja: 'dana sentosa' seharusnya 'Dana Sentosa'"),
    (("Mengirim data", "Linna mengirim data"), "Istilah salah eja: 'Linna' seharusnya 'Marlina (Lina)'"),
    (("ditunda ke", "ditunda — ke"), "em dash"),
    (("## Keputusan", "## Hasil"), "Bagian '## Keputusan' tidak ada"),
])
def test_kerusakan_terdeteksi(ubah, pesan):
    """Definisi berhasil 4: pemeriksa harus bisa GAGAL bila notulen dirusak."""
    rusak = NOTULEN_BAIK.replace(*ubah)
    assert rusak != NOTULEN_BAIK
    masalah = periksa(rusak, WAKTU, ISTILAH)
    assert any(pesan in m for m in masalah), masalah


def test_tanpa_keputusan_boleh():
    notulen = NOTULEN_BAIK.replace(
        "1. Pembahasan konsumsi ditunda ke rapat berikutnya. [00:47]", "Tidak ada keputusan yang disepakati.")
    assert periksa(notulen, WAKTU, ISTILAH) == []


RINGKASAN_UMUM = """## Ringkasan
Rapat membahas persiapan PRK.

## Poin Penting
- Undangan sudah dikirim. [00:01]

## Tindak Lanjut
- Mengirim data keuangan, PIC: Dania, tenggat: Jumat [00:34]
"""


def test_template_daftar_lulus_dengan_bagiannya_sendiri():
    assert periksa(RINGKASAN_UMUM, WAKTU, ISTILAH, ["Ringkasan", "Poin Penting", "Tindak Lanjut"]) == []


def test_template_daftar_tugas_tanpa_rujukan_gagal():
    rusak = RINGKASAN_UMUM.replace(" [00:34]", "")
    masalah = periksa(rusak, WAKTU, ISTILAH, ["Ringkasan", "Poin Penting", "Tindak Lanjut"])
    assert any("Tugas tanpa rujukan waktu" in m for m in masalah)


def test_template_daftar_tanpa_tindak_lanjut_boleh():
    teks = RINGKASAN_UMUM.replace("- Mengirim data keuangan, PIC: Dania, tenggat: Jumat [00:34]",
                                  "Tidak ada tindak lanjut yang disebut.")
    assert periksa(teks, WAKTU, ISTILAH, ["Ringkasan", "Poin Penting", "Tindak Lanjut"]) == []


def test_bagian_wajib_template_hilang():
    masalah = periksa(RINGKASAN_UMUM, WAKTU, ISTILAH, ["Ringkasan", "Hambatan"])
    assert masalah == ["Bagian '## Hambatan' tidak ada"]


def test_istilah_benar_tidak_dianggap_salah():
    """'Lina' di dalam 'Marlina (Lina)' tidak boleh terbaca sebagai salah eja 'Linna'."""
    notulen = NOTULEN_BAIK.replace("| Hendro |", "| Marlina (Lina) |")
    assert periksa(notulen, WAKTU, ISTILAH) == []
