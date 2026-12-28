"""Bagian Jembatan untuk tanya jawab rapat, folder Obsidian, dan Notion. Dipakai sebagai kelas induk `Jembatan`."""

import threading
import webbrowser
from pathlib import Path

from notula import ai_lokal, catatan_md, notion, pengaturan, tanya
from notula import kunci as brankas
from notula.notulen import peserta
from notula.pemakaian import bungkus
from notula.transkripsi import jam

MAKS_PERTANYAAN = 400
TANYA_KOSONG = {"aktif": False, "rapat_id": None, "pertanyaan": "", "teks": "", "galat": "", "hasil": None}


class IntegrasiMixin:
    def _siapkan_integrasi(self):
        self._tanya = dict(TANYA_KOSONG)
        self._batal_tanya = threading.Event()

    # Tanya rapat

    def mulai_tanya(self, rapat_id, pertanyaan, semua=False):
        """Jawab pertanyaan dari satu rapat atau semua rapat, di latar belakang. Hasilnya lewat status_tanya."""
        pertanyaan = " ".join((pertanyaan or "").split())
        if len(pertanyaan) < 4:
            return {"ok": False, "pesan": "Tulis pertanyaannya dulu."}
        if len(pertanyaan) > MAKS_PERTANYAAN:
            return {"ok": False, "pesan": f"Pertanyaan terlalu panjang. Paling banyak {MAKS_PERTANYAAN} huruf."}
        if self._tanya["aktif"]:
            return {"ok": False, "pesan": "Pertanyaan lain sedang dijawab."}
        self._batal_tanya.clear()
        self._tanya = dict(TANYA_KOSONG, aktif=True, rapat_id=rapat_id, pertanyaan=pertanyaan)
        threading.Thread(target=self._kerjakan_tanya, args=(rapat_id, pertanyaan, bool(semua)), daemon=True).start()
        return {"ok": True}

    def _sumber_tanya(self, simpan, ai, rapat_id, pertanyaan, semua):
        """(sumber terpilih, jumlah rapat Rahasia yang dilewati)."""
        lewat = 0
        if semua:
            rapat = simpan.daftar_rapat()
            if getattr(ai, "memakai_awan", False):
                lewat = sum(r.rahasia for r in rapat)
                rapat = [r for r in rapat if not r.rahasia]
        else:
            rapat = [simpan.ambil_rapat(rapat_id)]
        potongan, ringkasan = [], []
        for r in filter(None, rapat):
            kode = simpan.daftar_ringkasan(r.id)
            isi = simpan.ambil_ringkasan(r.id, kode[0])["isi"] if kode else ""
            ringkasan += tanya.potong_ringkasan(r, isi)
            potongan += tanya.potong_transkrip(r, simpan.segmen_bernama(r.id))
        if semua:
            return tanya.pilih(pertanyaan, ringkasan + potongan), lewat
        # Satu rapat: ringkasan selalu ikut, karena "apa keputusannya?" sering tidak memuat kata yang diucapkan di rapat
        cocok = tanya.pilih(pertanyaan, ringkasan, 3) or ringkasan[:3]
        return cocok + tanya.pilih(pertanyaan, potongan, tanya.MAKS_SUMBER - len(cocok)), 0

    def _kerjakan_tanya(self, rapat_id, pertanyaan, semua):
        def selesai(**nilai):
            self._tanya = dict(self._tanya, aktif=False, teks="", **nilai)

        def aliran(potongan):
            self._tanya["teks"] = "" if potongan is None else self._tanya["teks"] + potongan

        simpan = self._buka()
        try:
            ai = bungkus((getattr(self._antrean, "buat_ai", None) or self._buat_ai)())
            sumber, lewat = self._sumber_tanya(simpan, ai, rapat_id, pertanyaan, semua)
            if any(p.rahasia for p in sumber) and hasattr(ai, "hanya_lokal"):
                ai.hanya_lokal()
            try:
                if sumber:
                    ai.periksa_siap()
                h = tanya.jawab(ai, pertanyaan, sumber, batal=self._batal_tanya.is_set, aliran=aliran)
            finally:
                simpan.catat_pemakaian(None if semua else rapat_id, ai.kosongkan())
            h["sumber"] = [{"nomor": n, "rapat_id": p.rapat_id, "judul": p.judul, "waktu": "" if p.detik is None else jam(p.detik)}
                           for n, p in enumerate(sumber, 1) if n in h["rujukan"]]
            h["rahasia_dilewati"] = lewat
            h["awan"] = bool(sumber) and bool(getattr(ai, "memakai_awan", False))
            selesai(hasil=h)
        except Exception as e:
            pesan = str(e) if isinstance(e, ai_lokal.AITidakTersedia) else f"Pertanyaan tidak bisa dijawab ({type(e).__name__}). Coba lagi."
            selesai(galat="Dibatalkan." if self._batal_tanya.is_set() else pesan)
        finally:
            simpan.tutup()

    def status_tanya(self):
        return dict(self._tanya)

    def batalkan_tanya(self):
        self._batal_tanya.set()
        return True

    # Obsidian dan Notion

    def status_integrasi(self):
        atur = pengaturan.baca()
        folder = atur.get("folder_obsidian") or ""
        try:
            ada = brankas.ada(notion.NAMA_KUNCI)
        except OSError:
            ada = False
        return {"obsidian": {"folder": folder, "ada": bool(folder) and Path(folder).is_dir()},
                "notion": {"terhubung": ada and bool(atur.get("notion_halaman")), "judul": atur.get("notion_judul") or ""}}

    def pilih_folder_obsidian(self):
        folder = self._dialog("FOLDER_DIALOG")
        if folder is None:
            return {"ok": False, "batal": True}
        pengaturan.simpan({"folder_obsidian": str(folder)})
        return dict(self.status_integrasi(), ok=True)

    def lupakan_folder_obsidian(self):
        """Hanya melupakan lokasinya. Catatan yang sudah disimpan di folder itu tidak disentuh."""
        pengaturan.simpan({"folder_obsidian": ""})
        return dict(self.status_integrasi(), ok=True)

    def _bahan_catatan(self, simpan, rapat_id, kode):
        r, ring = simpan.ambil_rapat(rapat_id), simpan.ambil_ringkasan(rapat_id, kode)
        return r, ring["isi"] if ring else "", simpan.segmen_bernama(rapat_id), simpan.tugas_selesai(rapat_id)

    def simpan_obsidian(self, rapat_id, kode, cara="", setuju_rahasia=False):
        """Tulis catatan rapat ke folder Obsidian. `cara` untuk berkas yang sudah ada: 'timpa' atau 'salinan'."""
        folder = pengaturan.baca().get("folder_obsidian") or ""
        if not folder:
            return {"ok": False, "perlu_folder": True, "pesan": "Pilih folder Obsidian dulu di Pengaturan, bagian Obsidian dan Notion."}
        if not Path(folder).is_dir():
            return {"ok": False, "perlu_folder": True, "pesan": "Folder Obsidian tidak ditemukan. Mungkin dipindah atau drive-nya belum tersambung."}
        simpan = self._buka()
        try:
            r, ringkasan, segmen, selesai = self._bahan_catatan(simpan, rapat_id, kode)
            bab = simpan.ambil_bab(rapat_id)
        finally:
            simpan.tutup()
        if r.rahasia and not setuju_rahasia:
            return {"ok": False, "konfirmasi": "rahasia"}
        path = Path(folder) / catatan_md.nama_berkas(r.judul, r.mulai)
        if path.exists() and cara == "salinan":
            path = catatan_md.nama_salinan(path)
        elif path.exists() and cara != "timpa":
            return {"ok": False, "konfirmasi": "ada", "nama": path.name}
        try:
            catatan_md.tulis(path, catatan_md.susun(r, peserta(segmen), ringkasan, bab, segmen, selesai))
        except OSError:
            return {"ok": False, "pesan": "Catatan tidak bisa ditulis ke folder Obsidian. Periksa izin folder dan ruang disk."}
        return {"ok": True, "nama": path.name}

    def hubungkan_notion(self, token, tautan):
        """Uji token dan halaman tujuan ke Notion, lalu simpan. Token tidak disimpan bila ujinya gagal."""
        token = (token or "").strip()
        if not 20 <= len(token) <= 300 or not token.isascii() or any(c.isspace() for c in token):
            return {"ok": False, "pesan": "Token tampak tidak lengkap. Salin ulang seluruhnya dari Notion."}
        halaman = notion.id_halaman(tautan)
        if halaman is None:
            return {"ok": False, "pesan": "Tautan halaman tidak dikenal. Di Notion, buka halaman tujuan, lalu salin tautannya."}
        try:
            judul = notion.Notion(token).uji(halaman)
            brankas.simpan(notion.NAMA_KUNCI, token)
        except notion.GalatNotion as e:
            return {"ok": False, "pesan": str(e)}
        except OSError:
            return {"ok": False, "pesan": "Token tidak bisa disimpan di Windows Credential Manager."}
        pengaturan.simpan({"notion_halaman": halaman, "notion_judul": judul[:120]})
        return dict(self.status_integrasi(), ok=True)

    def putuskan_notion(self):
        try:
            brankas.hapus(notion.NAMA_KUNCI)
        except OSError:
            return {"ok": False, "pesan": "Token tidak bisa dihapus dari Windows Credential Manager."}
        pengaturan.simpan({"notion_halaman": "", "notion_judul": ""})
        return dict(self.status_integrasi(), ok=True)

    def kirim_notion(self, rapat_id, kode, dengan_transkrip=True):
        simpan = self._buka()
        try:
            r, ringkasan, segmen, selesai = self._bahan_catatan(simpan, rapat_id, kode)
        finally:
            simpan.tutup()
        keterangan = f"{r.mulai:%d-%m-%Y %H.%M}" + (f" · {jam(r.durasi_detik)}" if r.durasi_detik else "")
        if segmen:
            keterangan += " · Peserta: " + ", ".join(peserta(segmen))
        try:
            alamat = notion.Notion().kirim(pengaturan.baca().get("notion_halaman") or "", r, keterangan, ringkasan, segmen,
                                           selesai, bool(dengan_transkrip))
        except notion.GalatNotion as e:
            return {"ok": False, "pesan": str(e), "sebagian": bool(e.alamat)}
        except OSError:
            return {"ok": False, "pesan": "Token Notion tidak bisa dibaca dari Windows Credential Manager."}
        self._halaman_notion = alamat
        return {"ok": True}

    def buka_halaman_notion(self):
        """Buka halaman yang terakhir dikirim. Alamatnya dari jawaban Notion di Python, bukan dari tampilan."""
        alamat = getattr(self, "_halaman_notion", "")
        if not alamat.startswith(("https://www.notion.so/", "https://app.notion.com/", "https://notion.so/")):
            return {"ok": False}
        webbrowser.open(alamat)
        return {"ok": True}
