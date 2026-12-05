"""Antrean kerja: setiap rapat dikerjakan berurutan, transkrip, pisah pembicara, lalu ringkasan.

Seperti loket bank: rapat mengambil nomor (baris di tabel `antrean`), lalu satu petugas di
latar belakang melayani satu rapat sampai selesai sebelum rapat berikutnya. Karena nomor dan
langkahnya tersimpan di database, pekerjaan yang terputus (aplikasi ditutup, laptop mati)
dilanjutkan dari langkah yang sama saat aplikasi dibuka lagi.

Status satu rapat di antrean:
    menunggu    belum dikerjakan
    berjalan    sedang dikerjakan petugas
    selesai     semua langkah beres
    tertahan    AI di laptop belum siap (Ollama mati atau model belum ada); transkrip tetap tersimpan
    gagal       langkah gagal karena hal lain; bisa diulang dari langkah itu
    dibatalkan  dihentikan pengguna; bisa diulang dari langkah itu
"""

import threading
import time
import traceback

from notula import pengaturan
from notula.ai_lokal import AITidakTersedia
from notula.ai_lokal import Dibatalkan as DibatalkanAI
from notula.penyimpanan import Penyimpanan
from notula.pembicara import JENIS_CAMPURAN
from notula.pemakaian import bungkus
from notula.ringkasan import buat_bab, buat_ringkasan, sarankan_template, usulkan_istilah
from notula.template import ALIAS, ambil_template
from notula.transkripsi import Dibatalkan as DibatalkanTranskrip

LANGKAH = ("transkrip", "pisah", "ringkas")
# Bagian dari keseluruhan proses untuk tiap langkah, dipakai menghitung persen di layar
BOBOT = {"transkrip": (0.0, 0.70), "pisah": (0.70, 0.80), "ringkas": (0.80, 1.0)}
NAMA_LANGKAH = {"transkrip": "Mentranskrip suara", "pisah": "Memisahkan pembicara",
                "ringkas": "Membuat ringkasan", "selesai": "Selesai"}
AKTIF = ("menunggu", "berjalan")
PERKIRAAN_POTONGAN = 700


class Dihentikan(Exception):
    """Pekerjaan dihentikan karena pengguna membatalkan atau aplikasi ditutup."""


def persen(baris):
    """Persen keseluruhan untuk satu baris antrean (0 sampai 100)."""
    if baris is None:
        return 0
    if baris["langkah"] == "selesai":
        return 100
    awal, akhir = BOBOT[baris["langkah"]]
    return round((awal + (akhir - awal) * min(max(baris["kemajuan"], 0.0), 1.0)) * 100)


class Antrean:
    def __init__(self, path_db, folder_rekaman, buat_transkriptor, buat_pemisah, buat_ai, saat_berubah=None):
        self.path_db = path_db
        self.folder_rekaman = folder_rekaman
        self.buat_transkriptor = buat_transkriptor
        self.buat_pemisah = buat_pemisah
        self.buat_ai = buat_ai
        self.saat_berubah = saat_berubah or (lambda rapat_id: None)
        self._bangun = threading.Event()
        self._berhenti = threading.Event()
        self._batal = set()  # rapat yang diminta batal saat sedang berjalan
        self._teks = {}  # teks ringkasan yang sedang ditulis AI, per rapat (tampil langsung di layar)
        self._kunci = threading.Lock()
        self._petugas = None

    # Dipanggil dari tampilan (jembatan)

    def _buka(self):
        return Penyimpanan(self.path_db, self.folder_rekaman)

    def tambah(self, rapat_id, jenis="", dari="transkrip", template=None):
        if dari not in LANGKAH:
            raise ValueError(f"langkah tidak dikenal: {dari}")
        if template is not None and ambil_template(template) is None:
            raise ValueError(f"template tidak dikenal: {template}")
        simpan = self._buka()
        try:
            if simpan.ambil_rapat(rapat_id) is None:
                raise ValueError(f"rapat {rapat_id} tidak ada")
            if jenis:
                simpan.atur_jenis(rapat_id, jenis)
            simpan.antre(rapat_id, dari, jenis, template)
        finally:
            simpan.tutup()
        with self._kunci:
            self._batal.discard(rapat_id)
        self.saat_berubah(rapat_id)
        self._bangun.set()

    def batalkan(self, rapat_id):
        simpan = self._buka()
        try:
            baris = simpan.ambil_antrean(rapat_id)
            if baris and baris["status"] == "menunggu":
                simpan.perbarui_antrean(rapat_id, status="dibatalkan", pesan="Dibatalkan sebelum dimulai")
            elif baris and baris["status"] == "berjalan":
                with self._kunci:
                    self._batal.add(rapat_id)
        finally:
            simpan.tutup()
        self.saat_berubah(rapat_id)

    def ulangi(self, rapat_id):
        """Masukkan lagi rapat yang gagal, tertahan, atau dibatalkan, mulai dari langkah yang belum beres."""
        simpan = self._buka()
        try:
            baris = simpan.ambil_antrean(rapat_id)
            if baris is None or baris["status"] in AKTIF or baris["langkah"] == "selesai":
                return False
            simpan.antre(rapat_id, baris["langkah"], baris["hasil"].get("jenis", ""),
                         baris["hasil"].get("template_pilihan"))
        finally:
            simpan.tutup()
        self.saat_berubah(rapat_id)
        self._bangun.set()
        return True

    def teks_sementara(self, rapat_id):
        """Ringkasan yang sedang ditulis AI saat ini (kosong bila tidak sedang menulis)."""
        with self._kunci:
            return self._teks.get(rapat_id, "")

    def status(self, rapat_id=None):
        simpan = self._buka()
        try:
            return simpan.ambil_antrean(rapat_id)
        finally:
            simpan.tutup()

    # Petugas latar belakang

    def mulai(self):
        """Pulihkan pekerjaan yang terputus, lalu jalankan petugas di thread latar belakang."""
        simpan = self._buka()
        try:
            simpan.pulihkan_antrean()
        finally:
            simpan.tutup()
        self._berhenti.clear()
        self._petugas = threading.Thread(target=self._putaran, name="petugas-antrean", daemon=True)
        self._petugas.start()
        self._bangun.set()

    def berhenti(self, tunggu=30):
        """Hentikan petugas. Pekerjaan yang sedang berjalan ditandai menunggu lagi supaya dilanjutkan nanti."""
        self._berhenti.set()
        self._bangun.set()
        if self._petugas is not None:
            self._petugas.join(tunggu)
            self._petugas = None

    def _putaran(self):
        while not self._berhenti.is_set():
            if not self.kerjakan_satu():
                self._bangun.wait(2)
                self._bangun.clear()

    def kerjakan_satu(self):
        """Kerjakan satu rapat dari antrean sampai selesai atau berhenti. False bila antrean kosong."""
        simpan = self._buka()
        try:
            rapat_id = simpan.antrean_berikut()
            if rapat_id is None:
                return False
            self._kerjakan(simpan, rapat_id)
            return True
        finally:
            simpan.tutup()

    def _kerjakan(self, simpan, rapat_id):
        baris = simpan.ambil_antrean(rapat_id)
        langkah = baris["langkah"]
        while langkah in LANGKAH:
            simpan.perbarui_antrean(rapat_id, langkah=langkah, status="berjalan", kemajuan=0, pesan="")
            self.saat_berubah(rapat_id)
            try:
                getattr(self, f"_langkah_{langkah}")(simpan, rapat_id)
            except (Dihentikan, DibatalkanTranskrip, DibatalkanAI):
                if self._berhenti.is_set():
                    # Aplikasi ditutup: lanjutkan dari langkah ini saat dibuka lagi
                    simpan.perbarui_antrean(rapat_id, status="menunggu", kemajuan=0,
                                            pesan="Dilanjutkan setelah aplikasi dibuka kembali")
                else:
                    simpan.perbarui_antrean(rapat_id, status="dibatalkan", pesan="Dibatalkan pengguna")
                with self._kunci:
                    self._batal.discard(rapat_id)
                self.saat_berubah(rapat_id)
                return
            except AITidakTersedia as e:
                simpan.perbarui_antrean(rapat_id, status="tertahan", pesan=str(e))
                self.saat_berubah(rapat_id)
                return
            except Exception as e:  # catat lalu lanjut ke rapat berikutnya, jangan sampai petugas mati
                traceback.print_exc()
                simpan.perbarui_antrean(rapat_id, status="gagal", pesan=f"{type(e).__name__}: {e}")
                self.saat_berubah(rapat_id)
                return
            langkah = LANGKAH[LANGKAH.index(langkah) + 1] if langkah != LANGKAH[-1] else "selesai"
        simpan.perbarui_antrean(rapat_id, langkah="selesai", status="selesai", kemajuan=1, pesan="")
        self.saat_berubah(rapat_id)

    def _pengamat(self, simpan, rapat_id):
        """Fungsi kemajuan dan batal untuk satu langkah; kemajuan disimpan paling sering tiap 2%."""
        terakhir = [-1.0]

        def kemajuan(fraksi):
            if fraksi - terakhir[0] >= 0.02 or fraksi >= 1:
                terakhir[0] = fraksi
                simpan.perbarui_antrean(rapat_id, kemajuan=float(fraksi))
                self.saat_berubah(rapat_id)

        def batal():
            with self._kunci:
                diminta = rapat_id in self._batal
            return diminta or self._berhenti.is_set()

        return kemajuan, batal

    def _periksa_batal(self, batal):
        if batal():
            raise Dihentikan()

    def _langkah_transkrip(self, simpan, rapat_id):
        kemajuan, batal = self._pengamat(simpan, rapat_id)
        transkriptor = self.buat_transkriptor()
        if simpan.ambil_rapat(rapat_id).rahasia and hasattr(transkriptor, "hanya_lokal"):
            transkriptor.hanya_lokal()  # rapat Rahasia: suara tidak pernah ke awan
        # Mesin yang akan dipakai ditulis sebelum mulai, supaya kartu proses menyebut yang benar selama berjalan
        awal_awan = bool(getattr(transkriptor, "memakai_awan", False))
        nama_awan = getattr(transkriptor, "nama_layanan", "") if awal_awan else ""
        simpan.perbarui_antrean(rapat_id, hasil={"mesin_transkrip": {"mesin": "awan" if awal_awan else "lokal", "nama": nama_awan}})
        mulai = time.monotonic()
        transkriptor.transkrip_rapat(simpan, rapat_id, kemajuan=kemajuan, batal=batal)
        # Waktu dinding (kedua jalur berjalan bersamaan, jadi tidak dijumlah) dan mesin yang benar-benar mengerjakan
        simpan.perbarui_antrean(rapat_id, hasil={
            "detik_transkrip": round(time.monotonic() - mulai),
            "mesin_transkrip": {"mesin": self._mesin_akhir(transkriptor, awal_awan), "nama": nama_awan}})
        catatan = getattr(transkriptor, "catatan_awan", "")
        if catatan:
            simpan.perbarui_antrean(rapat_id, hasil={"catatan_awan": catatan})
        kerja = getattr(transkriptor, "ringkasan_kerja", None)
        if kerja:  # detik per jalur dan asal hasilnya (awan, laptop, titik simpan): bahan ukur untuk benchmark
            simpan.perbarui_antrean(rapat_id, hasil={"waktu_transkrip": kerja})
        tidak_muat = getattr(transkriptor, "petunjuk_tidak_muat", [])
        if tidak_muat:
            simpan.perbarui_antrean(rapat_id, hasil={"petunjuk_tidak_muat": len(tidak_muat)})

    @staticmethod
    def _mesin_akhir(transkriptor, awal_awan):
        """'awan', 'lokal', 'cadangan' (awan gagal, semuanya dikerjakan Whisper) atau 'sebagian' (awan lalu pindah di tengah jalan)."""
        if not awal_awan:
            return "lokal"
        kerja = (getattr(transkriptor, "ringkasan_kerja", None) or {}).values()
        awan = sum(j.get("potongan_awan", 0) for j in kerja)
        if not getattr(transkriptor, "catatan_awan", ""):
            return "awan"
        return "sebagian" if awan > 0 else "cadangan"

    def _langkah_pisah(self, simpan, rapat_id):
        kemajuan, batal = self._pengamat(simpan, rapat_id)
        self._periksa_batal(batal)
        if not simpan.ambil_segmen(rapat_id):
            return  # tidak ada ucapan: tidak ada yang dipisahkan
        rapat = simpan.ambil_rapat(rapat_id)
        jenis = rapat.jenis or JENIS_CAMPURAN
        self.buat_pemisah().pisahkan_rapat(simpan, rapat_id, jenis)
        try:  # tebakan nama dari isi transkrip: tambahan, tidak boleh menggagalkan proses
            simpan.tebak_nama(rapat_id)
        except Exception:
            traceback.print_exc()
        kemajuan(1.0)

    def _langkah_ringkas(self, simpan, rapat_id):
        kemajuan, batal = self._pengamat(simpan, rapat_id)
        segmen = simpan.segmen_bernama(rapat_id)
        if not segmen:
            simpan.perbarui_antrean(rapat_id, hasil={"catatan": "Tidak ada ucapan, ringkasan tidak dibuat"})
            return
        ai = bungkus(self.buat_ai())
        try:
            self._ringkas_dengan(simpan, rapat_id, ai, kemajuan, batal)
        finally:  # token yang sudah terpakai tetap dicatat walau pekerjaan gagal atau dibatalkan
            simpan.catat_pemakaian(rapat_id, ai.kosongkan())

    def _ringkas_dengan(self, simpan, rapat_id, ai, kemajuan, batal):
        segmen = simpan.segmen_bernama(rapat_id)
        # Rapat Rahasia tidak pernah ke awan: dikunci di sini, sebelum ada panggilan apa pun ke AI
        if simpan.ambil_rapat(rapat_id).rahasia and hasattr(ai, "hanya_lokal"):
            ai.hanya_lokal()
        ai.periksa_siap()
        self._periksa_batal(batal)
        pilihan = (simpan.ambil_antrean(rapat_id) or {}).get("hasil", {}).get("template_pilihan")
        saran = None
        if pilihan:
            kode = pilihan  # dibuat dari tampilan dengan template pilihan pengguna
        else:
            # Proses otomatis setelah Stop: template saran AI, cadangannya template bawaan dari Pengaturan
            bawaan = pengaturan.baca()["template_bawaan"]
            kode = ALIAS.get(bawaan, bawaan)
            try:
                saran = sarankan_template(ai, segmen)
            except AITidakTersedia:
                raise
            except Exception:
                saran = None
            if saran and ambil_template(saran):
                kode = saran
        kemajuan(0.05)
        self._periksa_batal(batal)
        template = ambil_template(kode)

        def aliran(potongan):
            with self._kunci:
                self._teks[rapat_id] = "" if potongan is None else self._teks.get(rapat_id, "") + potongan

        try:
            # AI melaporkan jumlah potongan teks yang sudah ditulis; ringkasan biasanya sekitar 700 potongan
            hasil = buat_ringkasan(ai, simpan.ambil_rapat(rapat_id), segmen, template, batal=batal,
                                   momen=simpan.ambil_momen(rapat_id), aliran=aliran,
                                   kemajuan=lambda n: kemajuan(0.05 + 0.7 * min(n / PERKIRAAN_POTONGAN, 1.0)))
        finally:
            with self._kunci:
                self._teks.pop(rapat_id, None)
        simpan.simpan_ringkasan(rapat_id, template.kode, hasil.teks, hasil.model, hasil.masalah)
        kemajuan(0.75)
        self._periksa_batal(batal)
        # Bab rapat: dibuat sekali per rapat (ringkasan ulang dengan template lain tidak mengubahnya)
        if not pilihan or not simpan.ambil_bab(rapat_id):
            try:
                bab = buat_bab(ai, segmen, batal=batal)
            except DibatalkanAI:
                raise
            except AITidakTersedia:
                # Ringkasan sudah tersimpan. Bila yang gagal AI awan (dan AI laptop juga mati), jangan menahan seluruh
                # rapat: bab dibuat nanti lewat "Buat ulang". Untuk AI laptop biasa tetap ditahan seperti semula.
                if not getattr(ai, "catatan", ""):
                    raise
                bab = []
            except Exception:
                bab = []
            if bab:
                simpan.simpan_bab(rapat_id, bab)
        kemajuan(0.85)
        self._periksa_batal(batal)
        # dilihat=False: titik "baru" di daftar rapat sampai pemakai membuka rapat ini
        tambahan = {"template": template.kode, "detik_ringkasan": round(hasil.detik), "dilihat": False}
        if not pilihan:
            try:
                usulan = usulkan_istilah(ai, segmen)
            except DibatalkanAI:
                raise
            except AITidakTersedia:
                if not getattr(ai, "catatan", ""):
                    raise
                usulan = []
            except Exception:
                usulan = []
            tambahan.update(saran_template=saran, usulan_istilah=usulan)
        if getattr(ai, "catatan", ""):
            tambahan["catatan_awan"] = ai.catatan  # awan gagal di salah satu langkah; alasannya ditampilkan di halaman rapat
        simpan.perbarui_antrean(rapat_id, hasil=tambahan)
        kemajuan(1.0)
