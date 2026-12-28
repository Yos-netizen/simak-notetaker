"""Jembatan antara tampilan web (JavaScript) dan kode Python Simak.

pywebview membuka setiap method publik kelas `Jembatan` untuk JavaScript sebagai
`window.pywebview.api.nama_method(...)`, yang hasilnya berupa Promise. Semua nilai yang
dikembalikan harus bisa diubah ke JSON: dict, list, str, angka, bool, None.

Atribut berawalan garis bawah tidak dibuka ke JavaScript. Karena pywebview bisa memanggil
method dari thread mana pun, setiap panggilan membuka koneksi database sendiri.
"""

import base64
import difflib
import os
import re
import shutil
import subprocess
import tempfile
import webbrowser
import threading
from datetime import datetime, timedelta
from pathlib import Path

from notula import ai_lokal, banding_mesin, identitas, perangkat, unduh, ekspor, glosarium, impor, lokasi, mesin_openvino, pengaturan, penyedia, putar
from notula import kunci as brankas
from notula.antrean import AKTIF, NAMA_LANGKAH, persen
from notula import data_pindah, mindmap, notulen_lengkap, paket_hp, transkrip_awan
from notula.transkrip_awan import BAHASA_DEEPGRAM, SUARA
from notula.layanan import (LAYANAN, LAYANAN_SUARA, POLA_MODEL_AWAN, alamat_layanan, alamat_lainnya_valid, info_suara,
                            model_layanan, model_usang, nama_layanan)
from notula.glosarium import tambah_istilah
from notula.jembatan_integrasi import IntegrasiMixin
from notula.notulen import susun_paket
from notula.perekam import NAMA_MIKROFON, NAMA_SISTEM, berkas_audio, file_audio, perbaiki_opus, perbaiki_wav
from notula.pemakaian import bungkus
from notula.periksa import periksa
from notula.ringkasan import koreksi_ringkasan
from notula.penyimpanan import STATUS_DIREKAM, STATUS_DITRANSKRIP, STATUS_MEREKAM, Penyimpanan, ke_recycle_bin, pecah_kata_cari
from notula.template import ALIAS, ambil_template, daftar_template
from notula.transkripsi import jam, jumlah_thread, teks_berlabel

NAMA_APLIKASI = "Simak"
VERSI = "0.17.0"
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
# Token pembicara-1 sampai pembicara-8 di Design System Simak (terbaca di atas kartu dan stabilo);
# diulang bila pembicara lebih dari delapan
WARNA_PEMBICARA = ["#1F2937", "#9A4507", "#1A6B3D", "#7B3FB3", "#C0263D", "#0B6A6D", "#6B4E2E", "#46505A"]
AMBANG_TERDENGAR = 0.05  # puncak suara di atas ini berarti mikrofon menangkap ucapan
GB_PER_JAM_REKAM = 1.4  # dua jalur WAV stereo 48 kHz selama satu jam (pengaturan "rekam_wav")
GB_PER_JAM_OPUS = 0.05  # dua jalur Opus 32 kbps selama satu jam, sekitar 0,03 GB dibulatkan ke atas
# Pengaturan yang boleh diubah dari halaman Pengaturan, dengan contoh jenis nilainya
BOLEH_DIATUR = {"nama_pemilik": "", "model_ai": "", "model_whisper": "", "template_bawaan": "",
                "proses_otomatis": True, "mode_cepat": False, "ukuran_huruf": "", "kepadatan": "", "warna_aksen": "", "lebar_transkrip": "", "gaya": "", "kurangi_efek": False,
                "jendela_mini": True, "skala_tampilan": 1.0, "tema": "", "model_gemini": "", "rekam_wav": False, "mesin_transkrip": "cpu"}
TEMA = ("terang", "gelap", "ikut")
PILIHAN_MESIN = ("cpu", "otomatis", "openvino-gpu")  # openvino-cpu hanya lewat berkas pengaturan: tidak lebih cepat dari faster-whisper di CPU
PILIHAN_TAMPILAN = {"ukuran_huruf": ("kecil", "normal", "besar"), "kepadatan": ("nyaman", "ringkas"),
                    "warna_aksen": ("biru", "teal", "indigo", "hitam", "amber", "oranye", "hijau"), "lebar_transkrip": ("normal", "lebar"),
                    "gaya": ("bersih", "gradien")}


# File sementara Simak (salinan uji) di folder Temp Windows; cadangan database yang disimpan
FOLDER_SEMENTARA = tempfile.gettempdir()
POLA_SEMENTARA = "simak-uji-*"
SIMPAN_CADANGAN = 3


PESAN_SELESAI = {"selesai": "Ringkasan siap", "tertahan": "Ringkasan tertahan: AI belum siap",
                 "gagal": "Proses rapat gagal"}

SKRIP_PEMBERITAHUAN = """
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$x = $t.GetElementsByTagName('text')
$x.Item(0).AppendChild($t.CreateTextNode($env:SIMAK_JUDUL)) > $null
$x.Item(1).AppendChild($t.CreateTextNode($env:SIMAK_ISI)) > $null
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:SIMAK_AUMID).Show([Windows.UI.Notifications.ToastNotification]::new($t))
"""
ISI_RAHASIA = "Rapat bertanda Rahasia. Buka Simak untuk melihatnya."  # judul rapat Rahasia tidak boleh muncul di layar atau riwayat notifikasi


def beri_tahu_windows(judul, isi, popen=subprocess.Popen):
    """Pemberitahuan di pojok kanan bawah Windows atas nama Simak (identitas di notula/identitas.py).

    Teksnya dikirim lewat variabel lingkungan, bukan disisipkan ke baris perintah: judul rapat yang memuat spasi, tanda
    kutip, atau karakter khusus PowerShell tidak boleh terpotong atau dijalankan sebagai perintah."""
    kode = base64.b64encode(SKRIP_PEMBERITAHUAN.encode("utf-16-le")).decode("ascii")
    try:
        popen(["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-EncodedCommand", kode],
              env={**os.environ, "SIMAK_JUDUL": judul, "SIMAK_ISI": isi, "SIMAK_AUMID": identitas.AUMID},
              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        pass  # pemberitahuan hanya tambahan; proses rapat tetap berjalan


def usulan_kamus(lama, baru):
    """Bila pembetulan mengganti satu istilah pendek (paling banyak 4 kata), usulkan istilah itu untuk kamus."""
    a, b = lama.split(), baru.split()
    ganti = [op for op in difflib.SequenceMatcher(None, [k.lower() for k in a], [k.lower() for k in b]).get_opcodes()
             if op[0] != "equal"]
    if len(ganti) != 1 or ganti[0][0] != "replace":
        return None
    _, i1, i2, j1, j2 = ganti[0]
    # Nama yang sebagian katanya sudah benar ("sinot Kupang" menjadi "Sinode Kupang"): ikutkan kata berhuruf
    # besar di sebelahnya supaya yang masuk kamus nama lengkapnya
    while j2 < len(b) and i2 < len(a) and b[j2][:1].isupper():
        i2, j2 = i2 + 1, j2 + 1
    while j1 > 0 and i1 > 0 and b[j1 - 1][:1].isupper():
        i1, j1 = i1 - 1, j1 - 1
    benar = " ".join(b[j1:j2]).strip(".,;:!?")
    salah = " ".join(a[i1:i2]).strip(".,;:!?")
    if not benar or j2 - j1 > 4 or benar.lower() == salah.lower():
        return None
    try:
        sudah = {k.lower() for i in glosarium.baca_glosarium() for k in [i.benar, *i.salah]}
    except FileNotFoundError:
        sudah = set()
    return None if benar.lower() in sudah else {"benar": benar, "salah": salah}


def nama_sumber(model):
    """Siapa yang menyusun ringkasan, untuk label di halaman rapat."""
    if model == "tempel":
        return "ditempel dari AI lain"
    if str(model).startswith("awan:"):  # awan:<layanan>:<model>
        _, kode, nama = str(model).split(":", 2)
        return f"{nama_layanan(kode)} di awan: {nama}"
    if str(model).startswith("gemini"):
        return f"Gemini di awan (Google): {model}"
    return f"AI di laptop: {model}"


def nama_mesin_transkrip(info):
    """Label mesin transkrip untuk layar, dari catatan antrean. None bila rapat lama tanpa catatan: tidak ditebak."""
    if not info:
        return None
    mesin, nama = info.get("mesin"), info.get("nama") or "awan"
    return {"awan": f"{nama} (awan)", "lokal": "Whisper (laptop)",
            "cadangan": f"Whisper (laptop, cadangan karena {nama} gagal)",
            "sebagian": f"{nama} (awan), sisanya Whisper (laptop)"}.get(mesin)


def format_lama(detik):
    """'2 menit 10 detik' untuk keterangan lama proses."""
    detik = max(0, int(round(detik)))
    if detik < 60:
        return f"{detik} detik"
    menit, sisa = divmod(detik, 60)
    return f"{menit} menit {sisa} detik" if sisa else f"{menit} menit"


def ukuran_mb(paths):
    """Total ukuran file dan folder dalam MB (satu angka di belakang koma)."""
    total = 0
    for p in paths:
        p = Path(p)
        if p.is_file():
            total += p.stat().st_size
        elif p.is_dir():
            total += sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    return round(total / 1e6, 1)


def cuplikan(teks, kata, lebar=50):
    """Potongan kalimat di sekitar kata yang dicari, untuk hasil pencarian."""
    i = teks.lower().find(kata.lower())
    if i < 0 or len(teks) <= lebar * 2:
        return teks
    awal, akhir = max(0, i - lebar), min(len(teks), i + len(kata) + lebar)
    return ("…" if awal else "") + teks[awal:akhir].strip() + ("…" if akhir < len(teks) else "")
NAMA_STATUS = {
    STATUS_MEREKAM: "Sedang merekam",
    STATUS_DIREKAM: "Belum ditranskrip",
    STATUS_DITRANSKRIP: "Belum diringkas",
}


def tanggal_pendek(waktu):
    return f"{waktu.day} {BULAN[waktu.month - 1]} {waktu.year}"


def satu_kalimat(simpan, rapat_id, kode_ringkasan, panjang=140):
    """Kalimat isi pertama dari ringkasan terbaru, tanpa tanda Markdown, untuk baris di Beranda."""
    tersimpan = simpan.ambil_ringkasan(rapat_id, kode_ringkasan[0])
    if not tersimpan:
        return ""
    for baris in tersimpan["isi"].splitlines():
        teks = baris.strip()
        if not teks or teks[0] in "#|":
            continue
        teks = teks.lstrip("-*•> ").replace("**", "").replace("`", "").strip()
        if len(teks) < 12:
            continue
        akhir = teks.find(". ")
        if 0 < akhir < panjang:
            return teks[:akhir + 1]
        return teks if len(teks) <= panjang else teks[:panjang - 1].rstrip() + "…"
    return ""


def inisial(nama):
    return (nama.strip()[:1] or "?").upper()


def keterangan_proses(baris):
    """Ringkasan satu baris antrean untuk tampilan, atau None bila rapat tidak di antrean."""
    if baris is None:
        return None
    return {
        "status": baris["status"], "langkah": baris["langkah"],
        "nama_langkah": NAMA_LANGKAH.get(baris["langkah"], baris["langkah"]),
        "persen": persen(baris), "pesan": baris["pesan"], "aktif": baris["status"] in AKTIF,
        "template": baris["hasil"].get("template_pilihan"),
        "mesin_transkrip": nama_mesin_transkrip(baris["hasil"].get("mesin_transkrip")),
    }


class Jembatan(IntegrasiMixin):
    def __init__(self, path_db=lokasi.DATABASE, folder_rekaman=lokasi.REKAMAN, antrean=None,
                 perekam=None, daftar_mikrofon=None, buat_ai=None, pencoba_mikrofon=None,
                 buang_berkas=None, beri_tahu=None):
        self._path_db = path_db
        self._folder_rekaman = folder_rekaman
        self._antrean = antrean
        self._perekam = perekam
        self._sumber_mikrofon = daftar_mikrofon
        self._buat_ai = buat_ai or ai_lokal.AILokal
        self._pengunduh = unduh.Pengunduh(saat_selesai=self._lanjutkan_tertahan)
        self._pengunduh_mesin = unduh.Pengunduh(daftar=unduh.daftar_berkas_openvino)  # model mesin cepat, terpisah dari model bawaan
        self._perangkat_mesin = None
        self._koreksi = {"aktif": False, "rapat_id": None, "kode": "", "usulan": None, "perubahan": [], "masalah_baru": [],
                         "galat": "", "teks": ""}
        self._batal_koreksi = threading.Event()
        self._siapkan_integrasi()
        self._uji_mesin = {"aktif": False, "tahap": "", "hasil": None, "durasi": 0.0, "galat": ""}
        self._pencoba = pencoba_mikrofon
        self._buang = buang_berkas or ke_recycle_bin  # tes memakai pengganti supaya Recycle Bin tidak terisi
        self._beri_tahu_windows = beri_tahu or beri_tahu_windows
        self._sudah_diberi_tahu = {}
        self._rapat_direkam = None
        self._kunci_rekam = threading.Lock()
        self._jendela = None  # diisi jalankan_simak setelah jendela dibuat
        # Diisi jalankan_simak: membuka, menutup, menciutkan (pil REC), dan melebarkan jendela mini saat merekam
        self._buka_mini = None
        self._tutup_mini = None
        self._ciutkan_mini = None
        self._lebarkan_mini = None

    def _buka(self):
        return Penyimpanan(self._path_db, self._folder_rekaman)

    def _status(self, simpan, rapat, baris=None):
        if baris and baris["status"] == "berjalan":
            return f"Diproses {persen(baris)}%", False
        if baris and baris["status"] == "menunggu":
            return "Menunggu antrean", False
        if baris and baris["status"] == "tertahan":
            return "Ringkasan tertahan", False
        if baris and baris["status"] == "gagal":
            return "Proses gagal", False
        if rapat.status == STATUS_DITRANSKRIP and simpan.daftar_ringkasan(rapat.id):
            return "Ringkasan siap", True
        return NAMA_STATUS.get(rapat.status, rapat.status), False

    # Aplikasi

    def info_aplikasi(self):
        atur = pengaturan.baca()
        return {"nama": NAMA_APLIKASI, "versi": VERSI, "pemilik": atur["nama_pemilik"],
                "sambutan": not atur.get("sambutan_selesai"), "skala": atur.get("skala_tampilan", 1.0),
                "tema": atur.get("tema", "ikut"), "tampilan": self._tampilan(atur)}

    @staticmethod
    def _tampilan(atur):
        """Pengaturan tampilan yang dipakai halaman sejak dimuat; nilai asing kembali ke bawaan."""
        hasil = {k: (atur.get(k) if atur.get(k) in daftar else daftar[0 if k not in ("ukuran_huruf",) else 1])
                 for k, daftar in PILIHAN_TAMPILAN.items()}
        hasil["kurangi_efek"] = bool(atur.get("kurangi_efek"))
        return hasil

    # Sambutan pertama kali dan kesehatan AI

    def selesaikan_sambutan(self, nama):
        nama = (nama or "").strip()
        if not nama:
            return {"ok": False, "pesan": "Nama belum diisi."}
        pengaturan.simpan({"nama_pemilik": nama[:40], "sambutan_selesai": True})
        return dict(self.info_aplikasi(), ok=True)

    def mulai_coba_mikrofon(self, indeks_mikrofon=None):
        if self._pencoba is None:
            return {"ok": False, "pesan": "Mikrofon tidak bisa dicoba di sini."}
        try:
            self._pencoba.mulai(indeks_mikrofon)
        except Exception as e:  # mikrofon dicabut atau diblokir Windows
            return {"ok": False, "pesan": f"Mikrofon tidak bisa dibuka: {e}"}
        return {"ok": True}

    def level_coba_mikrofon(self):
        p = self._pencoba
        if p is None:
            return {"level": 0.0, "terdengar": False}
        return {"level": round(p.level, 3), "terdengar": p.puncak >= AMBANG_TERDENGAR}

    def berhenti_coba_mikrofon(self):
        if self._pencoba is not None:
            self._pencoba.berhenti()

    def periksa_ai(self):
        """Keadaan AI di laptop: 'siap', 'mati' (Ollama tidak berjalan), atau 'model' (model belum diunduh)."""
        ai = self._buat_ai()
        return {"keadaan": ai.keadaan(), "model": ai.model}

    def jalankan_ollama(self):
        """Tombol Jalankan Ollama: buka Ollama, lalu lanjutkan rapat yang tertahan."""
        ai_lokal.jalankan_ollama(ai=self._buat_ai())
        hasil = self.periksa_ai()
        if hasil["keadaan"] == "siap":
            self._siapkan_ai()
        return hasil

    # ---------- model suara: diunduh sendiri oleh pemakai, setelah memberi izin ----------

    def status_unduh(self):
        """Apa yang belum diunduh, dari alamat mana, dan kemajuan unduhan yang sedang berjalan."""
        return dict(unduh.keadaan(), **{"unduhan": self._pengunduh.status()})

    def mulai_unduh(self):
        """Dipanggil hanya dari tombol Unduh. Rapat yang tertahan karena model dilanjutkan setelah selesai."""
        return {"ok": self._pengunduh.mulai()}

    def batal_unduh(self):
        self._pengunduh.batal()
        return {"ok": True}

    def _lanjutkan_tertahan(self):
        if self._antrean is None:
            return
        simpan = self._buka()
        try:
            tertahan = [b["rapat_id"] for b in simpan.ambil_antrean() if b["status"] == "tertahan"]
        finally:
            simpan.tutup()
        for rapat_id in tertahan:
            self._antrean.ulangi(rapat_id)

    def uji_notifikasi(self):
        """Satu pemberitahuan contoh, hanya bila pemakai menekan Uji notifikasi di Pengaturan."""
        self._beri_tahu_windows("Notifikasi Simak berfungsi", "Beginilah Simak memberi tahu saat ringkasan selesai.")
        return {"ok": True, "pesan": "Notifikasi uji dikirim ke Windows. Bila tidak muncul, periksa Pengaturan Windows > Sistem > Notifikasi dan mode Jangan ganggu."}

    def lepaskan_ai(self):
        """Tombol Lepaskan AI dari memori. Ditolak selama ada rapat yang sedang diproses."""
        simpan = self._buka()
        try:
            sibuk = any(b["status"] in AKTIF for b in simpan.ambil_antrean())
        finally:
            simpan.tutup()
        if sibuk:
            return {"ok": False, "pesan": "Ada rapat yang sedang diproses. Tunggu selesai dulu."}
        berhasil = self._buat_ai().lepaskan()
        return {"ok": berhasil, "pesan": "AI dilepas dari memori." if berhasil
                else "Ollama tidak menjawab, jadi tidak ada yang perlu dilepas."}

    def _siapkan_ai(self):
        """AI sudah siap: lanjutkan rapat yang tertahan, lalu muat model ke memori di latar belakang."""
        ai = self._buat_ai()
        if ai.keadaan() != "siap":
            return 0
        jumlah, ada_kerja = 0, False
        if self._antrean is not None:
            simpan = self._buka()
            try:
                antrean = simpan.ambil_antrean()
            finally:
                simpan.tutup()
            tertahan = [b["rapat_id"] for b in antrean if b["status"] == "tertahan"]
            for rapat_id in tertahan:
                self._antrean.ulangi(rapat_id)
            jumlah = len(tertahan)
            ada_kerja = bool(tertahan) or any(b["status"] in AKTIF for b in antrean)
        # Supaya Simak ringan: model AI (sekitar 3 GB) hanya dimuat bila memang ada rapat yang akan diringkas.
        # Setelah Stop, model dimuat lewat berhenti_rekam.
        if ada_kerja and not penyedia.awan_boleh():
            threading.Thread(target=ai.panaskan, daemon=True).start()
        return jumlah

    # Daftar dan isi rapat

    def daftar_rapat(self):
        simpan = self._buka()
        try:
            hasil = []
            antrean = {b["rapat_id"]: b for b in simpan.ambil_antrean()}
            nama_template = {t.kode: t.nama for t in daftar_template()}
            for urut, r in enumerate(simpan.daftar_rapat()):
                baris = antrean.get(r.id)
                status, siap = self._status(simpan, r, baris)
                kode_ringkasan = simpan.daftar_ringkasan(r.id)
                hasil.append({
                    # Beranda: yang butuh tindakan, dan satu kalimat isi (hanya untuk 12 rapat terbaru, supaya ringan)
                    "perhatian": baris["status"] if baris and baris["status"] in ("tertahan", "gagal") else "",
                    "kalimat": satu_kalimat(simpan, r.id, kode_ringkasan) if kode_ringkasan and urut < 12 else "",
                    "id": r.id, "judul": r.judul, "tanggal": tanggal_pendek(r.mulai),
                    "jam_mulai": f"{r.mulai:%H.%M}", "detik": r.durasi_detik or 0,
                    "mulai_iso": r.mulai.isoformat(timespec="minutes"),  # untuk pengelompokan Hari ini, Minggu ini
                    "durasi": jam(r.durasi_detik) if r.durasi_detik else "",
                    "status": status, "siap": siap,
                    "diproses": bool(baris) and baris["status"] in AKTIF,
                    "persen": persen(baris) if baris else 0,
                    # Titik hijau di daftar: ringkasan selesai tetapi rapatnya belum dibuka sejak itu
                    "baru": bool(baris) and baris["status"] == "selesai" and baris["hasil"].get("dilihat") is False,
                    # Untuk Beranda: nama template yang sudah punya ringkasan
                    "ringkasan": [nama_template.get(k, k) for k in simpan.daftar_ringkasan(r.id)],
                })
            return hasil
        finally:
            simpan.tutup()

    def ambil_rapat(self, rapat_id):
        """Semua yang dibutuhkan halaman rapat: kepala, peserta, transkrip, dan template."""
        simpan = self._buka()
        try:
            r = simpan.ambil_rapat(rapat_id)
            if r is None:
                return None
            baris = simpan.ambil_antrean(r.id)
            status, siap = self._status(simpan, r, baris)
            urutan = simpan.label_pembicara(r.id)
            nama = simpan.daftar_nama(r.id)
            warna = {label: WARNA_PEMBICARA[i % len(WARNA_PEMBICARA)] for i, label in enumerate(urutan)}
            segmen_asli = simpan.ambil_segmen(r.id)
            jumlah = {label: 0 for label in urutan}
            for s in segmen_asli:
                jumlah[s.pembicara] += 1
            saran = simpan.saran_nama(r.id)
            tebakan = simpan.ambil_tebakan(r.id)
            peserta = [{
                "tebakan": ({**tebakan[label], "jam": jam(tebakan[label]["waktu"]), "yakin": round(tebakan[label]["yakin"] * 100)}
                            if label in tebakan else None),
                "label": label, "nama": nama.get(label, label), "inisial": inisial(nama.get(label, label)),
                "warna": warna[label], "jumlah": jumlah[label],
                "saran": {"nama": saran[label][0], "persen": round(saran[label][1] * 100)} if label in saran else None,
            } for label in urutan]
            segmen = [{
                "waktu": jam(s.mulai), "detik": s.mulai, "label": s.pembicara,
                "nama": nama.get(s.pembicara, s.pembicara), "warna": warna[s.pembicara], "teks": s.teks,
            } for s in segmen_asli]
            sudah = simpan.daftar_ringkasan(r.id)
            hasil_proses = baris["hasil"] if baris else {}
            saran = hasil_proses.get("saran_template")
            templates = [{"kode": t.kode, "nama": t.nama, "deskripsi": t.deskripsi, "ada": t.kode in sudah,
                          "disarankan": t.kode == saran, "kategori": t.kategori, "cocok_untuk": t.cocok_untuk, "bagian": t.bagian}
                         for t in daftar_template()]
            bawaan = ALIAS.get(pengaturan.baca()["template_bawaan"], pengaturan.baca()["template_bawaan"])
            momen = [{"id": m.id, "waktu": jam(m.detik), "detik": m.detik, "jenis": m.jenis, "teks": m.teks}
                     for m in simpan.ambil_momen(r.id)]
            bab = [{"waktu": jam(b.mulai), "detik": b.mulai, "judul": b.judul, "ringkas": b.ringkas}
                   for b in simpan.ambil_bab(r.id)]
            return {
                "id": r.id, "judul": r.judul, "tanggal": tanggal_pendek(r.mulai),
                "jam_mulai": f"{r.mulai:%H.%M}", "durasi": jam(r.durasi_detik) if r.durasi_detik else "",
                "status": status, "siap": siap, "ada_transkrip": bool(segmen),
                "rahasia": r.rahasia, "jenis": r.jenis, "asal": r.asal,
                "peserta": peserta, "segmen": segmen, "templates": templates,
                "template_awal": sudah[0] if sudah else bawaan,
                "catatan_awan": hasil_proses.get("catatan_awan", ""),
                "transkrip_info": ({"label": nama_mesin_transkrip(hasil_proses.get("mesin_transkrip")),
                                    "lama": format_lama(hasil_proses["detik_transkrip"]) if "detik_transkrip" in hasil_proses else None}
                                   if nama_mesin_transkrip(hasil_proses.get("mesin_transkrip")) else None),
                "momen": momen, "bab": bab, "tugas_selesai": sorted(simpan.tugas_selesai(r.id)),
                "proses": keterangan_proses(baris),
                "usulan_istilah": hasil_proses.get("usulan_istilah", []),
                "bisa_diproses": r.status in (STATUS_DIREKAM, STATUS_DITRANSKRIP) and self._antrean is not None,
                "ada_audio": bool(file_audio(r.folder)),
                "audio_mb": ukuran_mb(file_audio(r.folder)),
                "audio_padat": bool(file_audio(r.folder)) and not any(r.folder.glob("*.wav")),
                # Perkiraan ukuran setelah dipadatkan: Opus 32 kbps per jalur
                "perkiraan_padat_mb": round(len(list(r.folder.glob("*.wav"))) * (r.durasi_detik or 0) * putar.KBPS_PADAT / 8 / 1000, 1),
            }
        finally:
            simpan.tutup()

    # Merekam

    def info_rekam(self):
        """Yang dibutuhkan kotak persetujuan: judul bawaan, daftar mikrofon, dan pengaturan rekam."""
        try:
            mikrofon = [{"indeks": i, "nama": n} for i, n in (self._sumber_mikrofon() if self._sumber_mikrofon else [])]
            pesan = "" if mikrofon else "Mikrofon tidak ditemukan."
        except Exception as e:  # pustaka audio gagal: tampilkan pesan, jangan sampai halaman macet
            mikrofon, pesan = [], f"Daftar mikrofon tidak bisa dibaca: {e}"
        atur = pengaturan.baca()
        return {
            "judul_bawaan": f"Rapat {datetime.now():%d-%m-%Y %H.%M}",
            "mikrofon": mikrofon, "pesan": pesan, "bisa_rekam": self._perekam is not None,
            "jendela_mini": bool(atur.get("jendela_mini", True)),
            "proses_otomatis": bool(atur.get("proses_otomatis", True)),
            "disk": self.sisa_disk(),
        }

    def mulai_rekam(self, judul, indeks_mikrofon=None, jenis=""):
        """Buat rapat baru dan mulai merekam. Pengingat persetujuan ditampilkan tampilan sebelum ini dipanggil."""
        if self._perekam is None:
            return {"ok": False, "pesan": "Perekam tidak tersedia"}
        with self._kunci_rekam:
            if self._perekam.merekam:
                return {"ok": False, "pesan": "Rekaman lain masih berjalan"}
            judul = " ".join((judul or "").split()) or f"Rapat {datetime.now():%d-%m-%Y %H.%M}"
            simpan = self._buka()
            try:
                rapat = simpan.buat_rapat(judul)
                if jenis:
                    simpan.atur_jenis(rapat.id, jenis)
                try:
                    self._perekam.mulai(rapat.folder, indeks_mikrofon)
                except Exception as e:
                    # Gagal sebelum ada suara: jangan tinggalkan rapat kosong di daftar
                    simpan.hapus_rapat_kosong(rapat.id)
                    return {"ok": False, "pesan": f"Perekaman tidak bisa dimulai: {e}"}
            finally:
                simpan.tutup()
            self._rapat_direkam = rapat.id
            return {"ok": True, "rapat_id": rapat.id}

    def status_rekam(self):
        """Dipanggil berkala oleh tampilan saat merekam: timer, meter suara, dan peringatan mikrofon."""
        p = self._perekam
        if p is None or not p.merekam or self._rapat_direkam is None:
            return {"merekam": False}
        simpan = self._buka()
        try:
            rapat = simpan.ambil_rapat(self._rapat_direkam)
            momen = [{"id": m.id, "waktu": jam(m.detik), "detik": m.detik, "jenis": m.jenis, "teks": m.teks}
                     for m in simpan.ambil_momen(self._rapat_direkam)]
        finally:
            simpan.tutup()
        detik = p.detik_berjalan
        return {
            "merekam": True, "dijeda": bool(getattr(p, "dijeda", False)),
            "rapat_id": self._rapat_direkam, "judul": rapat.judul if rapat else "",
            "detik": detik, "waktu": jam(detik),
            "level_mikrofon": min(float(p.level("mikrofon")), 1.0), "level_sistem": min(float(p.level("sistem")), 1.0),
            "mikrofon_diam": bool(p.mikrofon_tanpa_ucapan()), "momen": momen,
        }

    def _ubah_jeda(self, jeda):
        with self._kunci_rekam:
            if self._perekam is None or not self._perekam.merekam or self._rapat_direkam is None:
                return {"ok": False, "pesan": "Tidak sedang merekam"}
            try:
                (self._perekam.jeda if jeda else self._perekam.lanjut)()
            except Exception as e:
                return {"ok": False, "pesan": f"Jeda rekaman gagal: {e}"}
            return {"ok": True, "dijeda": bool(jeda)}

    def jeda_rekam(self):
        """Hentikan sementara: suara tidak direkam dan waktu rekaman berhenti sampai dilanjutkan."""
        return self._ubah_jeda(True)

    def lanjut_rekam(self):
        return self._ubah_jeda(False)

    def _tambah_momen(self, jenis, teks):
        if self._perekam is None or not self._perekam.merekam or self._rapat_direkam is None:
            return {"ok": False, "pesan": "Tidak sedang merekam"}
        detik = self._perekam.detik_berjalan
        simpan = self._buka()
        try:
            simpan.tambah_momen(self._rapat_direkam, detik, jenis, teks)
        finally:
            simpan.tutup()
        return {"ok": True, "waktu": jam(detik), "detik": detik}

    def tandai_momen(self):
        return self._tambah_momen("tanda", "")

    def catatan_cepat(self, teks):
        if not " ".join((teks or "").split()):
            return {"ok": False, "pesan": "Catatan kosong"}
        return self._tambah_momen("catatan", teks)

    def hapus_momen(self, momen_id):
        simpan = self._buka()
        try:
            simpan.hapus_momen(momen_id)
        finally:
            simpan.tutup()
        return True

    def berhenti_rekam(self):
        """Hentikan rekaman, simpan durasinya, lalu masukkan ke antrean bila proses otomatis menyala."""
        with self._kunci_rekam:
            if self._perekam is None or not self._perekam.merekam or self._rapat_direkam is None:
                return {"ok": False, "pesan": "Tidak sedang merekam"}
            rapat_id = self._rapat_direkam
            durasi = self._perekam.berhenti()
            self._rapat_direkam = None
        simpan = self._buka()
        try:
            simpan.selesaikan_rekaman(rapat_id, durasi)
            jenis = simpan.ambil_rapat(rapat_id).jenis
        finally:
            simpan.tutup()
        diproses = bool(self._antrean is not None and pengaturan.baca().get("proses_otomatis", True))
        if diproses:
            self._antrean.tambah(rapat_id, jenis=jenis)
            # Model AI dimuat selagi transkrip dibuat, supaya ringkasan langsung mulai
            if not penyedia.awan_boleh():  # bila awan dipakai, Ollama tidak perlu dimuat (hemat memori)
                threading.Thread(target=lambda: self._buat_ai().panaskan(), daemon=True).start()
        if self._tutup_mini:
            self._tutup_mini()
        return {"ok": True, "rapat_id": rapat_id, "durasi": jam(durasi), "diproses": diproses}

    def sedang_merekam(self):
        return bool(self._perekam is not None and self._perekam.merekam)

    def buka_mini(self):
        if self._buka_mini and self.sedang_merekam():
            self._buka_mini()
            return True
        return False

    def tutup_mini(self):
        if self._tutup_mini:
            self._tutup_mini()
        return True

    def ciutkan_mini(self):
        """Jendela mini menjadi pil kecil (titik merah, REC, timer); tetap terlihat supaya rekaman tidak terlupa."""
        if self._ciutkan_mini:
            self._ciutkan_mini()
        return True

    def lebarkan_mini(self):
        if self._lebarkan_mini:
            self._lebarkan_mini()
        return True

    def _pulihkan_rekaman_terputus(self):
        """Rapat yang masih 'merekam' saat Simak dibuka berarti Simak atau laptop mati saat merekam:
        perbaiki file audionya (WAV atau Opus), catat durasinya, lalu masukkan ke antrean. Mengembalikan daftar id rapat."""
        simpan = self._buka()
        dipulihkan = []
        try:
            for rapat in simpan.daftar_rapat():
                if rapat.status != STATUS_MEREKAM:
                    continue
                durasi = []
                if rapat.folder.exists():
                    durasi = [perbaiki_wav(p) for p in rapat.folder.glob("*.wav")]
                    durasi += [perbaiki_opus(p) for p in rapat.folder.glob("*.ogg") if ".sedang" not in p.stem]
                simpan.selesaikan_rekaman(rapat.id, max([d for d in durasi if d] or [0.0]))
                dipulihkan.append((rapat.id, rapat.jenis))
        finally:
            simpan.tutup()
        if self._antrean is not None and pengaturan.baca().get("proses_otomatis", True):
            for rapat_id, jenis in dipulihkan:
                self._antrean.tambah(rapat_id, jenis=jenis)
        return [r for r, _ in dipulihkan]

    # Antrean kerja: transkrip, pisah pembicara, ringkasan

    def _perlu_antrean(self):
        if self._antrean is None:
            raise RuntimeError("Antrean kerja belum berjalan")
        return self._antrean

    def proses_rapat(self, rapat_id, jenis=""):
        """Masukkan rapat ke antrean dari awal (transkrip). `jenis`: online, tatap_muka, campuran, atau kosong."""
        self._perlu_antrean().tambah(rapat_id, jenis=jenis)
        return self.status_proses(rapat_id)

    def status_proses(self, rapat_id=None):
        """Satu rapat: keterangan prosesnya. Tanpa rapat_id: semua rapat yang masih aktif di antrean."""
        simpan = self._buka()
        try:
            if rapat_id is not None:
                return keterangan_proses(simpan.ambil_antrean(rapat_id))
            return [dict(keterangan_proses(b), rapat_id=b["rapat_id"])
                    for b in simpan.ambil_antrean() if b["status"] in AKTIF]
        finally:
            simpan.tutup()

    def tandai_dilihat(self, rapat_id):
        """Rapat sudah dibuka: titik 'baru' di daftar rapat hilang."""
        simpan = self._buka()
        try:
            if simpan.ambil_antrean(rapat_id):
                simpan.perbarui_antrean(rapat_id, hasil={"dilihat": True})
        finally:
            simpan.tutup()
        return True

    def tutup_catatan_awan(self, rapat_id):
        """Tombol tutup (dismiss) pada kotak 'Catatan AI awan' di halaman rapat."""
        simpan = self._buka()
        try:
            if simpan.ambil_antrean(rapat_id):
                simpan.perbarui_antrean(rapat_id, hasil={"catatan_awan": ""})
        finally:
            simpan.tutup()
        return True

    def batalkan_proses(self, rapat_id):
        self._perlu_antrean().batalkan(rapat_id)
        return self.status_proses(rapat_id)

    def ulangi_proses(self, rapat_id):
        self._perlu_antrean().ulangi(rapat_id)
        return self.status_proses(rapat_id)

    def buat_ringkasan(self, rapat_id, kode):
        """Buat (atau buat ulang) ringkasan dengan template pilihan; dikerjakan antrean di latar belakang."""
        self._perlu_antrean().tambah(rapat_id, dari="ringkas", template=kode)
        return self.status_proses(rapat_id)

    def teks_sementara(self, rapat_id):
        """Ringkasan yang sedang ditulis AI, untuk ditampilkan sambil ditulis."""
        return self._antrean.teks_sementara(rapat_id) if self._antrean is not None else ""

    def tambah_istilah(self, rapat_id, teks):
        """Tambahkan satu usulan istilah ke kamus, lalu hapus dari daftar usulan rapat ini."""
        teks = " ".join((teks or "").split())
        if not teks:
            return {"ok": False, "pesan": "Istilah kosong"}
        simpan = self._buka()
        try:
            rapat = simpan.ambil_rapat(rapat_id)
            ditambah = tambah_istilah([teks], keterangan=rapat.judul if rapat else "")
            baris = simpan.ambil_antrean(rapat_id)
            if baris:
                sisa = [u for u in baris["hasil"].get("usulan_istilah", []) if u.lower() != teks.lower()]
                simpan.perbarui_antrean(rapat_id, hasil={"usulan_istilah": sisa})
        finally:
            simpan.tutup()
        return {"ok": True, "ditambah": bool(ditambah), "istilah": teks}

    def ambil_ringkasan(self, rapat_id, kode):
        simpan = self._buka()
        try:
            tersimpan = simpan.ambil_ringkasan(rapat_id, kode)
            if tersimpan is None:
                return {"ada": False}
            baris = simpan.ambil_antrean(rapat_id)
            # Waktu ringkasan tersimpan satu per rapat: tampilkan hanya untuk template yang dibuat terakhir
            detik = (baris["hasil"].get("detik_ringkasan")
                     if baris and baris["hasil"].get("template") == kode else None)
            sekarang = list(dict.fromkeys(s.pembicara for s in simpan.segmen_bernama(rapat_id)))
            return {
                "ada": True, "isi": tersimpan["isi"], "masalah": tersimpan["masalah"],
                "sumber": nama_sumber(tersimpan["model"]),
                "lama": format_lama(detik) if detik is not None else None,
                # Nama pembicara diganti sesudah ringkasan dibuat: ringkasan masih memakai nama lama
                "nama_berubah": bool(tersimpan["peserta"]) and sekarang != tersimpan["peserta"],
                "diubah": tersimpan["diubah"], "jumlah_riwayat": len(simpan.daftar_riwayat_ringkasan(rapat_id, kode)),
            }
        finally:
            simpan.tutup()

    # Sunting dan koreksi ringkasan. Versi lama selalu masuk riwayat, jadi tidak ada yang hilang.

    BATAS_HURUF_RINGKASAN = 60000

    def _masalah_ringkasan(self, simpan, rapat_id, kode, teks):
        """Hasil pemeriksa otomatis untuk teks ringkasan (struktur, rujukan waktu, ejaan kamus)."""
        template = ambil_template(kode)
        segmen = simpan.segmen_bernama(rapat_id)
        waktu = {jam(s.mulai) for s in segmen}
        try:
            istilah = glosarium.baca_glosarium()
        except FileNotFoundError:
            istilah = []
        return periksa(teks, waktu, istilah, template.bagian) if template else []

    def sunting_ringkasan(self, rapat_id, kode, isi):
        """Simpan ringkasan yang diubah pemakai. Pemeriksa dijalankan lagi pada teks baru."""
        isi = (isi or "").replace("\r\n", "\n").strip()
        if not isi:
            return {"ok": False, "pesan": "Ringkasan tidak boleh kosong. Untuk membuang suntingan, pakai Riwayat."}
        if len(isi) > self.BATAS_HURUF_RINGKASAN:
            return {"ok": False, "pesan": "Ringkasan terlalu panjang."}
        simpan = self._buka()
        try:
            if simpan.ambil_ringkasan(rapat_id, kode) is None:
                return {"ok": False, "pesan": "Ringkasan ini belum dibuat."}
            masalah = self._masalah_ringkasan(simpan, rapat_id, kode, isi)
            berubah = simpan.ubah_ringkasan(rapat_id, kode, isi, "sebelum disunting", masalah=masalah)
        finally:
            simpan.tutup()
        return dict(self.ambil_ringkasan(rapat_id, kode), ok=True, berubah=berubah)

    def riwayat_ringkasan(self, rapat_id, kode):
        simpan = self._buka()
        try:
            return {"ok": True, "riwayat": simpan.daftar_riwayat_ringkasan(rapat_id, kode)}
        finally:
            simpan.tutup()

    def kembalikan_ringkasan(self, rapat_id, kode, riwayat_id):
        """Kembalikan ke versi riwayat. Versi yang sedang dipakai ikut masuk riwayat."""
        simpan = self._buka()
        try:
            versi = simpan.ambil_riwayat_ringkasan(rapat_id, kode, riwayat_id)
            if versi is None:
                return {"ok": False, "pesan": "Versi itu tidak ditemukan."}
            masalah = self._masalah_ringkasan(simpan, rapat_id, kode, versi["isi"])
            simpan.pulihkan_ringkasan(rapat_id, kode, riwayat_id, masalah=masalah)
        finally:
            simpan.tutup()
        return dict(self.ambil_ringkasan(rapat_id, kode), ok=True)

    def mulai_koreksi_ringkasan(self, rapat_id, kode, instruksi):
        """Minta AI memperbaiki ringkasan sesuai koreksi pemilik. Hasilnya hanya usulan: baru disimpan lewat terapkan_koreksi."""
        instruksi = " ".join((instruksi or "").split())
        if len(instruksi) < 8:
            return {"ok": False, "pesan": "Tulis koreksinya dengan kalimat yang jelas, misalnya: Kegiatan berlangsung 29 November sampai 20 Desember."}
        if len(instruksi) > 600:
            return {"ok": False, "pesan": "Koreksi terlalu panjang. Tulis satu atau dua kalimat per koreksi."}
        if self._koreksi["aktif"]:
            return {"ok": False, "pesan": "Koreksi lain sedang dikerjakan."}
        simpan = self._buka()
        try:
            if simpan.ambil_ringkasan(rapat_id, kode) is None:
                return {"ok": False, "pesan": "Ringkasan ini belum dibuat."}
        finally:
            simpan.tutup()
        self._batal_koreksi.clear()
        self._koreksi = {"aktif": True, "rapat_id": rapat_id, "kode": kode, "usulan": None, "perubahan": [], "masalah_baru": [],
                         "galat": "", "teks": ""}
        threading.Thread(target=self._kerjakan_koreksi, args=(rapat_id, kode, instruksi), daemon=True).start()
        return {"ok": True}

    def _kerjakan_koreksi(self, rapat_id, kode, instruksi):
        def selesai(**nilai):
            self._koreksi = dict(self._koreksi, aktif=False, **nilai)

        def aliran(potongan):
            self._koreksi["teks"] = "" if potongan is None else self._koreksi["teks"] + potongan

        simpan = self._buka()
        try:
            lama = simpan.ambil_ringkasan(rapat_id, kode)["isi"]
            segmen = simpan.segmen_bernama(rapat_id)
            rapat = simpan.ambil_rapat(rapat_id)
            fabrik = getattr(self._antrean, "buat_ai", None) or self._buat_ai  # AI yang sama dengan ringkasan (lokal atau awan)
            ai = bungkus(fabrik())
            try:
                if rapat.rahasia and hasattr(ai, "hanya_lokal"):
                    ai.hanya_lokal()  # rapat Rahasia tidak pernah ke awan, juga untuk koreksi
                ai.periksa_siap()
                teks, masalah, perubahan, masalah_baru = koreksi_ringkasan(
                    ai, lama, instruksi, segmen, ambil_template(kode), batal=self._batal_koreksi.is_set, aliran=aliran)
            finally:
                simpan.catat_pemakaian(rapat_id, ai.kosongkan())
            if len(teks) < len(lama) * 0.5:
                return selesai(galat="Hasil koreksi tidak lengkap (terlalu pendek), jadi tidak dipakai. Coba tulis koreksinya lebih spesifik, atau sunting manual.")
            if not perubahan:
                return selesai(galat="AI tidak menemukan bagian yang perlu diubah. Coba sebut bagian yang salah dengan lebih jelas, atau sunting manual.")
            selesai(usulan=teks, perubahan=perubahan, masalah_baru=masalah_baru, teks="")
        except Exception as e:
            pesan = str(e) if isinstance(e, ai_lokal.AITidakTersedia) else f"Koreksi gagal ({type(e).__name__}). Coba lagi, atau sunting manual."
            if self._batal_koreksi.is_set():
                pesan = "Koreksi dibatalkan."
            selesai(galat=pesan, teks="")
        finally:
            simpan.tutup()

    def status_koreksi_ringkasan(self):
        """Keadaan koreksi untuk tampilan: sedang berjalan, teks yang sedang ditulis AI, atau usulan beserta daftar perubahannya."""
        k = self._koreksi
        return {"aktif": k["aktif"], "rapat_id": k["rapat_id"], "kode": k["kode"], "teks": k["teks"], "galat": k["galat"],
                "ada_usulan": k["usulan"] is not None, "perubahan": k["perubahan"], "masalah_baru": k["masalah_baru"]}

    def batalkan_koreksi_ringkasan(self):
        """Batalkan koreksi yang sedang berjalan, atau buang usulan yang belum diterapkan."""
        self._batal_koreksi.set()
        if not self._koreksi["aktif"]:
            self._koreksi = dict(self._koreksi, usulan=None, perubahan=[], masalah_baru=[], galat="", teks="")
        return True

    def terapkan_koreksi_ringkasan(self, rapat_id, kode, instruksi=""):
        """Simpan usulan koreksi yang sudah diperiksa pemakai. Teks yang disimpan adalah usulan di Python, bukan kiriman tampilan."""
        k = self._koreksi
        if k["aktif"] or k["usulan"] is None or k["rapat_id"] != rapat_id or k["kode"] != kode:
            return {"ok": False, "pesan": "Tidak ada usulan koreksi untuk ringkasan ini."}
        alasan = "sebelum koreksi AI" + (f": {' '.join(str(instruksi).split())[:120]}" if instruksi else "")
        simpan = self._buka()
        try:
            masalah = self._masalah_ringkasan(simpan, rapat_id, kode, k["usulan"])
            simpan.ubah_ringkasan(rapat_id, kode, k["usulan"], alasan, masalah=masalah)
        finally:
            simpan.tutup()
        self._koreksi = dict(k, usulan=None, perubahan=[], masalah_baru=[])
        return dict(self.ambil_ringkasan(rapat_id, kode), ok=True)

    def abaikan_tebakan(self, rapat_id, label):
        simpan = self._buka()
        try:
            simpan.abaikan_tebakan(rapat_id, label)
        finally:
            simpan.tutup()
        return self.ambil_rapat(rapat_id)

    def tebak_nama(self, rapat_id):
        """Tebak ulang nama pembicara dari isi transkrip (untuk rapat lama atau setelah transkrip dibetulkan)."""
        simpan = self._buka()
        try:
            simpan.tebak_nama(rapat_id)
        finally:
            simpan.tutup()
        return self.ambil_rapat(rapat_id)

    def atur_nama(self, rapat_id, label, nama):
        simpan = self._buka()
        try:
            simpan.atur_nama(rapat_id, label, nama)
        finally:
            simpan.tutup()
        return self.ambil_rapat(rapat_id)

    def atur_rahasia(self, rapat_id, rahasia):
        simpan = self._buka()
        try:
            simpan.atur_rahasia(rapat_id, bool(rahasia))
        finally:
            simpan.tutup()
        return self.ambil_rapat(rapat_id)

    def atur_jenis(self, rapat_id, jenis):
        simpan = self._buka()
        try:
            simpan.atur_jenis(rapat_id, jenis)
        finally:
            simpan.tutup()
        return self.ambil_rapat(rapat_id)

    def tandai_tugas(self, rapat_id, teks, selesai):
        """Centang atau batalkan centang satu tindak lanjut; mengembalikan semua kunci yang tercentang."""
        simpan = self._buka()
        try:
            simpan.tandai_tugas(rapat_id, teks, bool(selesai))
            return sorted(simpan.tugas_selesai(rapat_id))
        finally:
            simpan.tutup()

    # Salin (teks dikembalikan, JavaScript yang menaruhnya di clipboard)

    def teks_transkrip(self, rapat_id):
        simpan = self._buka()
        try:
            return teks_berlabel(simpan.segmen_bernama(rapat_id))
        finally:
            simpan.tutup()

    def _bahan_salinan(self, simpan, rapat_id, kode):
        r = simpan.ambil_rapat(rapat_id)
        ring = simpan.ambil_ringkasan(rapat_id, kode)
        nama = simpan.daftar_nama(rapat_id)
        return r, (ring["isi"] if ring else ""), nama

    def periksa_nama(self, rapat_id, kode):
        """Nama dan lembaga di ringkasan yang perlu dipastikan sebelum disalin (baru, atau mirip kamus atau penulisan lain)."""
        simpan = self._buka()
        try:
            r, isi, nama = self._bahan_salinan(simpan, rapat_id, kode)
            bab = simpan.ambil_bab(rapat_id)
            peserta = {*nama.values(), pengaturan.baca().get("nama_pemilik", "")}
        finally:
            simpan.tutup()
        try:
            kamus_isi = glosarium.baca_glosarium()
        except FileNotFoundError:
            kamus_isi = []
        kenal = [*peserta, *(i.benar for i in kamus_isi)]
        semua = [x for i in kamus_isi for x in (i.benar, *i.salah)]
        teks = "\n".join([isi, *(f"{b.judul}. {b.ringkas}" for b in bab)])
        return {"ok": True, "kandidat": notulen_lengkap.cari_kandidat(teks, kenal=kenal, kamus=semua, nama_umum=notulen_lengkap.muat_nama_umum())}

    def salin_lengkap(self, rapat_id, kode, koreksi=None, dengan_transkrip=True, simpan_koreksi=False):
        """Teks notulen lengkap untuk clipboard. Koreksi nama berlaku di salinan; bila diminta, juga disimpan ke rapat dan kamus."""
        koreksi = notulen_lengkap.koreksi_valid(koreksi)
        simpan = self._buka()
        try:
            if koreksi and simpan_koreksi:
                simpan.terapkan_koreksi(rapat_id, lambda t: notulen_lengkap.terapkan_koreksi(t, koreksi))
            r, isi, nama = self._bahan_salinan(simpan, rapat_id, kode)
            peserta = list(dict.fromkeys(nama.get(l, l) for l in simpan.label_pembicara(rapat_id)))
            bab = [{"waktu": jam(b.mulai), "judul": b.judul, "ringkas": b.ringkas} for b in simpan.ambil_bab(rapat_id)]
            transkrip = teks_berlabel(simpan.segmen_bernama(rapat_id)) if dengan_transkrip else ""
            selesai = simpan.tugas_selesai(rapat_id)
        finally:
            simpan.tutup()
        if koreksi and not simpan_koreksi:
            ubah = lambda t: notulen_lengkap.terapkan_koreksi(t, koreksi)  # noqa: E731
            isi, transkrip = ubah(isi), ubah(transkrip)
            bab = [dict(b, judul=ubah(b["judul"]), ringkas=ubah(b["ringkas"])) for b in bab]
        if koreksi and simpan_koreksi:
            self._ingat_koreksi(koreksi)
        keterangan = f"{tanggal_pendek(r.mulai)} · {r.mulai:%H.%M}" + (f" · {jam(r.durasi_detik)}" if r.durasi_detik else "")
        teks = notulen_lengkap.susun_salinan(r.judul, keterangan, peserta, isi, bab, selesai, transkrip)
        return {"ok": True, "teks": teks, "kata": len(teks.split()), "dikoreksi": len(koreksi)}

    def _ingat_koreksi(self, koreksi):
        """Penulisan yang salah dengar dimasukkan ke kamus, supaya rapat berikutnya langsung benar."""
        try:
            ada = {i.benar.lower(): i for i in glosarium.baca_glosarium()}
        except FileNotFoundError:
            ada = {}
        for lama, baru in koreksi.items():
            kini = ada.get(baru.lower())
            if kini:
                if lama.lower() not in {s.lower() for s in kini.salah}:
                    glosarium.simpan_istilah(kini.benar, kini.arti, ", ".join([*kini.salah, lama]), lama=kini.benar)
            else:
                glosarium.simpan_istilah(baru, "", lama, lama=None)

    def teks_paket(self, rapat_id, kode):
        """Transkrip beserta perintah template, untuk ditempel ke AI lain."""
        simpan = self._buka()
        try:
            r = simpan.ambil_rapat(rapat_id)
            return susun_paket(r, simpan.segmen_bernama(rapat_id), template=ambil_template(kode))
        finally:
            simpan.tutup()

    def buka_folder(self, rapat_id):
        simpan = self._buka()
        try:
            r = simpan.ambil_rapat(rapat_id)
        finally:
            simpan.tutup()
        if r and r.folder.exists():
            os.startfile(r.folder)
            return True
        return False

    # Impor, ekspor, dan kelola rapat

    def impor_rekaman(self):
        """Tombol Impor: pilih file, lalu jadikan rapat baru yang langsung masuk antrean."""
        if self._jendela is None:
            return {"ok": False, "pesan": "Jendela belum siap"}
        import webview

        pilih = self._jendela.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("Rekaman atau paket dari HP (*.mp3;*.m4a;*.wav;*.mp4;*.ogg;*.simak)", "Semua file (*.*)"))
        if not pilih:
            return {"ok": False, "batal": True}
        return self.impor_file(pilih[0])

    def impor_paket(self, path):
        """Impor paket `.simak` dari Simak Android: suara, momen (tanda dan catatan), jenis rapat, dan tanda Rahasia.

        Rekaman HP satu jalur dari mikrofon. Jenis `online` disimpan sebagai jalur sistem, selain itu sebagai jalur
        mikrofon rapat tatap muka. Tidak ada yang dikirim ke mana pun; pemrosesan mengikuti Pengaturan seperti biasa."""
        path = Path(path)
        try:
            paket = paket_hp.baca_paket(path)
        except paket_hp.PaketTidakValid as e:
            return {"ok": False, "pesan": str(e)}
        jenis = "online" if paket.jenis == "online" else "tatap_muka"
        nama_jalur = NAMA_SISTEM if jenis == "online" else NAMA_MIKROFON
        sementara = Path(tempfile.mkdtemp(prefix="simak-paket-"))
        rapat = None
        simpan = self._buka()
        try:
            for r in simpan.daftar_rapat():
                # Rekaman yang sama diimpor dua kali: judul, menit mulai, dan durasinya sama. Dua rekaman berbeda yang
                # kebetulan sejudul pada menit yang sama tetap boleh masuk.
                sama_durasi = paket.durasi_detik is None or r.durasi_detik is None or abs(r.durasi_detik - paket.durasi_detik) <= 2.0
                if r.judul == paket.judul and r.mulai == paket.mulai and sama_durasi:
                    return {"ok": False, "pesan": "Paket ini sudah pernah diimpor (judul, waktu, dan durasinya sama dengan rapat yang ada)."}
            try:
                audio = paket_hp.salin_audio(path, paket, sementara)
            except paket_hp.PaketTidakValid as e:
                return {"ok": False, "pesan": str(e)}
            for geser in range(60):
                try:
                    rapat = simpan.buat_rapat(paket.judul, paket.mulai + timedelta(seconds=geser), asal="impor")
                    break
                except FileExistsError:
                    continue
            else:
                return {"ok": False, "pesan": "Paket ini sudah terlalu sering diimpor."}
            try:
                durasi = impor.ubah_ke_wav(audio, rapat.folder / nama_jalur)
                simpan.selesaikan_rekaman(rapat.id, durasi)
                simpan.atur_jenis(rapat.id, jenis)
                simpan.atur_rahasia(rapat.id, paket.rahasia)
                for m in paket.momen:
                    simpan.tambah_momen(rapat.id, min(m.detik, durasi), m.jenis, m.teks)
            except Exception as e:
                # Impor gagal di tengah jalan: buang rapat setengah jadi yang baru dibuat impor ini saja. Paketnya sendiri
                # tidak disentuh, jadi bisa dicoba lagi.
                simpan.hapus_rapat(rapat.id)
                shutil.rmtree(rapat.folder, ignore_errors=True)
                alasan = str(e) if isinstance(e, impor.FileTidakDidukung) else "Terjadi galat saat menyimpan rapat dari paket."
                return {"ok": False, "pesan": alasan + " Rapat setengah jadi dibuang; paketnya tidak diubah."}
        finally:
            simpan.tutup()
            paket_hp.hapus_sementara(sementara)
        diproses = bool(self._antrean is not None and pengaturan.baca().get("proses_otomatis", True))
        if diproses:
            self._antrean.tambah(rapat.id, jenis=jenis)
        return {"ok": True, "rapat_id": rapat.id, "durasi": jam(durasi), "diproses": diproses,
                "momen": len(paket.momen), "rahasia": paket.rahasia}

    def impor_file(self, path):
        path = Path(path)
        if not path.is_file():
            return {"ok": False, "pesan": "File tidak ditemukan."}
        if path.suffix.lower() == ".simak":
            return self.impor_paket(path)
        simpan = self._buka()
        try:
            judul = impor.judul_dari_file(path)
            waktu = datetime.fromtimestamp(path.stat().st_mtime).replace(microsecond=0)
            for geser in range(60):
                try:  # file yang sama diimpor lagi: foldernya sudah ada, geser waktunya sedetik
                    rapat = simpan.buat_rapat(judul, waktu + timedelta(seconds=geser), asal="impor")
                    break
                except FileExistsError:
                    continue
            else:
                return {"ok": False, "pesan": "File ini sudah terlalu sering diimpor."}
            try:
                durasi = impor.ubah_ke_wav(path, rapat.folder / NAMA_SISTEM)
            except Exception as e:
                (rapat.folder / NAMA_SISTEM).unlink(missing_ok=True)
                simpan.hapus_rapat_kosong(rapat.id)
                return {"ok": False, "pesan": str(e)}
            simpan.selesaikan_rekaman(rapat.id, durasi)
        finally:
            simpan.tutup()
        diproses = bool(self._antrean is not None and pengaturan.baca().get("proses_otomatis", True))
        if diproses:
            # Satu file berisi semua suara: dipisahkan per pembicara seperti rapat online
            self._antrean.tambah(rapat.id, jenis="online")
        return {"ok": True, "rapat_id": rapat.id, "durasi": jam(durasi), "diproses": diproses}

    def ekspor(self, rapat_id, kode, bentuk="docx"):
        """Simpan ringkasan template `kode` beserta transkrip sebagai Word (docx) atau Markdown (md)."""
        if self._jendela is None:
            return {"ok": False, "pesan": "Jendela belum siap"}
        import webview

        simpan = self._buka()
        try:
            r = simpan.ambil_rapat(rapat_id)
        finally:
            simpan.tutup()
        akhiran = ".docx" if bentuk == "docx" else ".md"
        jenis = "Dokumen Word (*.docx)" if akhiran == ".docx" else "Markdown (*.md)"
        pilih = self._jendela.create_file_dialog(
            webview.SAVE_DIALOG, directory=str(Path.home() / "Documents"),
            save_filename=ekspor.nama_file(r.judul, r.mulai, akhiran), file_types=(jenis,))
        if not pilih:
            return {"ok": False, "batal": True}
        path = Path(pilih if isinstance(pilih, str) else pilih[0])
        return self.ekspor_ke(rapat_id, kode, path.with_suffix(akhiran))

    def ekspor_ke(self, rapat_id, kode, path):
        simpan = self._buka()
        try:
            r = simpan.ambil_rapat(rapat_id)
            ring = simpan.ambil_ringkasan(rapat_id, kode)
            transkrip = teks_berlabel(simpan.segmen_bernama(rapat_id))
        finally:
            simpan.tutup()
        keterangan = f"{tanggal_pendek(r.mulai)} {r.mulai:%H.%M}" + (f" · {jam(r.durasi_detik)}" if r.durasi_detik else "")
        md = ekspor.susun_markdown(r.judul, keterangan, ring["isi"] if ring else "", transkrip)
        try:
            path = ekspor.simpan_berkas(md, path)
        except PermissionError:
            return {"ok": False, "pesan": "File tidak bisa ditulis. Mungkin sedang terbuka di Word; tutup dulu, lalu coba lagi."}
        return {"ok": True, "path": str(path), "nama": path.name}

    def _peta(self, rapat_id, kode):
        """(rapat, peta) dari bab, pembicara, dan ringkasan template `kode`. Dihitung di laptop, tanpa AI."""
        simpan = self._buka()
        try:
            r = simpan.ambil_rapat(rapat_id)
            ring = simpan.ambil_ringkasan(rapat_id, kode)
            return r, mindmap.susun_peta(r.judul, simpan.ambil_bab(rapat_id), simpan.segmen_bernama(rapat_id), ring["isi"] if ring else "")
        finally:
            simpan.tutup()

    def peta_pikiran(self, rapat_id, kode):
        """Peta pikiran rapat untuk layar: {'ada': bool, 'svg': str}. 'ada' False bila belum ada bab atau ringkasan."""
        _, peta = self._peta(rapat_id, kode)
        if not peta["cabang"]:
            return {"ada": False}
        svg, lebar, tinggi = mindmap.ke_svg(peta)
        return {"ada": True, "svg": svg, "lebar": lebar, "tinggi": tinggi, "cabang": len(peta["cabang"])}

    def simpan_peta(self, rapat_id, kode, format, png_base64=None):
        """Simpan peta pikiran sebagai PNG (gambar dibuat tampilan dan dikirim sebagai base64) atau Markdown."""
        if format not in ("png", "md"):
            return {"ok": False, "pesan": "Format tidak dikenal."}
        r, peta = self._peta(rapat_id, kode)
        if not peta["cabang"]:
            return {"ok": False, "pesan": "Peta belum ada: rapat ini belum punya bab atau ringkasan."}
        isi = None
        if format == "png":
            try:
                isi = base64.b64decode(png_base64 or "", validate=True)
            except (ValueError, TypeError):
                isi = b""
            if not isi.startswith(b"\x89PNG") or len(isi) > 30 * 1024 * 1024:
                return {"ok": False, "pesan": "Gambar peta tidak bisa dibuat. Coba lagi."}
        nama = re.sub(r"[^\w]+", "-", r.judul, flags=re.UNICODE).strip("-")[:60] or "Rapat"
        akhiran = ".png" if format == "png" else ".md"
        path = self._dialog("SAVE_DIALOG", directory=str(Path.home() / "Documents"),
                            save_filename=f"Peta-{nama}-{r.mulai:%d-%m-%Y}{akhiran}",
                            file_types=("Gambar PNG (*.png)",) if format == "png" else ("Markdown (*.md)",))
        if path is None:
            return {"ok": False, "batal": True}
        path = path.with_suffix(akhiran)
        try:
            if format == "png":
                path.write_bytes(isi)
            else:
                path.write_text(mindmap.ke_markdown(peta), encoding="utf-8")
        except OSError:
            return {"ok": False, "pesan": "File tidak bisa ditulis. Pilih lokasi lain atau tutup berkas yang sedang terbuka."}
        return {"ok": True, "path": str(path), "nama": path.name}

    def _boleh_diubah(self, simpan, rapat_id):
        """Rapat yang sedang direkam atau diproses tidak boleh dihapus."""
        if rapat_id == self._rapat_direkam:
            return "Rapat ini sedang direkam."
        baris = simpan.ambil_antrean(rapat_id)
        if baris and baris["status"] in AKTIF:
            return "Rapat ini sedang diproses. Batalkan prosesnya dulu."
        return None

    def ganti_judul(self, rapat_id, judul):
        judul = " ".join((judul or "").split())[:120]
        if not judul:
            return {"ok": False, "pesan": "Judul belum diisi."}
        simpan = self._buka()
        try:
            simpan.ganti_judul(rapat_id, judul)
        finally:
            simpan.tutup()
        return {"ok": True, "rapat": self.ambil_rapat(rapat_id)}

    def hapus_audio(self, rapat_id):
        """Buang file suara ke Recycle Bin; transkrip dan ringkasan tetap ada."""
        simpan = self._buka()
        try:
            alasan = self._boleh_diubah(simpan, rapat_id)
            r = simpan.ambil_rapat(rapat_id)
            if not alasan and not simpan.ambil_segmen(rapat_id):
                alasan = "Rapat ini belum punya transkrip. Audio masih dibutuhkan."
        finally:
            simpan.tutup()
        if alasan:
            return {"ok": False, "pesan": alasan}
        for wav in file_audio(r.folder):
            self._buang(wav)
        return {"ok": True, "rapat": self.ambil_rapat(rapat_id)}

    def padatkan_audio(self, rapat_id):
        """Ubah WAV rapat menjadi Opus (sekitar 50 kali lebih kecil); WAV aslinya ke Recycle Bin.

        WAV baru dibuang setelah file padatnya selesai utuh dan panjangnya sama (selisih paling banyak 1 detik).
        """
        simpan = self._buka()
        try:
            alasan = self._boleh_diubah(simpan, rapat_id)
            r = simpan.ambil_rapat(rapat_id)
        finally:
            simpan.tutup()
        if alasan:
            return {"ok": False, "pesan": alasan}
        wav = sorted(r.folder.glob("*.wav")) if r and r.folder.exists() else []
        if not wav:
            return {"ok": False, "pesan": "Tidak ada audio WAV untuk dipadatkan."}
        sebelum = ukuran_mb(wav)
        for w in wav:
            try:
                hasil = putar.padatkan(w)
            except Exception as e:
                return {"ok": False, "pesan": f"Gagal memadatkan {w.name}: {e}"}
            if abs(putar.durasi(hasil) - putar.durasi(w)) > 1.0:
                hasil.unlink(missing_ok=True)
                return {"ok": False, "pesan": f"Hasil pemadatan {w.name} tidak utuh; WAV aslinya tetap disimpan."}
            self._buang(w)
        return {"ok": True, "sebelum_mb": sebelum, "sesudah_mb": ukuran_mb(file_audio(r.folder)), "rapat": self.ambil_rapat(rapat_id)}

    def hapus_rapat(self, rapat_id):
        """Hapus rapat dari Simak; folder audionya dipindahkan ke Recycle Bin."""
        simpan = self._buka()
        try:
            alasan = self._boleh_diubah(simpan, rapat_id)
            folder = None if alasan else simpan.hapus_rapat(rapat_id)
        finally:
            simpan.tutup()
        if alasan:
            return {"ok": False, "pesan": alasan}
        if folder is not None:
            self._buang(folder)
        return {"ok": True}

    # Cari, pengaturan, kamus istilah

    def cari(self, kata):
        """Cari semua kata di judul, transkrip, dan ringkasan; per rapat dengan cuplikan kalimat yang paling cocok."""
        kata = " ".join((kata or "").split())
        if len(kata) < 2:
            return []
        simpan = self._buka()
        try:
            hasil = simpan.cari(kata)
        finally:
            simpan.tutup()
        istilah = pecah_kata_cari(kata)
        return [{"rapat_id": rid, "jumlah": jumlah, "waktu": "" if mulai is None else jam(mulai),
                 "cuplikan": cuplikan(teks, next((k for k in istilah if k in teks.lower()), kata))}
                for rid, (jumlah, mulai, teks) in hasil.items()]

    def sisa_disk(self):
        bebas = shutil.disk_usage(Path(self._folder_rekaman).anchor or ".").free / 1e9
        per_jam = GB_PER_JAM_REKAM if pengaturan.baca().get("rekam_wav", False) else GB_PER_JAM_OPUS
        # Ruang sisa kurang dari 1 GB tetap diperingatkan: transkrip dan model AI juga butuh ruang kerja
        return {"gb": round(bebas, 1), "jam_rekam": min(int(bebas / per_jam), 999), "kurang": bebas < max(per_jam, 1.0)}

    def info_perangkat(self, bulan=None):
        """Halaman Perangkat: spesifikasi laptop, saran pengaturan, kecepatan nyata AI laptop, dan pemakaian AI bulan ini.
        Hanya membaca; tidak ada yang dikirim keluar dan tidak ada pengaturan yang diubah."""
        if bulan is not None and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(bulan)):
            bulan = None
        if getattr(self, "_gpu", None) is None:  # pembacaan GPU memanggil program luar: cukup sekali per sesi
            self._gpu = perangkat.baca_gpu()
        spek = perangkat.baca_perangkat(Path(self._folder_rekaman).anchor or ".", gpu=lambda: self._gpu)
        simpan = self._buka()
        try:
            kecepatan, pakai = simpan.kecepatan_lokal(), simpan.ringkas_pemakaian(bulan)
        finally:
            simpan.tutup()
        atur = pengaturan.baca()
        return {"ok": True, "spek": spek, "kecepatan_lokal": kecepatan, "thread_whisper": jumlah_thread(), "pemakaian": pakai,
                "saran": perangkat.buat_saran(spek, atur.get("model_ai"), kecepatan, atur)}

    # Mesin transkrip: Standar (CPU, faster-whisper), atau cepat lewat OpenVINO (GPU Intel). CPU selalu jadi cadangan.

    def info_mesin(self):
        """Keadaan mesin transkrip untuk halaman Pengaturan. Hanya membaca: tidak ada yang diunduh atau diubah."""
        if self._perangkat_mesin is None:  # membaca perangkat memuat OpenVINO: cukup sekali per sesi
            self._perangkat_mesin = mesin_openvino.daftar_perangkat()
        folder = lokasi.MODEL / mesin_openvino.FOLDER_MODEL_BAWAAN
        paket, model_ada = mesin_openvino.paket_terpasang(), mesin_openvino.model_terpasang(folder)
        kode = {p["kode"] for p in self._perangkat_mesin}
        pilihan = pengaturan.baca().get("mesin_transkrip", "cpu")
        return {
            "ok": True, "pilihan": pilihan if pilihan in PILIHAN_MESIN else "cpu",
            "paket": paket, "perangkat": self._perangkat_mesin, "model_ada": model_ada,
            "model_mb": mesin_openvino.UKURAN_MODEL_MB, "alamat": "huggingface.co", "unduhan": self._pengunduh_mesin.status(),
            "ada_gpu": paket and "GPU" in kode, "siap_gpu": paket and model_ada and "GPU" in kode,
            "uji": dict(self._uji_mesin),
        }

    def _audio_untuk_uji(self):
        """Audio rapat terbaru yang masih ada, atau None. Jalur suara sistem dipilih dulu karena biasanya paling banyak ucapan."""
        simpan = self._buka()
        try:
            for r in simpan.daftar_rapat():
                for nama in (NAMA_SISTEM, NAMA_MIKROFON):
                    path = berkas_audio(r.folder, nama)
                    if path.exists():
                        return path
        finally:
            simpan.tutup()
        return None

    def mulai_uji_mesin(self):
        """Bandingkan kecepatan mesin di laptop ini memakai potongan ucapan dari rekaman terbaru. Hanya angka yang dilaporkan."""
        if self._uji_mesin["aktif"]:
            return {"ok": False, "pesan": "Pengujian sedang berjalan."}
        path = self._audio_untuk_uji()
        if path is None:
            return {"ok": False, "pesan": "Belum ada rekaman untuk diuji. Rekam atau impor satu rapat dulu."}
        self._uji_mesin = {"aktif": True, "tahap": "Menyiapkan potongan suara", "hasil": None, "durasi": 0.0, "galat": ""}
        threading.Thread(target=self._kerjakan_uji_mesin, args=(path,), daemon=True).start()
        return {"ok": True}

    def _kerjakan_uji_mesin(self, path):
        from notula.transkripsi import Transkriptor

        def tahap(teks):
            self._uji_mesin["tahap"] = teks

        try:
            with tempfile.TemporaryDirectory(prefix="simak-uji-") as folder:
                wav = Path(folder) / "contoh.wav"
                durasi = banding_mesin.siapkan_contoh(path, wav)
                if durasi <= 0:
                    self._uji_mesin = {"aktif": False, "tahap": "", "hasil": None, "durasi": 0.0,
                                       "galat": "Tidak ada ucapan yang cukup di rekaman terbaru untuk diuji."}
                    return
                info = self.info_mesin()
                mesin = None
                if info["siap_gpu"]:
                    mesin = mesin_openvino.MesinOpenVINO(lokasi.MODEL / mesin_openvino.FOLDER_MODEL_BAWAAN, "GPU")
                hasil = banding_mesin.bandingkan(Transkriptor(petunjuk=""), mesin, wav, durasi, tahap)
            self._uji_mesin = {"aktif": False, "tahap": "", "hasil": hasil, "durasi": round(durasi, 1), "galat": ""}
        except Exception as e:  # pengujian tidak boleh mengganggu Simak: laporkan saja
            self._uji_mesin = {"aktif": False, "tahap": "", "hasil": None, "durasi": 0.0,
                               "galat": f"Pengujian gagal ({type(e).__name__}). Coba lagi nanti."}

    def pilih_mesin(self, kode):
        """Simpan pilihan mesin. Pilihan GPU hanya diterima bila paket, model, dan GPU-nya ada."""
        if kode not in PILIHAN_MESIN:
            return {"ok": False, "pesan": "Mesin transkrip tidak dikenal."}
        info = self.info_mesin()
        if kode == "openvino-gpu" and not info["siap_gpu"]:
            if not info["paket"]:
                return {"ok": False, "pesan": "Komponen mesin cepat belum terpasang di Simak ini."}
            if not info["ada_gpu"]:
                return {"ok": False, "pesan": "GPU yang didukung tidak ditemukan di laptop ini."}
            return {"ok": False, "pesan": "Unduh modelnya dulu."}
        pengaturan.simpan({"mesin_transkrip": kode})
        return dict(self.info_mesin(), ok=True)

    def mulai_unduh_mesin(self):
        """Unduh model mesin cepat. Dipanggil hanya setelah pemakai menekan Unduh."""
        return {"ok": self._pengunduh_mesin.mulai()}

    def status_unduh_mesin(self):
        return self.info_mesin()

    def batal_unduh_mesin(self):
        self._pengunduh_mesin.batal()
        return True

    def ambil_pengaturan(self):
        """Isi halaman Pengaturan: nilai sekarang, pilihan yang tersedia, dan kamus istilah."""
        atur = pengaturan.baca()
        whisper = sorted(p.name.removeprefix("faster-whisper-") for p in lokasi.MODEL.glob("faster-whisper-*") if p.is_dir())
        try:
            kamus = [{"benar": i.benar, "arti": i.arti, "salah": ", ".join(i.salah)} for i in glosarium.baca_glosarium()]
        except FileNotFoundError:
            kamus = []
        return {
            "nilai": {k: atur.get(k) for k in BOLEH_DIATUR},
            "pilihan": {
                "template_bawaan": [{"kode": t.kode, "nama": t.nama, "deskripsi": t.deskripsi, "cocok_untuk": t.cocok_untuk}
                                    for t in daftar_template()],
                "model_ai": self._buat_ai().model_terpasang() or [atur["model_ai"]],
                "model_whisper": whisper or [atur["model_whisper"]],
            },
            "kamus": kamus,
            "folder_rekaman": str(self._folder_rekaman),
            "disk": self.sisa_disk(),
            "penyimpanan": self.rincian_penyimpanan(),
            "awan": self.status_awan(),
        }

    def simpan_pengaturan(self, perubahan):
        bersih = {}
        for k, v in (perubahan or {}).items():
            if k not in BOLEH_DIATUR:
                continue
            if isinstance(BOLEH_DIATUR[k], bool):
                bersih[k] = bool(v)
            elif isinstance(BOLEH_DIATUR[k], float):
                try:
                    bersih[k] = min(1.5, max(0.75, float(v)))
                except (TypeError, ValueError):
                    return {"ok": False, "pesan": "Ukuran tampilan tidak dikenal."}
            else:
                v = " ".join(str(v or "").split())[:60]
                if not v:
                    return {"ok": False, "pesan": "Isian tidak boleh kosong."}
                if k in PILIHAN_TAMPILAN and v not in PILIHAN_TAMPILAN[k]:
                    return {"ok": False, "pesan": "Pilihan tampilan tidak dikenal."}
                if k == "tema" and v not in TEMA:
                    return {"ok": False, "pesan": "Tema tidak dikenal."}
                if k == "mesin_transkrip" and v not in PILIHAN_MESIN:
                    return {"ok": False, "pesan": "Mesin transkrip tidak dikenal."}
                if k == "model_gemini" and not penyedia.POLA_MODEL.fullmatch(v):
                    return {"ok": False, "pesan": "Nama model Gemini tidak valid. Salin dari AI Studio, misalnya gemini-3.6-flash."}
                bersih[k] = v
        pengaturan.simpan(bersih)
        return dict(self.ambil_pengaturan(), ok=True)

    # Putar audio, betulkan transkrip, pemberitahuan Windows

    def potong_audio(self, rapat_id, detik, panjang=20.0):
        """Potongan suara mulai `detik` untuk diputar tampilan, sebagai data URL WAV."""
        simpan = self._buka()
        try:
            r = simpan.ambil_rapat(rapat_id)
        finally:
            simpan.tutup()
        hasil = putar.potongan(r.folder, float(detik), float(panjang)) if r and r.folder.exists() else None
        if hasil is None:
            return {"ok": False, "pesan": "Audio rapat ini tidak ada lagi (mungkin sudah dihapus)."}
        data, lama = hasil
        return {"ok": True, "mulai": float(detik), "lama": lama, "habis": lama < float(panjang) - 0.5,
                "data": "data:audio/wav;base64," + base64.b64encode(data).decode()}

    def ubah_teks_segmen(self, rapat_id, indeks, teks):
        """Betulkan satu kalimat. Bila yang diganti satu istilah pendek, usulkan masuk kamus."""
        teks = " ".join((teks or "").split())
        if not teks:
            return {"ok": False, "pesan": "Kalimat tidak boleh kosong."}
        simpan = self._buka()
        try:
            segmen = simpan.ambil_segmen(rapat_id)
            if not 0 <= int(indeks) < len(segmen):
                return {"ok": False, "pesan": "Kalimat tidak ditemukan."}
            lama = segmen[int(indeks)].teks
            simpan.ubah_teks_segmen(rapat_id, int(indeks), teks)
        finally:
            simpan.tutup()
        return {"ok": True, "rapat": self.ambil_rapat(rapat_id), "usul": usulan_kamus(lama, teks)}

    def _saat_antrean_berubah(self, rapat_id):
        """Dipanggil antrean: beri tahu lewat Windows saat rapat selesai, tertahan, atau gagal diproses."""
        simpan = self._buka()
        try:
            baris = simpan.ambil_antrean(rapat_id)
            r = simpan.ambil_rapat(rapat_id)
        finally:
            simpan.tutup()
        if not baris or not r or baris["status"] not in PESAN_SELESAI:
            return
        kunci = (baris["status"], baris["diperbarui"])
        if self._sudah_diberi_tahu.get(rapat_id) == kunci:
            return
        self._sudah_diberi_tahu[rapat_id] = kunci
        self._beri_tahu_windows(PESAN_SELESAI[baris["status"]], ISI_RAHASIA if r.rahasia else r.judul)

    # Layanan AI awan: kunci hanya bisa ditulis dan ditanya "ada atau tidak", tidak pernah dibaca kembali

    def _nama_kunci(self, kode):
        return penyedia.NAMA_KUNCI_GEMINI if kode == "gemini" else kode

    def _ada_kunci(self, kode):
        try:
            return brankas.ada(self._nama_kunci(kode))
        except OSError:
            return False

    def _status_suara(self, atur):
        """Transkrip suara lewat awan: pilihan, persetujuan audio, dan layanan yang punya endpoint transkripsi."""
        pilihan = atur.get("transkrip_awan") or "lokal"
        setuju = atur.get("awan_suara_setuju") or []
        bahasa = atur.get("bahasa_deepgram")
        return {"pilihan": pilihan, "aktif": transkrip_awan.suara_boleh(atur),
                "nama": nama_layanan(pilihan) if pilihan in SUARA else "Whisper di laptop",
                "bahasa_deepgram": bahasa if bahasa in BAHASA_DEEPGRAM else "id",
                "layanan": [{"kode": k, "nama": nama_layanan(k), "ada_kunci": self._ada_kunci(k), "disetujui": k in setuju,
                             "model": transkrip_awan.model_suara(k, atur), "model_bawaan": info_suara(k)["suara_model"],
                             "khusus_suara": k in LAYANAN_SUARA, "situs": info_suara(k)["situs"],
                             "harga": info_suara(k)["harga"], "catatan": info_suara(k).get("catatan", "")}
                            for k in SUARA]}

    def pilih_transkrip(self, kode, konfirmasi=False):
        """Pilih 'lokal' atau layanan awan untuk transkrip. Suara rapat dikirim, jadi persetujuannya terpisah dari ringkasan."""
        if kode == "lokal":
            pengaturan.simpan({"transkrip_awan": ""})
            return dict(self.status_awan(), ok=True)
        if kode not in SUARA:
            return {"ok": False, "pesan": "Layanan ini belum punya transkripsi."}
        if not self._ada_kunci(kode):
            tempat = "di kolom kunci pada blok ini" if kode in LAYANAN_SUARA else "di Penyedia ringkasan"
            return {"ok": False, "pesan": f"Simpan kunci {nama_layanan(kode)} dulu ({tempat})."}
        atur = pengaturan.baca()
        if not (konfirmasi or kode in (atur.get("awan_suara_setuju") or [])):
            return {"ok": False, "perlu_konfirmasi": True, "nama": nama_layanan(kode)}
        pengaturan.simpan({"transkrip_awan": kode, "awan_suara_setuju": sorted(set(atur.get("awan_suara_setuju") or []) | {kode})})
        return dict(self.status_awan(), ok=True)

    def atur_model_suara(self, kode, model):
        model = (model or "").strip()
        if kode not in SUARA or not transkrip_awan.POLA_MODEL_SUARA.fullmatch(model):
            return {"ok": False, "pesan": "Nama model tidak valid. Salin dari situs layanan, misalnya whisper-large-v3-turbo."}
        daftar = dict(pengaturan.baca().get("model_suara") or {})
        daftar[kode] = model
        pengaturan.simpan({"model_suara": daftar})
        return dict(self.status_awan(), ok=True)

    def atur_bahasa_suara(self, bahasa):
        """Bahasa transkrip Deepgram: id (bawaan) atau multi untuk rapat yang bercampur bahasa."""
        if bahasa not in BAHASA_DEEPGRAM:
            return {"ok": False, "pesan": "Bahasa tidak dikenal."}
        pengaturan.simpan({"bahasa_deepgram": bahasa})
        return dict(self.status_awan(), ok=True)

    def uji_suara(self, kode):
        """Satu permintaan kecil berisi nada tetap (bukan suara rapat), hanya bila pemakai menekan tombol Uji."""
        if kode not in SUARA:
            return {"ok": False, "pesan": "Layanan ini belum punya transkripsi."}
        try:
            transkrip_awan.uji_suara(kode)
        except ValueError:
            return {"ok": False, "pesan": "Pengaturan layanan belum lengkap (nama model)."}
        except ai_lokal.AITidakTersedia as e:
            return {"ok": False, "pesan": str(e)}
        return {"ok": True, "pesan": f"Terhubung ke {nama_layanan(kode)} untuk transkrip."}

    def status_awan(self):
        atur = pengaturan.baca()
        dipilih = atur.get("penyedia", "lokal")
        layanan = []
        for kode, d in LAYANAN.items():
            layanan.append({
                "kode": kode, "nama": d["nama"], "situs": d["situs"], "harga": d["harga"], "catatan": d.get("catatan", ""),
                "model": model_layanan(kode, atur), "model_bawaan": d["model"], "ada_kunci": self._ada_kunci(kode),
                "dipilih": dipilih == kode, "disetujui": penyedia.disetujui(kode, atur),
                "alamat": (atur.get("alamat_lainnya") or "") if kode == "lainnya" else "",
                "model_usang": model_usang(kode, atur),
            })
        return {"penyedia": dipilih, "nama_penyedia": nama_layanan(dipilih) if dipilih in LAYANAN else "AI di laptop",
                "ada_kunci": dipilih in LAYANAN and self._ada_kunci(dipilih),
                "dikonfirmasi": dipilih in LAYANAN and penyedia.disetujui(dipilih, atur),
                "aktif": penyedia.awan_boleh(atur), "layanan": layanan, "suara": self._status_suara(atur)}

    def buka_situs(self, kode):
        """Buka halaman pembuatan kunci di browser. Alamatnya hanya dari daftar tetap, bukan dari tampilan."""
        situs = (LAYANAN.get(kode) or LAYANAN_SUARA.get(kode) or {}).get("situs")
        if not situs:
            return {"ok": False}
        webbrowser.open("https://" + situs)
        return {"ok": True}

    def simpan_kunci(self, kode, nilai):
        """Simpan kunci layanan di Windows Credential Manager. Hasilnya tidak pernah memuat kunci."""
        if kode not in LAYANAN and kode not in LAYANAN_SUARA:
            return {"ok": False, "pesan": "Layanan tidak dikenal."}
        nilai = (nilai or "").strip()
        if not 20 <= len(nilai) <= 300 or any(c.isspace() for c in nilai):
            return {"ok": False, "pesan": "Kunci tampak tidak lengkap. Salin ulang seluruhnya dari situs layanan."}
        try:
            brankas.simpan(self._nama_kunci(kode), nilai)
        except OSError:
            return {"ok": False, "pesan": "Kunci tidak bisa disimpan di Windows Credential Manager."}
        return dict(self.status_awan(), ok=True)

    def hapus_kunci(self, kode):
        if kode in LAYANAN or kode in LAYANAN_SUARA:
            try:
                brankas.hapus(self._nama_kunci(kode))
            except OSError:
                return {"ok": False, "pesan": "Kunci tidak bisa dihapus dari Windows Credential Manager."}
            if pengaturan.baca().get("penyedia") == kode:
                pengaturan.simpan({"penyedia": "lokal"})  # tanpa kunci, tidak ada jalan ke awan
            if pengaturan.baca().get("transkrip_awan") == kode:
                pengaturan.simpan({"transkrip_awan": ""})
        return dict(self.status_awan(), ok=True)

    def pilih_penyedia(self, kode, konfirmasi=False):
        """Pilih 'lokal' atau satu layanan awan. Layanan awan perlu kunci dan persetujuan privasi (sekali per layanan)."""
        if kode == "lokal":
            pengaturan.simpan({"penyedia": "lokal"})
            return dict(self.status_awan(), ok=True)
        if kode not in LAYANAN:
            return {"ok": False, "pesan": "Layanan tidak dikenal."}
        atur = pengaturan.baca()
        if kode == "lainnya" and alamat_layanan("lainnya", atur) is None:
            return {"ok": False, "pesan": "Isi alamat layanan (https) dulu."}
        if not self._ada_kunci(kode):
            return {"ok": False, "pesan": f"Simpan kunci {nama_layanan(kode)} dulu."}
        if not (konfirmasi or penyedia.disetujui(kode, atur)):
            return {"ok": False, "perlu_konfirmasi": True, "nama": nama_layanan(kode)}
        setuju = sorted(set(atur.get("awan_setuju") or []) | {kode})
        perubahan = {"penyedia": kode, "awan_setuju": setuju}
        if kode == "gemini":
            perubahan["awan_dikonfirmasi"] = True
        pengaturan.simpan(perubahan)
        return dict(self.status_awan(), ok=True)

    def atur_model_layanan(self, kode, model):
        model = (model or "").strip()
        if kode not in LAYANAN or kode == "gemini":
            return {"ok": False, "pesan": "Layanan tidak dikenal."}
        if not POLA_MODEL_AWAN.fullmatch(model):
            return {"ok": False, "pesan": "Nama model tidak valid. Salin dari situs layanan, misalnya deepseek-flash."}
        daftar = dict(pengaturan.baca().get("model_layanan") or {})
        daftar[kode] = model
        pengaturan.simpan({"model_layanan": daftar})
        return dict(self.status_awan(), ok=True)

    def ganti_model_usang(self, kode):
        """Ganti model usang dengan penggantinya, hanya setelah pemakai menekan Ganti di spanduk."""
        usang = model_usang(kode)
        if usang is None:
            return {"ok": False, "pesan": "Model ini tidak perlu diganti."}
        if kode == "gemini":
            pengaturan.simpan({"model_gemini": usang["pengganti"]})
        else:
            daftar = dict(pengaturan.baca().get("model_layanan") or {})
            daftar[kode] = usang["pengganti"]
            pengaturan.simpan({"model_layanan": daftar})
        return dict(self.status_awan(), ok=True)

    def abaikan_model_usang(self, kode):
        """Pemakai memilih Biarkan: spanduk untuk model ini tidak muncul lagi (tetap bisa diganti manual)."""
        usang = model_usang(kode)
        if usang is not None:
            diabaikan = sorted(set(pengaturan.baca().get("model_usang_diabaikan") or []) | {f"{kode}:{usang['model']}"})
            pengaturan.simpan({"model_usang_diabaikan": diabaikan})
        return dict(self.status_awan(), ok=True)

    def atur_alamat_lainnya(self, alamat):
        """Alamat layanan buatan sendiri. Mengganti alamat membatalkan persetujuan lama, karena datanya ke tujuan baru."""
        bersih = alamat_lainnya_valid(alamat)
        if bersih is None:
            return {"ok": False, "pesan": "Alamat harus diawali https:// dan berupa nama situs, bukan alamat IP atau komputer lokal."}
        atur = pengaturan.baca()
        perubahan = {"alamat_lainnya": bersih,
                     "awan_setuju": [k for k in (atur.get("awan_setuju") or []) if k != "lainnya"]}
        if atur.get("penyedia") == "lainnya" and bersih != atur.get("alamat_lainnya"):
            perubahan["penyedia"] = "lokal"
        pengaturan.simpan(perubahan)
        return dict(self.status_awan(), ok=True)

    def uji_koneksi(self, kode):
        """Satu permintaan kecil berisi teks tetap (bukan isi rapat), hanya bila pemakai menekan tombol Uji."""
        if kode not in LAYANAN:
            return {"ok": False, "pesan": "Layanan tidak dikenal."}
        atur = pengaturan.baca()
        try:
            if kode == "gemini":
                ai = penyedia.AIGemini(model=atur.get("model_gemini"), jeda=())
            else:
                kelas = penyedia.AIAnthropic if LAYANAN[kode]["jenis"] == "anthropic" else penyedia.AIOpenAI
                ai = kelas(kode, model=model_layanan(kode, atur), jeda=(), batas_waktu=40)
            jawaban = ai.tanya("Balas dengan satu kata saja.", "Balas hanya dengan kata: siap")
        except ValueError:
            return {"ok": False, "pesan": "Pengaturan layanan belum lengkap (alamat atau nama model)."}
        except ai_lokal.AITidakTersedia as e:
            return {"ok": False, "pesan": str(e)}
        return {"ok": True, "pesan": f"Terhubung ke {nama_layanan(kode)}. Model menjawab: {jawaban.strip()[:40]}"}

    # Cadangan, pemulihan, dan pemindahan data. Berkas dipilih lewat dialog di Python; tampilan tidak pernah mengirim lokasi berkas.

    def _alasan_data_sibuk(self):
        if self.sedang_merekam():
            return "Simak sedang merekam. Selesaikan rekaman dulu."
        simpan = self._buka()
        try:
            aktif = any(b["status"] in AKTIF for b in simpan.ambil_antrean())
        finally:
            simpan.tutup()
        return "Ada rapat yang sedang diproses. Tunggu sampai selesai." if aktif else ""

    def _dialog(self, jenis, **kw):
        if self._jendela is None:
            return None
        import webview

        hasil = self._jendela.create_file_dialog(getattr(webview, jenis), **kw)
        if not hasil:
            return None
        return Path(hasil if isinstance(hasil, str) else hasil[0])

    def buat_cadangan_data(self):
        """Simpan cadangan (database, pengaturan, kamus, template) sebagai satu berkas zip. Rekaman suara dan kunci tidak ikut."""
        path = self._dialog("SAVE_DIALOG", directory=str(Path.home() / "Documents"),
                            save_filename=f"Cadangan-Simak-{datetime.now():%d-%m-%Y}.zip", file_types=("Cadangan Simak (*.zip)",))
        if path is None:
            return {"ok": False, "batal": True}
        try:
            hasil = data_pindah.buat_cadangan(self._path_db, path.with_suffix(".zip"), pengaturan.FILE_PENGATURAN, lokasi.KONFIGURASI)
        except OSError:
            return {"ok": False, "pesan": "Cadangan tidak bisa ditulis di lokasi itu. Pilih folder lain."}
        return dict(hasil, ok=True)

    def pilih_cadangan(self):
        """Langkah 1 pemulihan: pilih berkas, periksa, tampilkan ringkasannya. Belum ada yang diganti."""
        path = self._dialog("OPEN_DIALOG", file_types=("Cadangan Simak (*.zip)",))
        if path is None:
            return {"ok": False, "batal": True}
        try:
            info = data_pindah.periksa_cadangan(path)
        except ValueError as e:
            return {"ok": False, "pesan": str(e)}
        self._cadangan_dipilih = path
        return {"ok": True, "jumlah_rapat": info.get("jumlah_rapat", 0), "dibuat": info.get("dibuat", "")}

    def pulihkan_cadangan(self):
        """Langkah 2, hanya setelah pemakai menyetujui: ganti data sekarang dengan isi cadangan yang dipilih."""
        path = getattr(self, "_cadangan_dipilih", None)
        if path is None:
            return {"ok": False, "pesan": "Pilih berkas cadangan dulu."}
        sibuk = self._alasan_data_sibuk()
        if sibuk:
            return {"ok": False, "pesan": sibuk}
        try:
            hasil = data_pindah.pulihkan(self._path_db, path, pengaturan.FILE_PENGATURAN, lokasi.KONFIGURASI)
        except (ValueError, OSError) as e:
            return {"ok": False, "pesan": str(e)}
        self._cadangan_dipilih = None
        return dict(hasil, ok=True)

    def pilih_data_lama(self):
        """Langkah 1 pemindahan: pilih notula.db lama (misalnya dari versi Python), hitung yang akan disalin."""
        path = self._dialog("OPEN_DIALOG", file_types=("Database Simak lama (notula.db;*.db)", "Semua file (*.*)"))
        if path is None:
            return {"ok": False, "batal": True}
        try:
            info = data_pindah.pratinjau_pemindahan(path, self._path_db)
        except ValueError as e:
            return {"ok": False, "pesan": str(e)}
        self._data_lama = path
        return dict(info, ok=True)

    def pindahkan_data_lama(self):
        """Langkah 2, hanya setelah pemakai menyetujui: salin rapat baru dari data lama. Data lama tidak diubah."""
        path = getattr(self, "_data_lama", None)
        if path is None:
            return {"ok": False, "pesan": "Pilih database lama dulu."}
        sibuk = self._alasan_data_sibuk()
        if sibuk:
            return {"ok": False, "pesan": sibuk}
        try:
            hasil = data_pindah.pindahkan(path, self._path_db, self._folder_rekaman)
        except (ValueError, OSError) as e:
            return {"ok": False, "pesan": str(e)}
        self._data_lama = None
        return dict(hasil, ok=True)

    # Penyimpanan: rincian pemakaian dan pembersihan (semua yang dibuang masuk Recycle Bin)

    def _folder_sementara(self):
        return sorted(p for p in Path(FOLDER_SEMENTARA).glob(POLA_SEMENTARA) if p.is_dir())

    def _cadangan_lama(self):
        """Cadangan database selain yang terbaru (paling banyak SIMPAN_CADANGAN disimpan)."""
        folder = Path(self._path_db).parent / "cadangan"
        semua = sorted(folder.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True) if folder.exists() else []
        return semua, semua[SIMPAN_CADANGAN:]

    def _audio_lama(self, simpan, hari):
        """Rapat yang audionya boleh dibuang: sudah ada transkrip, lebih tua dari `hari`, tidak sedang dipakai."""
        batas = datetime.now() - timedelta(days=hari)
        hasil = []
        for r in simpan.daftar_rapat():
            wav = file_audio(r.folder)
            if wav and r.mulai < batas and simpan.ambil_segmen(r.id) and not self._boleh_diubah(simpan, r.id):
                hasil.append((r, wav))
        return hasil

    def rincian_penyimpanan(self):
        simpan = self._buka()
        try:
            audio = []
            for r in simpan.daftar_rapat():
                wav = file_audio(r.folder)
                if wav:
                    audio.append({"rapat_id": r.id, "judul": r.judul, "tanggal": tanggal_pendek(r.mulai), "mb": ukuran_mb(wav)})
        finally:
            simpan.tutup()
        semua, lama = self._cadangan_lama()
        sementara = self._folder_sementara()
        return {
            "audio": audio, "audio_mb": round(sum(a["mb"] for a in audio), 1),
            "cadangan": {"jumlah": len(semua), "mb": ukuran_mb(semua), "lebih": len(lama)},
            "sementara": {"jumlah": len(sementara), "mb": ukuran_mb(sementara)},
        }

    def bersihkan_sementara(self):
        """Buang salinan uji dan file sementara Simak, serta cadangan database yang lebih lama dari 3 terbaru."""
        buang = self._folder_sementara() + self._cadangan_lama()[1]
        mb = ukuran_mb(buang)
        for p in buang:
            self._buang(p)
        return dict(self.ambil_pengaturan(), ok=True, dibuang_mb=mb, dibuang=len(buang))

    def hapus_audio_lama(self, hari, coba=True):
        """`coba=True`: hanya hitung berapa rapat dan berapa MB. `coba=False`: buang audionya ke Recycle Bin."""
        try:
            hari = max(0, int(hari))
        except (TypeError, ValueError):
            return {"ok": False, "pesan": "Jumlah hari tidak dikenal."}
        simpan = self._buka()
        try:
            calon = self._audio_lama(simpan, hari)
        finally:
            simpan.tutup()
        hasil = {"ok": True, "jumlah": len(calon), "mb": ukuran_mb([w for _, ws in calon for w in ws])}
        if not coba:
            for _, wav in calon:
                for w in wav:
                    self._buang(w)
            hasil.update(self.ambil_pengaturan(), ok=True)
        return hasil

    def simpan_istilah(self, benar, arti="", salah="", lama=None):
        galat = glosarium.simpan_istilah(benar, arti, salah, lama=lama)
        return {"ok": False, "pesan": galat} if galat else dict(self.ambil_pengaturan(), ok=True)

    def hapus_istilah(self, benar):
        glosarium.hapus_istilah(benar)
        return dict(self.ambil_pengaturan(), ok=True)

    # Jendela tanpa bingkai: tombol kecilkan, perbesar, tutup

    def kecilkan(self):
        """Tombol kuning. Saat merekam, jendela utama berganti jendela mini (biasanya karena pindah ke Zoom)."""
        if self.sedang_merekam() and self._buka_mini and pengaturan.baca().get("jendela_mini", True):
            self._buka_mini()
            return "mini"
        if self._jendela:
            self._jendela.minimize()
        return "taskbar"

    def atur_judul(self, teks):
        """Judul di bilah Windows dan taskbar, misalnya 'Simak · Persiapan PRK'."""
        if self._jendela:
            self._jendela.set_title(str(teks)[:120])

    def atur_bilah_gelap(self, gelap):
        """Bilah judul Windows ikut mode gelap (Windows 10 versi 1809 ke atas). Gagal diam-diam di versi lama."""
        try:
            import ctypes

            hwnd = ctypes.c_void_p(int(self._jendela.native.Handle.ToInt64()))
            nilai = ctypes.c_int(1 if gelap else 0)
            for atribut in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE: nomor baru, lalu nomor lama
                if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, atribut, ctypes.byref(nilai), ctypes.sizeof(nilai)) == 0:
                    break
        except Exception:
            pass

    def perbesar(self, besar):
        if self._jendela:
            self._jendela.maximize() if besar else self._jendela.restore()

    def tutup(self):
        if self._jendela:
            self._jendela.destroy()
