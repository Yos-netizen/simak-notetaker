"""Tes antrean kerja (Tahap 5c) dengan transkriptor, pemisah pembicara, dan AI palsu."""

import json
import threading
import time
from datetime import datetime

import pytest

from notula.ai_lokal import AITidakTersedia
from notula.antrean import Antrean, persen
from notula.penyimpanan import STATUS_DIREKAM, STATUS_DITRANSKRIP, Penyimpanan, Segmen
from notula.transkripsi import Dibatalkan

RINGKASAN = ("## Ringkasan\nPersiapan acara.\n\n## Poin Penting\n- Undangan dikirim. [00:01]\n\n"
             "## Tindak Lanjut\n- Kirim data, PIC: Dania, tenggat: Jumat [00:11]")


class TranskriptorPalsu:
    def __init__(self, catatan, tahan=None, gagal=False):
        self.catatan, self.tahan, self.gagal = catatan, tahan, gagal

    def transkrip_rapat(self, simpan, rapat_id, kemajuan=None, batal=None):
        self.catatan.append(("transkrip", rapat_id, threading.current_thread().name))
        kemajuan(0.5)
        if self.tahan is not None:  # tunggu sampai tes mengizinkan lanjut, sambil memeriksa batal
            while not self.tahan.is_set():
                if batal():
                    raise Dibatalkan()
                time.sleep(0.01)
        if self.gagal:
            raise RuntimeError("file audio rusak")
        simpan.simpan_segmen(rapat_id, [
            Segmen(1.0, 5.0, "mikrofon", "Pengguna 1", "Undangan sudah dikirim."),
            Segmen(11.0, 15.0, "sistem", "Peserta online", "Sinode Kupang kirim data Jumat."),
        ])
        kemajuan(1.0)


class PemisahPalsu:
    def __init__(self, catatan):
        self.catatan = catatan

    def pisahkan_rapat(self, simpan, rapat_id, jenis, jumlah=-1):
        self.catatan.append(("pisah", rapat_id, jenis))


class AIPalsu:
    model = "palsu"

    def __init__(self, catatan, mati=False):
        self.catatan, self.mati = catatan, mati
        self.statistik = {"detik": 2.0}

    def periksa_siap(self):
        if self.mati:
            raise AITidakTersedia("AI di laptop belum berjalan. Buka aplikasi Ollama.")

    def tanya(self, sistem, isi, json_saja=False, kemajuan=None, batal=None, **_):
        if json_saja and "template" in sistem:
            self.catatan.append(("saran",))
            return json.dumps({"kode": "ringkasan-umum"})
        if json_saja and '"bab"' in sistem:
            self.catatan.append(("bab",))
            return json.dumps({"bab": [{"waktu": "00:01", "judul": "Undangan", "ringkas": "Sudah dikirim."},
                                       {"waktu": "09:59", "judul": "Karangan", "ringkas": "Waktu tidak ada."}]})
        if json_saja:
            return json.dumps({"istilah": ["Sinode Kupang", "Kata Karangan"]})
        self.catatan.append(("ringkas",))
        if kemajuan:
            kemajuan(350)
        aliran = _.get("aliran")
        if aliran:
            for i in range(0, len(RINGKASAN), 20):
                aliran(RINGKASAN[i:i + 20])
        return RINGKASAN


@pytest.fixture
def lingkungan(tmp_path):
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    rapat = simpan.buat_rapat("Persiapan PRK", datetime(2026, 10, 23, 9, 30))
    simpan.selesaikan_rekaman(rapat.id, 30.0)
    simpan.tutup()
    catatan = []
    keadaan = {"tahan": None, "gagal": False, "ai_mati": False}

    def buat(**kwargs):
        keadaan.update(kwargs)
        return Antrean(db, folder,
                       lambda: TranskriptorPalsu(catatan, keadaan["tahan"], keadaan["gagal"]),
                       lambda: PemisahPalsu(catatan),
                       lambda: AIPalsu(catatan, keadaan["ai_mati"]))

    class L:
        pass

    l = L()
    l.db, l.folder, l.rapat, l.catatan, l.buat, l.keadaan = db, folder, rapat.id, catatan, buat, keadaan
    l.buka = lambda: Penyimpanan(db, folder)
    return l


def test_langkah_berurutan_sampai_ringkasan_tersimpan(lingkungan):
    antrean = lingkungan.buat()
    antrean.tambah(lingkungan.rapat, jenis="online")
    assert antrean.status(lingkungan.rapat)["status"] == "menunggu"
    assert antrean.kerjakan_satu() is True
    assert [c[0] for c in lingkungan.catatan] == ["transkrip", "pisah", "saran", "ringkas", "bab"]
    assert ("pisah", lingkungan.rapat, "online") in lingkungan.catatan
    s = antrean.status(lingkungan.rapat)
    assert (s["status"], s["langkah"], persen(s)) == ("selesai", "selesai", 100)
    assert s["hasil"]["template"] == "ringkasan-umum" and s["hasil"]["usulan_istilah"] == ["Sinode Kupang"]
    simpan = lingkungan.buka()
    assert simpan.ambil_rapat(lingkungan.rapat).status == STATUS_DITRANSKRIP
    assert simpan.ambil_rapat(lingkungan.rapat).jenis == "online"
    assert simpan.ambil_ringkasan(lingkungan.rapat, "ringkasan-umum")["masalah"] == []
    simpan.tutup()
    assert antrean.kerjakan_satu() is False, "antrean kosong"


def test_jenis_kosong_memakai_campuran(lingkungan):
    antrean = lingkungan.buat()
    antrean.tambah(lingkungan.rapat)
    antrean.kerjakan_satu()
    assert ("pisah", lingkungan.rapat, "campuran") in lingkungan.catatan


def test_ai_mati_ringkasan_tertahan_transkrip_tetap_ada_lalu_bisa_diulang(lingkungan):
    antrean = lingkungan.buat(ai_mati=True)
    antrean.tambah(lingkungan.rapat)
    antrean.kerjakan_satu()
    s = antrean.status(lingkungan.rapat)
    assert (s["status"], s["langkah"]) == ("tertahan", "ringkas") and "Ollama" in s["pesan"]
    simpan = lingkungan.buka()
    assert len(simpan.ambil_segmen(lingkungan.rapat)) == 2, "transkrip tidak hilang"
    simpan.tutup()
    # Ollama menyala lagi: ulangi hanya langkah ringkasan, transkrip tidak diulang
    lingkungan.keadaan["ai_mati"] = False
    lingkungan.catatan.clear()
    assert antrean.ulangi(lingkungan.rapat) is True
    antrean.kerjakan_satu()
    assert [c[0] for c in lingkungan.catatan] == ["saran", "ringkas", "bab"]
    assert antrean.status(lingkungan.rapat)["status"] == "selesai"


def test_langkah_gagal_dicatat_dan_petugas_tetap_hidup(lingkungan):
    antrean = lingkungan.buat(gagal=True)
    simpan = lingkungan.buka()
    kedua = simpan.buat_rapat("Rapat kedua", datetime(2026, 10, 24, 9, 0)).id
    simpan.tutup()
    antrean.tambah(lingkungan.rapat)
    antrean.tambah(kedua)
    antrean.kerjakan_satu()
    s = antrean.status(lingkungan.rapat)
    assert s["status"] == "gagal" and "file audio rusak" in s["pesan"] and s["langkah"] == "transkrip"
    lingkungan.keadaan["gagal"] = False
    assert antrean.kerjakan_satu() is True, "rapat berikutnya tetap dikerjakan"
    assert antrean.status(kedua)["status"] == "selesai"
    assert antrean.ulangi(kedua) is False, "rapat yang sudah selesai tidak diulang"


def test_batal_sebelum_mulai_dan_saat_berjalan(lingkungan):
    antrean = lingkungan.buat(tahan=threading.Event())
    antrean.tambah(lingkungan.rapat)
    antrean.batalkan(lingkungan.rapat)
    assert antrean.status(lingkungan.rapat)["status"] == "dibatalkan"
    assert antrean.kerjakan_satu() is False
    # Dibatalkan saat berjalan
    antrean.ulangi(lingkungan.rapat)
    t = threading.Thread(target=antrean.kerjakan_satu)
    t.start()
    for _ in range(200):
        if antrean.status(lingkungan.rapat)["status"] == "berjalan":
            break
        time.sleep(0.01)
    antrean.batalkan(lingkungan.rapat)
    t.join(5)
    s = antrean.status(lingkungan.rapat)
    assert (s["status"], s["langkah"]) == ("dibatalkan", "transkrip")


def test_aplikasi_ditutup_di_tengah_lalu_dilanjutkan_saat_dibuka(lingkungan):
    tahan = threading.Event()
    antrean = lingkungan.buat(tahan=tahan)
    antrean.mulai()
    antrean.tambah(lingkungan.rapat)
    for _ in range(300):
        if antrean.status(lingkungan.rapat)["status"] == "berjalan":
            break
        time.sleep(0.01)
    assert persen(antrean.status(lingkungan.rapat)) == 35, "setengah dari bagian transkrip (70%)"
    antrean.berhenti()
    s = antrean.status(lingkungan.rapat)
    assert (s["status"], s["langkah"]) == ("menunggu", "transkrip")
    # Dibuka lagi
    tahan.set()
    baru = lingkungan.buat(tahan=tahan)
    baru.mulai()
    for _ in range(500):
        if baru.status(lingkungan.rapat)["status"] == "selesai":
            break
        time.sleep(0.01)
    baru.berhenti()
    assert baru.status(lingkungan.rapat)["status"] == "selesai"


def test_baris_berjalan_sisa_aplikasi_mati_mendadak_dipulihkan(lingkungan):
    simpan = lingkungan.buka()
    # Transkrip sudah selesai sebelum listrik padam
    simpan.simpan_segmen(lingkungan.rapat, [Segmen(1.0, 5.0, "mikrofon", "Pengguna 1", "Undangan sudah dikirim.")])
    simpan.antre(lingkungan.rapat, "pisah")
    simpan.perbarui_antrean(lingkungan.rapat, status="berjalan", kemajuan=0.4)  # listrik padam di sini
    simpan.tutup()
    antrean = lingkungan.buat()
    antrean.mulai()
    for _ in range(500):
        if antrean.status(lingkungan.rapat)["status"] == "selesai":
            break
        time.sleep(0.01)
    antrean.berhenti()
    assert antrean.status(lingkungan.rapat)["status"] == "selesai"
    assert [c[0] for c in lingkungan.catatan][0] == "pisah", "dilanjutkan dari langkah pisah, transkrip tidak diulang"


def test_hanya_satu_pekerjaan_berjalan_pada_satu_waktu(lingkungan):
    simpan = lingkungan.buka()
    lain = [simpan.buat_rapat(f"Rapat {i}", datetime(2026, 10, 24, 9, i)).id for i in range(3)]
    simpan.tutup()
    antrean = lingkungan.buat()
    berjalan_bersamaan = []

    asli = antrean._kerjakan

    def diamati(simpan, rapat_id):
        aktif = [b for b in simpan.ambil_antrean() if b["status"] == "berjalan"]
        berjalan_bersamaan.append(len(aktif))
        asli(simpan, rapat_id)

    antrean._kerjakan = diamati
    for r in [lingkungan.rapat, *lain]:
        antrean.tambah(r)
    antrean.mulai()
    for _ in range(500):
        if all(antrean.status(r)["status"] == "selesai" for r in [lingkungan.rapat, *lain]):
            break
        time.sleep(0.01)
    antrean.berhenti()
    assert all(antrean.status(r)["status"] == "selesai" for r in [lingkungan.rapat, *lain])
    assert max(berjalan_bersamaan) == 0, "saat rapat berikutnya diambil, tidak ada yang sedang berjalan"
    transkrip = [c for c in lingkungan.catatan if c[0] == "transkrip"]
    assert [c[1] for c in transkrip] == [lingkungan.rapat, *lain], "urut sesuai waktu masuk"
    assert {c[2] for c in transkrip} == {"petugas-antrean"}


def test_rapat_tidak_ada_dan_langkah_tidak_dikenal_ditolak(lingkungan):
    antrean = lingkungan.buat()
    with pytest.raises(ValueError):
        antrean.tambah(9999)
    with pytest.raises(ValueError):
        antrean.tambah(lingkungan.rapat, dari="ekspor")


def test_persen_keseluruhan():
    assert persen(None) == 0
    assert persen({"langkah": "transkrip", "kemajuan": 1.0}) == 70
    assert persen({"langkah": "pisah", "kemajuan": 0.5}) == 75
    assert persen({"langkah": "ringkas", "kemajuan": 0.0}) == 80
    assert persen({"langkah": "selesai", "kemajuan": 1.0}) == 100
    assert STATUS_DIREKAM == "direkam"



def test_otomatis_membuat_bab_dan_bab_karangan_ditolak(lingkungan):
    antrean = lingkungan.buat()
    antrean.tambah(lingkungan.rapat)
    antrean.kerjakan_satu()
    assert [c[0] for c in lingkungan.catatan] == ["transkrip", "pisah", "saran", "ringkas", "bab"]
    simpan = lingkungan.buka()
    assert [(b.mulai, b.judul) for b in simpan.ambil_bab(lingkungan.rapat)] == [(1.0, "Undangan")]
    simpan.tutup()
    assert antrean.teks_sementara(lingkungan.rapat) == "", "teks sementara dibersihkan setelah selesai"


def test_buat_ringkasan_dengan_template_pilihan(lingkungan):
    antrean = lingkungan.buat()
    antrean.tambah(lingkungan.rapat)
    antrean.kerjakan_satu()
    lingkungan.catatan.clear()
    simpan = lingkungan.buka()
    simpan.tambah_momen(lingkungan.rapat, 11.0, "catatan", "Sinode Kupang kirim data")
    simpan.tutup()
    antrean.tambah(lingkungan.rapat, dari="ringkas", template="notulen")
    s = antrean.status(lingkungan.rapat)
    assert (s["langkah"], s["hasil"]["template_pilihan"]) == ("ringkas", "notulen")
    antrean.kerjakan_satu()
    # Tanpa saran template, tanpa usulan istilah, dan bab tidak dibuat ulang karena sudah ada
    # (template Notulen: contoh jawaban palsu ditolak pemeriksa, jadi AI menulis ulang sekali)
    assert {c[0] for c in lingkungan.catatan} == {"ringkas"}
    s = antrean.status(lingkungan.rapat)
    assert s["status"] == "selesai" and s["hasil"]["template"] == "notulen"
    assert s["hasil"]["usulan_istilah"] == ["Sinode Kupang"], "usulan lama tetap ada"
    simpan = lingkungan.buka()
    assert set(simpan.daftar_ringkasan(lingkungan.rapat)) == {"ringkasan-umum", "notulen"}
    simpan.tutup()
    with pytest.raises(ValueError):
        antrean.tambah(lingkungan.rapat, dari="ringkas", template="tidak-ada")


def test_teks_mengalir_terbaca_selama_ai_menulis(lingkungan):
    antrean = lingkungan.buat()
    terlihat = []
    asli = antrean._langkah_ringkas

    def amati(simpan, rapat_id):
        import notula.antrean as modul

        buat_asli = modul.buat_ringkasan

        def dibungkus(*a, **kw):
            aliran = kw["aliran"]

            def catat(p):
                aliran(p)
                terlihat.append(antrean.teks_sementara(rapat_id))
            kw["aliran"] = catat
            return buat_asli(*a, **kw)

        modul.buat_ringkasan = dibungkus
        try:
            asli(simpan, rapat_id)
        finally:
            modul.buat_ringkasan = buat_asli

    antrean._langkah_ringkas = amati
    antrean.tambah(lingkungan.rapat)
    antrean.kerjakan_satu()
    assert terlihat and terlihat[-1] == RINGKASAN, "teks lengkap terlihat sebelum disimpan"
    assert len(terlihat[1]) < len(terlihat[-1]), "teks bertambah sedikit demi sedikit"
