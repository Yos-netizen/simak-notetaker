import json
import re
from datetime import datetime
from pathlib import Path

from notula.glosarium import Istilah
from notula.penyimpanan import Rapat, Segmen
from notula.ringkasan import buat_ringkasan, sarankan_template, usulkan_istilah
from notula.template import ambil_template

RAPAT = Rapat(1, "Persiapan PRK", datetime(2026, 10, 23, 14, 40), 89.8, Path("x"), "ditranskrip")
SEGMEN = [
    Segmen(1.4, 6.4, "mikrofon", "Pengguna 1", "Kita cek persiapan PRK dan Golf YKN."),
    Segmen(34.6, 42.6, "mikrofon", "Pengguna 1", "Dania kirim data Dana Sentosa paling lambat Jumat."),
    Segmen(42.6, 47.6, "mikrofon", "Rekan", "Kontak Sinode GPDN lewat Pak Edi."),
]
ISTILAH = [Istilah("Dana Sentosa", "", ["dana sentosa"]), Istilah("Golf YKN", "", ["GOV-YK"]), Istilah("PRK")]


class AIPalsu:
    model = "palsu"

    def __init__(self, *jawaban):
        self.jawaban = list(jawaban)
        self.pertanyaan = []
        self.statistik = {"detik": 1.5}

    def tanya(self, sistem, isi, json_saja=False, kemajuan=None, batal=None):
        self.pertanyaan.append((sistem, isi, json_saja))
        return self.jawaban.pop(0)


def test_ringkasan_dibetulkan_ejaannya_lalu_lulus_pemeriksaan():
    ai = AIPalsu("## Ringkasan\nPersiapan PRK dan GOV-YK.\n\n## Poin Penting\n- Data dana sentosa diminta. [00:34]\n\n"
                 "## Tindak Lanjut\n- Kirim data, PIC: Dania, tenggat: Jumat [00:34]")
    hasil = buat_ringkasan(ai, RAPAT, SEGMEN, ambil_template("ringkasan-umum"), ISTILAH)
    assert "Golf YKN" in hasil.teks and "Dana Sentosa" in hasil.teks
    assert hasil.perbaikan_ejaan == 2
    assert hasil.masalah == []
    assert hasil.template == "ringkasan-umum" and hasil.model == "palsu" and hasil.detik == 1.5
    sistem, isi, _ = ai.pertanyaan[0]
    assert sistem.startswith("ATURAN WAJIB") and "TRANSKRIP\n[00:01] Pengguna 1:" in isi


SALAH = "## Ringkasan\nIsi.\n\n## Poin Penting\n- Sesuatu. [09:59]\n\n## Tindak Lanjut\nTidak ada tindak lanjut yang disebut."
BENAR = SALAH.replace("[09:59]", "[00:01]")


def test_ringkasan_dengan_rujukan_karangan_tidak_lulus():
    hasil = buat_ringkasan(AIPalsu(SALAH), RAPAT, SEGMEN, ambil_template("ringkasan-umum"), ISTILAH, perbaiki=False)
    assert hasil.masalah == ["Rujukan [09:59] tidak ada di transkrip"]


def test_masalah_diperbaiki_otomatis_sekali():
    ai = AIPalsu(SALAH, BENAR)
    hasil = buat_ringkasan(ai, RAPAT, SEGMEN, ambil_template("ringkasan-umum"), ISTILAH)
    assert hasil.masalah == [] and "[00:01]" in hasil.teks
    assert hasil.detik == 3.0, "waktu kedua percobaan dijumlahkan"
    permintaan_ulang = ai.pertanyaan[1][1]
    assert "Rujukan [09:59] tidak ada di transkrip" in permintaan_ulang and SALAH in permintaan_ulang


def test_perbaikan_yang_lebih_buruk_tidak_dipakai():
    lebih_buruk = SALAH.replace("## Ringkasan\nIsi.\n\n", "")
    hasil = buat_ringkasan(AIPalsu(SALAH, lebih_buruk), RAPAT, SEGMEN, ambil_template("ringkasan-umum"), ISTILAH)
    assert hasil.teks == SALAH and len(hasil.masalah) == 1


def test_tanpa_masalah_tidak_ada_permintaan_ulang():
    ai = AIPalsu(BENAR)
    buat_ringkasan(ai, RAPAT, SEGMEN, ambil_template("ringkasan-umum"), ISTILAH)
    assert len(ai.pertanyaan) == 1


def test_saran_template_dipakai_bila_dikenal():
    ai = AIPalsu('{"kode": "rapat-proyek", "alasan": "membahas kemajuan acara"}')
    assert sarankan_template(ai, SEGMEN) == "rapat-proyek"
    assert "- notulen: Notulen." in ai.pertanyaan[0][0], "daftar template dikirim ke AI"


def test_saran_template_tidak_dikenal_kembali_ke_bawaan():
    assert sarankan_template(AIPalsu('{"kode": "template-karangan"}'), SEGMEN) == "ringkasan-umum"
    assert sarankan_template(AIPalsu("bukan json"), SEGMEN) == "ringkasan-umum"


def test_usulan_istilah_hanya_yang_baru_dan_ada_di_transkrip():
    ai = AIPalsu('{"istilah": ["PRK", "Sinode GPDN", "Pak Edi", "Dania", "dania", "Kemenag", "dana sentosa", "  "]}')
    assert usulkan_istilah(ai, SEGMEN, ISTILAH) == ["Sinode GPDN", "Pak Edi", "Dania"]


def test_usulan_istilah_jawaban_rusak():
    assert usulkan_istilah(AIPalsu('{"istilah": "bukan daftar"}'), SEGMEN, ISTILAH) == []
    assert usulkan_istilah(AIPalsu("teks biasa"), SEGMEN, ISTILAH) == []

# Bab rapat, momen, penyaring istilah, teks mengalir

def test_bab_dengan_waktu_karangan_ditolak_dan_diurutkan():
    from notula.ringkasan import buat_bab

    ai = AIPalsu(json.dumps({"bab": [
        {"waktu": "00:42", "judul": "Kontak Sinode", "ringkas": "Pak Edi."},
        {"waktu": "[00:01]", "judul": "Pembukaan", "ringkas": "Cek persiapan."},
        {"waktu": "07:30", "judul": "Bab karangan", "ringkas": "Tidak ada di transkrip."},
        {"waktu": "00:34", "judul": "", "ringkas": "Tanpa judul."},
        {"waktu": "00:01", "judul": "Ganda", "ringkas": "Waktu sama."},
    ]}))
    bab = buat_bab(ai, SEGMEN)
    assert [(b.mulai, b.judul) for b in bab] == [(1.4, "Pembukaan"), (42.6, "Kontak Sinode")]
    assert buat_bab(AIPalsu("bukan json"), SEGMEN) == []
    assert buat_bab(AIPalsu("{}"), []) == []


def test_momen_ikut_dikirim_ke_ai_sebagai_petunjuk():
    from notula.penyimpanan import Momen

    ai = AIPalsu(BENAR)
    momen = [Momen(1, 34.6, "tanda", ""), Momen(2, 42.0, "catatan", "Dania kirim data Jumat")]
    buat_ringkasan(ai, RAPAT, SEGMEN, ambil_template("ringkasan-umum"), ISTILAH, momen=momen)
    isi = ai.pertanyaan[0][1]
    assert "MOMEN YANG DITANDAI" in isi and "[00:34] ditandai penting" in isi and "[00:42] catatan: Dania kirim data Jumat" in isi
    assert isi.index("MOMEN") < isi.index("TRANSKRIP")


def test_aliran_menerima_teks_dan_tanda_mulai_baru():
    class AIMengalir(AIPalsu):
        def tanya(self, sistem, isi, json_saja=False, kemajuan=None, batal=None, aliran=None):
            jawab = super().tanya(sistem, isi, json_saja, kemajuan, batal)
            for i in range(0, len(jawab), 10):
                aliran(jawab[i:i + 10])
            return jawab

    terima = []
    buat_ringkasan(AIMengalir(SALAH, BENAR), RAPAT, SEGMEN, ambil_template("ringkasan-umum"), ISTILAH, aliran=terima.append)
    assert terima.count(None) == 2, "dua kali menulis (perbaikan otomatis): dua tanda mulai baru"
    teks_kedua = "".join(t for t in terima[terima.index(None, 1) + 1:])
    assert teks_kedua == BENAR


def test_penyaring_istilah_menolak_kata_umum():
    from notula.ringkasan import istilah_layak

    for umum in ["rapat zoom", "presentasi", "data keuangan", "Rapat Zoom", "skip", "Jumat"]:
        assert not istilah_layak(umum), umum
    for khusus in ["Sinode Kupang", "PRK", "Golf YKN", "GPDN", "Dana Sentosa", "TB2"]:
        assert istilah_layak(khusus), khusus


# Rapat panjang diringkas bertahap

def rapat_panjang(menit=80):
    """Satu kalimat sekitar 100 huruf tiap 12 detik: sekitar 600 huruf per menit, sepadat transkrip rapat
    Zoom 77 menit yang diuji (41.600 huruf)."""
    return [Segmen(d, d + 5, "sistem", f"Pembicara {1 + (d // 60) % 3}",
                   f"Pembahasan menit ke {d // 60} tentang program kemitraan dan anggaran tahun depan yang perlu dicatat.")
            for d in range(0, menit * 60, 12)]


class AIBertahap:
    """AI palsu yang mencatat panjang setiap kiriman dan menjawab sesuai jenis perintah."""
    model = "palsu"

    def __init__(self):
        self.kiriman = []
        self.statistik = {"detik": 1.0}

    def tanya(self, sistem, isi, json_saja=False, kemajuan=None, batal=None, aliran=None):
        self.kiriman.append((sistem, isi))
        waktu = re.findall(r"\[(\d{2}:\d{2}(?::\d{2})?)\]", isi)  # lewat satu jam: [01:02:03]
        if '"bab"' in sistem:
            return json.dumps({"bab": [{"waktu": waktu[0], "judul": "Topik awal bagian", "ringkas": "x"},
                                       {"waktu": waktu[len(waktu) // 2], "judul": "Topik tengah bagian", "ringkas": "x"},
                                       {"waktu": waktu[-1], "judul": "Topik akhir bagian", "ringkas": "x"}]})
        if json_saja:
            return json.dumps({"istilah": [], "kode": "ringkasan-umum"})
        if "bagian" in sistem and "rapat panjang" in sistem:
            jawab = f"- Catatan dari {waktu[0]} sampai {waktu[-1]} [{waktu[0]}] [{waktu[-1]}]"
        else:
            # Ringkasan akhir dibuat dari catatan: salin semua rujukan yang ada di catatan
            jawab = ("## Ringkasan\nRapat panjang.\n\n## Poin Penting\n" +
                     "\n".join(f"- Poin [{w}]" for w in waktu) + "\n\n## Tindak Lanjut\nTidak ada tindak lanjut yang disebut.")
        if aliran:
            for i in range(0, len(jawab), 20):
                aliran(jawab[i:i + 20])
        if kemajuan:
            kemajuan(700)
        return jawab


def test_rapat_pendek_tetap_sekali_jalan():
    from notula.ringkasan import perlu_bertahap

    assert not perlu_bertahap(SEGMEN)
    assert not perlu_bertahap(rapat_panjang(20)), "rapat 20 menit masih muat sekali baca"
    assert perlu_bertahap(rapat_panjang(80))


def test_rapat_panjang_dibaca_seluruhnya_tanpa_melewati_batas_ai():
    from notula.ringkasan import BATAS_HURUF_SEKALI, bagi_segmen

    segmen = rapat_panjang(80)
    bagian = bagi_segmen(segmen)
    assert len(bagian) >= 3 and sum(len(b) for b in bagian) == len(segmen), "tidak ada kalimat yang hilang"
    ai, teks_alir, kemajuan = AIBertahap(), [], []

    def aliran(p):
        teks_alir.append(p)

    hasil = buat_ringkasan(ai, RAPAT, segmen, ambil_template("ringkasan-umum"), ISTILAH, aliran=aliran,
                           kemajuan=kemajuan.append)
    # Setiap kiriman ke AI muat dalam batas (perintah template sekitar 3.000 huruf ikut dihitung)
    assert max(len(s) + len(i) for s, i in ai.kiriman) < BATAS_HURUF_SEKALI + 6000
    assert len(ai.kiriman) == len(bagian) + 1, "satu catatan per bagian, lalu satu ringkasan"
    akhir = ai.kiriman[-1][1]
    assert "CATATAN PER BAGIAN RAPAT" in akhir and "TRANSKRIP\n" not in akhir
    # Rujukan waktu ringkasan mencakup awal sampai akhir rapat
    rujukan = sorted(sum(int(x) * 60 ** i for i, x in enumerate(reversed(w.split(":"))))
                     for w in re.findall(r"\[(\d{2}:\d{2}(?::\d{2})?)\]", hasil.teks))
    assert rujukan[0] < 60 and rujukan[-1] > 75 * 60
    assert hasil.masalah == []
    assert "Membaca bagian 1 dari" in "".join(p for p in teks_alir if p)
    assert kemajuan == sorted(kemajuan) and kemajuan[-1] == 700, "bilah kemajuan tidak mundur"


def test_bab_rapat_panjang_tersebar_sampai_akhir():
    from notula.ringkasan import BATAS_BAB, buat_bab

    bab = buat_bab(AIBertahap(), rapat_panjang(80))
    assert 3 <= len(bab) <= BATAS_BAB
    assert bab[0].mulai < 60 and bab[-1].mulai > 60 * 60, "bagian akhir rapat tetap punya bab"
