"""Tes jembatan tampilan web: data yang dikirim ke JavaScript, tanpa membuka jendela."""

import json
import time
from datetime import datetime

import pytest

from notula.jembatan import Jembatan, tanggal_pendek
from notula.penyimpanan import Penyimpanan, Segmen


@pytest.fixture
def jembatan(tmp_path):
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    lama = simpan.buat_rapat("Persiapan PRK", datetime(2026, 10, 23, 9, 30))
    simpan.selesaikan_rekaman(lama.id, 90.0)
    simpan.simpan_segmen(lama.id, [
        Segmen(1.0, 5.0, "mikrofon", "Pengguna 1", "Selamat siang."),
        Segmen(11.0, 15.0, "sistem", "Pembicara 1", "Undangan sudah dikirim."),
        Segmen(20.0, 24.0, "mikrofon", "Pengguna 1", "Bagus."),
    ])
    simpan.simpan_ringkasan(lama.id, "notulen", "# Notulen\n\n## Keputusan\n1. Konsumsi ditunda [00:20]", "qwen3.5:4b")
    baru = simpan.buat_rapat("Rapat belum ditranskrip", datetime(2026, 10, 24, 8, 0))
    simpan.selesaikan_rekaman(baru.id, 30.0)
    simpan.tutup()
    j = Jembatan(db, folder)
    j.lama, j.baru = lama.id, baru.id
    return j


def test_semua_hasil_bisa_dijadikan_json(jembatan):
    # pywebview mengirim hasil ke JavaScript sebagai JSON
    for hasil in (jembatan.info_aplikasi(), jembatan.daftar_rapat(), jembatan.ambil_rapat(jembatan.lama),
                  jembatan.ambil_ringkasan(jembatan.lama, "notulen"), jembatan.ambil_ringkasan(jembatan.lama, "wawancara")):
        json.dumps(hasil)


def test_info_aplikasi_bernama_simak(jembatan):
    info = jembatan.info_aplikasi()
    assert info["nama"] == "Simak"
    assert info["pemilik"] == "Pengguna 1"


def test_daftar_rapat_terbaru_di_atas_dengan_status(jembatan):
    daftar = jembatan.daftar_rapat()
    assert [r["judul"] for r in daftar] == ["Rapat belum ditranskrip", "Persiapan PRK"]
    assert daftar[0]["status"] == "Belum ditranskrip" and daftar[0]["siap"] is False
    assert daftar[1]["status"] == "Ringkasan siap" and daftar[1]["siap"] is True
    assert daftar[1]["tanggal"] == "23 Okt 2026" and daftar[1]["durasi"] == "01:30"
    # Untuk Beranda: nama template yang sudah punya ringkasan, jam mulai, dan durasi dalam detik
    assert len(daftar[1]["ringkasan"]) == 1 and daftar[0]["ringkasan"] == []
    assert (daftar[1]["jam_mulai"], daftar[1]["detik"]) == ("09.30", 90.0)
    # Beranda: satu kalimat isi hanya untuk rapat yang punya ringkasan, tanpa tanda Markdown
    assert daftar[0]["kalimat"] == "" and daftar[0]["perhatian"] == ""
    assert daftar[1]["kalimat"] and not set("#*|") & set(daftar[1]["kalimat"])


def test_satu_kalimat_dari_ringkasan():
    from notula.jembatan import satu_kalimat

    class Simpan:
        def ambil_ringkasan(self, rapat_id, kode):
            return {"isi": "# Judul\n\n| a | b |\n- **Keputusan:** Rapat sepakat mulai bulan depan. Tugas dibagi.\n"}

    assert satu_kalimat(Simpan(), 1, ["x"]) == "Keputusan: Rapat sepakat mulai bulan depan."


def test_ambil_rapat_berisi_peserta_segmen_dan_template(jembatan):
    r = jembatan.ambil_rapat(jembatan.lama)
    assert [p["label"] for p in r["peserta"]] == ["Pengguna 1", "Pembicara 1"]
    assert [p["jumlah"] for p in r["peserta"]] == [2, 1]
    assert r["peserta"][0]["warna"] != r["peserta"][1]["warna"]
    assert [s["waktu"] for s in r["segmen"]] == ["00:01", "00:11", "00:20"]
    assert r["segmen"][1]["warna"] == r["peserta"][1]["warna"]
    kode = {t["kode"]: t["ada"] for t in r["templates"]}
    assert kode["notulen"] is True and kode["ringkasan-umum"] is False
    # Template yang sudah punya ringkasan dibuka lebih dulu
    assert r["template_awal"] == "notulen"


def test_rapat_tanpa_transkrip_dan_rapat_tidak_ada(jembatan):
    r = jembatan.ambil_rapat(jembatan.baru)
    assert r["ada_transkrip"] is False and r["peserta"] == [] and r["template_awal"] == "ringkasan-umum"
    assert jembatan.ambil_rapat(9999) is None


def test_ganti_nama_mengubah_transkrip_dan_memberi_tahu_ringkasan_lama(jembatan):
    assert jembatan.ambil_ringkasan(jembatan.lama, "notulen")["nama_berubah"] is False
    r = jembatan.atur_nama(jembatan.lama, "Pembicara 1", "Hendro")
    assert r["peserta"][1]["nama"] == "Hendro" and r["peserta"][1]["inisial"] == "H"
    assert r["segmen"][1]["nama"] == "Hendro" and r["segmen"][1]["label"] == "Pembicara 1"
    assert "Hendro" in jembatan.teks_transkrip(jembatan.lama)
    assert jembatan.ambil_ringkasan(jembatan.lama, "notulen")["nama_berubah"] is True


def test_ringkasan_ada_dan_belum_ada(jembatan):
    ada = jembatan.ambil_ringkasan(jembatan.lama, "notulen")
    assert ada["ada"] and "## Keputusan" in ada["isi"] and ada["sumber"] == "AI di laptop: qwen3.5:4b"
    assert jembatan.ambil_ringkasan(jembatan.lama, "wawancara") == {"ada": False}


def test_paket_untuk_ai_lain_berisi_perintah_dan_transkrip(jembatan):
    paket = jembatan.teks_paket(jembatan.lama, "notulen")
    assert "Undangan sudah dikirim." in paket and "## Tindak Lanjut" in paket


def test_atribut_pribadi_tidak_dibuka_ke_javascript():
    # pywebview hanya membuka nama tanpa garis bawah; jendela dan path database tidak boleh terbuka
    publik = [n for n in vars(Jembatan("a.db", "b")) if not n.startswith("_")]
    assert publik == []


def test_tombol_jendela_aman_tanpa_jendela(jembatan):
    jembatan.kecilkan()
    jembatan.perbesar(True)
    jembatan.tutup()


def test_rapat_membawa_momen_bab_rahasia_dan_centang(jembatan, tmp_path):
    from notula.penyimpanan import Bab

    simpan = Penyimpanan(tmp_path / "uji.db", tmp_path / "rekaman")
    simpan.tambah_momen(jembatan.lama, 34.0, "catatan", "Dania kirim data Jumat")
    simpan.simpan_bab(jembatan.lama, [Bab(1.0, "Undangan", "Sudah dikirim")])
    simpan.tutup()
    r = jembatan.ambil_rapat(jembatan.lama)
    assert r["momen"][0]["waktu"] == "00:34" and r["momen"][0]["teks"] == "Dania kirim data Jumat"
    assert r["bab"] == [{"waktu": "00:01", "detik": 1.0, "judul": "Undangan", "ringkas": "Sudah dikirim"}]
    assert (r["rahasia"], r["jenis"], r["asal"], r["tugas_selesai"]) == (False, "", "rekam", [])
    assert jembatan.atur_rahasia(jembatan.lama, True)["rahasia"] is True
    assert jembatan.atur_jenis(jembatan.lama, "campuran")["jenis"] == "campuran"
    assert jembatan.tandai_tugas(jembatan.lama, "Kirim data [00:34]", True) == ["kirim data"]
    assert jembatan.tandai_tugas(jembatan.lama, "Kirim data", False) == []
    json.dumps(jembatan.ambil_rapat(jembatan.lama))


def test_proses_rapat_lewat_antrean_terlihat_di_daftar_dan_halaman(tmp_path):
    from test_antrean import AIPalsu, PemisahPalsu, TranskriptorPalsu

    from notula.antrean import Antrean

    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    rid = simpan.buat_rapat("Rapat belum diproses", datetime(2026, 10, 24, 8, 0)).id
    simpan.selesaikan_rekaman(rid, 30.0)
    simpan.tutup()
    catatan = []
    antrean = Antrean(db, folder, lambda: TranskriptorPalsu(catatan), lambda: PemisahPalsu(catatan),
                      lambda: AIPalsu(catatan))
    j = Jembatan(db, folder, antrean=antrean)
    r = j.ambil_rapat(rid)
    assert r["bisa_diproses"] is True and r["proses"] is None
    p = j.proses_rapat(rid, "tatap_muka")
    assert (p["status"], p["langkah"], p["persen"], p["aktif"]) == ("menunggu", "transkrip", 0, True)
    assert j.daftar_rapat()[0]["status"] == "Menunggu antrean" and j.daftar_rapat()[0]["diproses"] is True
    assert [b["rapat_id"] for b in j.status_proses()] == [rid]
    antrean.kerjakan_satu()
    r = j.ambil_rapat(rid)
    assert r["proses"]["status"] == "selesai" and r["proses"]["persen"] == 100
    assert r["jenis"] == "tatap_muka" and r["ada_transkrip"] and r["status"] == "Ringkasan siap"
    assert r["usulan_istilah"] == ["Sinode Kupang"]
    assert [t["kode"] for t in r["templates"] if t["disarankan"]] == ["ringkasan-umum"]
    assert j.status_proses() == []
    json.dumps(r)


def test_tanpa_antrean_proses_tidak_ditawarkan(jembatan):
    assert jembatan.ambil_rapat(jembatan.baru)["bisa_diproses"] is False
    with pytest.raises(RuntimeError):
        jembatan.proses_rapat(jembatan.baru)


def test_sambutan_tampil_sekali_dan_menyimpan_nama(jembatan):
    assert jembatan.info_aplikasi()["sambutan"] is True
    assert jembatan.selesaikan_sambutan("   ")["ok"] is False
    h = jembatan.selesaikan_sambutan("  Rangga ")
    assert h["ok"] and h["pemilik"] == "Rangga" and h["sambutan"] is False
    assert jembatan.info_aplikasi()["sambutan"] is False


def test_coba_mikrofon_tanpa_merekam():
    class PencobaPalsu:
        level = puncak = 0.0

        def mulai(self, indeks):
            if indeks == 99:
                raise OSError("perangkat tidak ada")
            self.level, self.puncak = 0.3, 0.3

        def berhenti(self):
            self.level = 0.0

    j = Jembatan("a.db", "b", pencoba_mikrofon=PencobaPalsu())
    assert j.level_coba_mikrofon()["terdengar"] is False
    assert j.mulai_coba_mikrofon(None) == {"ok": True}
    assert j.level_coba_mikrofon() == {"level": 0.3, "terdengar": True}
    assert "tidak bisa dibuka" in j.mulai_coba_mikrofon(99)["pesan"]
    j.berhenti_coba_mikrofon()
    assert Jembatan("a.db", "b").mulai_coba_mikrofon()["ok"] is False


def test_jalankan_ollama_melanjutkan_rapat_tertahan(tmp_path, monkeypatch):
    from test_antrean import AIPalsu, PemisahPalsu, TranskriptorPalsu

    from notula import ai_lokal
    from notula.antrean import Antrean

    nyala = {"ai": False}

    class AIKlinik(AIPalsu):
        model = "qwen3.5:4b"
        dipanaskan = 0

        def keadaan(self):
            return "siap" if nyala["ai"] else "mati"

        def periksa_siap(self):
            if not nyala["ai"]:
                raise ai_lokal.AITidakTersedia("Ollama mati")

        def panaskan(self):
            AIKlinik.dipanaskan += 1

    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    rid = simpan.buat_rapat("Rapat", datetime(2026, 10, 25, 8, 0)).id
    simpan.selesaikan_rekaman(rid, 30.0)
    simpan.tutup()
    catatan = []
    buat_ai = lambda: AIKlinik(catatan)  # noqa: E731
    antrean = Antrean(db, folder, lambda: TranskriptorPalsu(catatan), lambda: PemisahPalsu(catatan), buat_ai)
    j = Jembatan(db, folder, antrean=antrean, buat_ai=buat_ai)
    j.proses_rapat(rid)
    antrean.kerjakan_satu()
    assert j.status_proses(rid)["status"] == "tertahan"
    assert j.periksa_ai() == {"keadaan": "mati", "model": "qwen3.5:4b"}

    def nyalakan(ai=None, **_):
        nyala["ai"] = True
        return True

    monkeypatch.setattr(ai_lokal, "jalankan_ollama", nyalakan)
    assert j.jalankan_ollama()["keadaan"] == "siap"
    assert j.status_proses(rid)["status"] == "menunggu", "rapat tertahan otomatis masuk antrean lagi"
    antrean.kerjakan_satu()
    assert j.status_proses(rid)["status"] == "selesai"
    assert [c[0] for c in catatan].count("transkrip") == 1, "transkrip tidak diulang"
    for _ in range(50):
        if AIKlinik.dipanaskan:
            break
        time.sleep(0.02)
    assert AIKlinik.dipanaskan == 1


def test_tanggal_pendek_bahasa_indonesia():
    assert tanggal_pendek(datetime(2026, 8, 17)) == "17 Agu 2026"


def test_buat_ringkasan_teks_mengalir_dan_tambah_istilah(tmp_path, monkeypatch):
    from test_antrean import AIPalsu, PemisahPalsu, TranskriptorPalsu

    from notula import glosarium
    from notula.antrean import Antrean

    kamus = tmp_path / "glosarium.txt"
    kamus.write_text("PRK | Pekan Raya Komunitas |\n", encoding="utf-8")
    monkeypatch.setattr(glosarium, "FILE_GLOSARIUM", kamus)
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    rid = simpan.buat_rapat("Rapat", datetime(2026, 10, 24, 8, 0)).id
    simpan.selesaikan_rekaman(rid, 30.0)
    simpan.tutup()
    catatan = []
    antrean = Antrean(db, folder, lambda: TranskriptorPalsu(catatan), lambda: PemisahPalsu(catatan), lambda: AIPalsu(catatan))
    j = Jembatan(db, folder, antrean=antrean)
    j.proses_rapat(rid)
    antrean.kerjakan_satu()
    r = j.ambil_rapat(rid)
    assert r["bab"][0]["judul"] == "Undangan" and r["usulan_istilah"] == ["Sinode Kupang"]
    p = j.buat_ringkasan(rid, "wawancara")
    assert (p["langkah"], p["template"], p["aktif"]) == ("ringkas", "wawancara", True)
    assert j.teks_sementara(rid) == ""
    antrean.kerjakan_satu()
    assert j.ambil_ringkasan(rid, "wawancara")["ada"] is True
    h = j.tambah_istilah(rid, "Sinode Kupang")
    assert h == {"ok": True, "ditambah": True, "istilah": "Sinode Kupang"}
    assert "Sinode Kupang | |" in kamus.read_text(encoding="utf-8")
    assert j.ambil_rapat(rid)["usulan_istilah"] == [], "usulan yang sudah masuk kamus hilang dari daftar"
    assert j.tambah_istilah(rid, "Sinode Kupang")["ditambah"] is False, "tidak ditambah dua kali"
    assert j.tambah_istilah(rid, "  ")["ok"] is False


def test_titik_baru_dan_bar_kemajuan_di_daftar_rapat_lalu_catatan_awan_bisa_ditutup(tmp_path):
    from test_antrean import AIPalsu, PemisahPalsu, TranskriptorPalsu

    from notula.antrean import Antrean

    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    rid = simpan.buat_rapat("Rapat", datetime(2026, 10, 24, 8, 0)).id
    simpan.selesaikan_rekaman(rid, 30.0)
    simpan.tutup()
    catatan = []
    antrean = Antrean(db, folder, lambda: TranskriptorPalsu(catatan), lambda: PemisahPalsu(catatan), lambda: AIPalsu(catatan))
    j = Jembatan(db, folder, antrean=antrean)
    j.proses_rapat(rid)
    assert j.daftar_rapat()[0]["diproses"] and j.daftar_rapat()[0]["persen"] == 0 and not j.daftar_rapat()[0]["baru"]
    antrean.kerjakan_satu()
    d = j.daftar_rapat()[0]
    assert d["baru"] is True and d["persen"] == 100, "selesai tetapi belum dibuka: titik hijau"
    assert j.tandai_dilihat(rid) and j.daftar_rapat()[0]["baru"] is False, "sudah dibuka: titik hilang"
    antrean.tambah(rid, dari="ringkas", template="wawancara")
    antrean.kerjakan_satu()
    assert j.daftar_rapat()[0]["baru"] is True, "ringkasan baru selesai lagi: titik muncul lagi"
    simpan = Penyimpanan(db, folder)
    simpan.perbarui_antrean(rid, hasil={"catatan_awan": "Gemini gagal (kuota)."})
    simpan.tutup()
    assert j.ambil_rapat(rid)["catatan_awan"] == "Gemini gagal (kuota)."
    assert j.tutup_catatan_awan(rid) and j.ambil_rapat(rid)["catatan_awan"] == ""
    json.dumps(j.daftar_rapat())


def test_lepaskan_ai_ditolak_saat_ada_proses(jembatan, monkeypatch):
    dilepas = []

    class AIPalsu:
        def lepaskan(self):
            dilepas.append(1)
            return True

    jembatan._buat_ai = AIPalsu
    assert jembatan.lepaskan_ai() == {"ok": True, "pesan": "AI dilepas dari memori."}
    assert dilepas == [1]
    monkeypatch.setattr("notula.penyimpanan.Penyimpanan.ambil_antrean", lambda self: [{"status": "berjalan"}])
    hasil = jembatan.lepaskan_ai()
    assert hasil["ok"] is False and dilepas == [1]
