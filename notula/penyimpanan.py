"""Penyimpanan rapat dan transkrip di SQLite, plus satu folder audio per rapat.

Satu rapat = satu baris di tabel `rapat` dan satu folder berisi file audio aslinya.
Transkrip disimpan per segmen (potongan kalimat) di tabel `segmen`, supaya setiap
kalimat punya waktu mulai yang bisa dirujuk dari notulen.
"""

import json
import re
import sqlite3
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from notula import migrasi
from notula.migrasi import ALIAS_TEMPLATE  # noqa: F401  (dipakai modul lain lewat penyimpanan)

STATUS_MEREKAM = "merekam"
STATUS_DIREKAM = "direkam"
STATUS_DITRANSKRIP = "ditranskrip"

# Jenis rapat; kosong berarti belum dipilih (sama dengan pembicara.JENIS_*)
JENIS_RAPAT = ("", "online", "tatap_muka", "campuran")
ASAL_RAPAT = ("rekam", "impor")
JENIS_MOMEN = ("tanda", "catatan")
AMBANG_SARAN = 0.55  # kemiripan minimal (kosinus) untuk menyarankan nama; belum diuji dengan rekaman nyata
SELISIH_SARAN = 0.08  # harus lebih mirip dari nama terdekat berikutnya, kalau tidak tidak disarankan
KOLOM_RAPAT = "id, judul, mulai, durasi_detik, folder, status, rahasia, jenis, asal"


@dataclass
class Rapat:
    id: int
    judul: str
    mulai: datetime
    durasi_detik: float | None
    folder: Path
    status: str
    rahasia: bool = False
    jenis: str = ""
    asal: str = "rekam"


@dataclass
class Momen:
    """Tanda atau catatan cepat yang dibuat saat merekam, pada detik ke-`detik` rekaman."""
    id: int
    detik: float
    jenis: str
    teks: str


@dataclass
class Bab:
    mulai: float
    judul: str
    ringkas: str = ""


def pecah_kata_cari(kata):
    """'anggaran "dana cadangan"' menjadi ['anggaran', 'dana cadangan']: huruf kecil, tanpa ganda, paling banyak delapan."""
    bagian = [a or b for a, b in re.findall(r'"([^"]+)"|([^\s"]+)', (kata or "").lower())]
    return list(dict.fromkeys(b for b in (" ".join(x.split()) for x in bagian) if b))[:8]


def kunci_tugas(teks):
    """Kunci tetap untuk satu tugas tindak lanjut, supaya centang bertahan saat ringkasan dibuat ulang.

    Huruf kecil, tanpa rujukan waktu [mm:ss], tanpa tanda baca di ujung, spasi dirapikan.
    """
    teks = re.sub(r"\[\d{1,2}:\d{2}(?::\d{2})?\]", " ", teks or "")
    return " ".join(teks.lower().split()).strip(" .,;:-")


def ke_recycle_bin(path):
    """Pindahkan file atau folder ke Recycle Bin Windows (masih bisa dipulihkan), bukan dihapus permanen."""
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

    FO_DELETE, FOF_SILENT, FOF_NOCONFIRMATION, FOF_ALLOWUNDO, FOF_NOERRORUI = 3, 0x4, 0x10, 0x40, 0x400
    path = Path(path).resolve()
    if not path.exists():
        return
    # pFrom harus diakhiri dua karakter nol
    op = SHFILEOPSTRUCTW(None, FO_DELETE, str(path) + "\0", None,
                         FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI, False, None, None)
    kode = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if kode != 0 or op.fAnyOperationsAborted:
        raise OSError(f"Gagal memindahkan {path.name} ke Recycle Bin (kode {kode})")


@dataclass
class Segmen:
    mulai: float
    selesai: float
    sumber: str
    pembicara: str
    teks: str


def nama_folder(judul, mulai):
    aman = re.sub(r"[^\w]+", "-", judul, flags=re.UNICODE).strip("-")[:60] or "Rapat"
    return f"{mulai:%Y-%m-%d_%H%M%S}_{aman}"


class Penyimpanan:
    def __init__(self, path_db, folder_rekaman):
        self.folder_rekaman = Path(folder_rekaman)
        self.folder_rekaman.mkdir(parents=True, exist_ok=True)
        Path(path_db).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path_db)
        self.db.execute("PRAGMA foreign_keys = ON")
        # Tanpa ini, teks rapat yang dihapus masih terbaca di dalam file database
        self.db.execute("PRAGMA secure_delete = ON")
        # Pindahkan ke versi terbaru; cadangan dibuat dulu bila database sudah berisi rapat
        self.cadangan = migrasi.jalankan(self.db, folder_cadangan=Path(path_db).parent / "cadangan")
        with self.db:
            migrasi.alihkan_template_lama(self.db)

    def tutup(self):
        self.db.close()

    def _jadi_rapat(self, baris):
        id_, judul, mulai, durasi, folder, status, rahasia, jenis, asal = baris
        return Rapat(id_, judul, datetime.fromisoformat(mulai), durasi, self.folder_rekaman / folder, status,
                     bool(rahasia), jenis, asal)

    def buat_rapat(self, judul, mulai=None, asal="rekam"):
        if asal not in ASAL_RAPAT:
            raise ValueError(f"asal rapat tidak dikenal: {asal}")
        mulai = mulai or datetime.now()
        folder = nama_folder(judul, mulai)
        (self.folder_rekaman / folder).mkdir(parents=True, exist_ok=False)
        with self.db:
            cur = self.db.execute(
                "INSERT INTO rapat (judul, mulai, folder, status, asal) VALUES (?, ?, ?, ?, ?)",
                (judul, mulai.isoformat(timespec="seconds"), folder, STATUS_MEREKAM, asal),
            )
        return self.ambil_rapat(cur.lastrowid)

    def hapus_rapat_kosong(self, rapat_id):
        """Hapus rapat yang baru dibuat tetapi gagal direkam: barisnya, dan foldernya bila masih kosong.
        Rapat yang sudah punya transkrip tidak dihapus lewat jalan ini."""
        rapat = self.ambil_rapat(rapat_id)
        if rapat is None or self.ambil_segmen(rapat_id):
            return False
        with self.db:
            self.db.execute("DELETE FROM rapat WHERE id = ?", (rapat_id,))
        if rapat.folder.exists():
            # File WAV yang baru berisi kepala file (tanpa suara) ikut dibuang, lalu folder bila kosong
            for wav in rapat.folder.glob("*.wav"):
                if wav.stat().st_size <= 100:
                    wav.unlink()
            for opus in rapat.folder.glob("*.ogg"):  # Opus yang baru berisi kepala file juga sekitar 1 KB
                if opus.stat().st_size <= 2048:
                    opus.unlink()
            if not any(rapat.folder.iterdir()):
                rapat.folder.rmdir()
        return True

    def hapus_rapat(self, rapat_id):
        """Hapus rapat dari database (transkrip, ringkasan, momen, dan antreannya ikut terhapus).
        Mengembalikan folder audionya; memindahkan folder itu ke Recycle Bin tugas pemanggil."""
        rapat = self.ambil_rapat(rapat_id)
        if rapat is None:
            return None
        with self.db:
            self.db.execute("DELETE FROM rapat WHERE id = ?", (rapat_id,))
        return rapat.folder

    def atur_rahasia(self, rapat_id, rahasia):
        """Rapat rahasia tidak pernah dikirim ke AI awan (saklar pengaman, Versi 2)."""
        with self.db:
            self.db.execute("UPDATE rapat SET rahasia = ? WHERE id = ?", (1 if rahasia else 0, rapat_id))

    def atur_jenis(self, rapat_id, jenis):
        if jenis not in JENIS_RAPAT:
            raise ValueError(f"jenis rapat tidak dikenal: {jenis}")
        with self.db:
            self.db.execute("UPDATE rapat SET jenis = ? WHERE id = ?", (jenis, rapat_id))

    def selesaikan_rekaman(self, rapat_id, durasi_detik):
        with self.db:
            self.db.execute(
                "UPDATE rapat SET durasi_detik = ?, status = ? WHERE id = ?",
                (durasi_detik, STATUS_DIREKAM, rapat_id),
            )

    def ganti_judul(self, rapat_id, judul):
        with self.db:
            self.db.execute("UPDATE rapat SET judul = ? WHERE id = ?", (judul, rapat_id))

    def ambil_rapat(self, rapat_id):
        baris = self.db.execute(f"SELECT {KOLOM_RAPAT} FROM rapat WHERE id = ?", (rapat_id,)).fetchone()
        return self._jadi_rapat(baris) if baris else None

    def daftar_rapat(self):
        """Semua rapat, yang terbaru di atas."""
        return [
            self._jadi_rapat(b)
            for b in self.db.execute(f"SELECT {KOLOM_RAPAT} FROM rapat ORDER BY mulai DESC, id DESC")
        ]

    def simpan_segmen(self, rapat_id, segmen):
        """Ganti seluruh transkrip rapat dengan segmen baru (misalnya saat transkrip ulang)."""
        with self.db:
            self.db.execute("DELETE FROM segmen WHERE rapat_id = ?", (rapat_id,))
            self.db.executemany(
                "INSERT INTO segmen (rapat_id, mulai, selesai, sumber, pembicara, teks) VALUES (?, ?, ?, ?, ?, ?)",
                [(rapat_id, s.mulai, s.selesai, s.sumber, s.pembicara, s.teks) for s in segmen],
            )
            self.db.execute("UPDATE rapat SET status = ? WHERE id = ?", (STATUS_DITRANSKRIP, rapat_id))

    def ambil_segmen(self, rapat_id):
        """Segmen dengan label asli (pemilik, Peserta online, Pembicara N)."""
        return [
            Segmen(*b)
            for b in self.db.execute(
                "SELECT mulai, selesai, sumber, pembicara, teks FROM segmen WHERE rapat_id = ? ORDER BY mulai, id",
                (rapat_id,),
            )
        ]

    def ubah_teks_segmen(self, rapat_id, indeks, teks):
        """Betulkan satu kalimat transkrip. `indeks` mengikuti urutan ambil_segmen."""
        ids = [b[0] for b in self.db.execute(
            "SELECT id FROM segmen WHERE rapat_id = ? ORDER BY mulai, id", (rapat_id,))]
        if not 0 <= indeks < len(ids):
            return False
        with self.db:
            self.db.execute("UPDATE segmen SET teks = ? WHERE id = ?", (teks, ids[indeks]))
        return True

    def cari(self, kata):
        """Rapat yang memuat semua kata di `kata`, tersebar di judul, transkrip, atau ringkasannya.

        Hasil: {rapat_id: (jumlah kalimat, detik kalimat terbaik, teksnya)}. Detik None berarti hanya ringkasan yang cocok.
        Teks di antara tanda kutip dicari sebagai frasa utuh. Kalimat terbaik memuat kata terbanyak, lalu yang paling awal.
        """
        istilah = pecah_kata_cari(kata)
        if not istilah:
            return {}
        pola = ["%" + k.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%" for k in istilah]
        cocok = " + ".join(f"((teks LIKE ? ESCAPE '\\') << {i})" for i in range(len(pola)))
        lengkap = (1 << len(pola)) - 1
        ada, kalimat, ringkasan = {}, {}, {}
        for rapat_id, topeng in self.db.execute(f"SELECT id, {cocok.replace('teks', 'judul')} FROM rapat", pola):
            ada[rapat_id] = topeng
        for rapat_id, mulai, teks, topeng in self.db.execute(
                f"SELECT * FROM (SELECT rapat_id, mulai, teks, {cocok} AS topeng FROM segmen) WHERE topeng > 0 ORDER BY rapat_id, mulai", pola):
            ada[rapat_id] |= topeng
            jumlah, terbaik, m, t = kalimat.get(rapat_id, (0, 0, mulai, teks))
            nilai = topeng.bit_count()
            kalimat[rapat_id] = (jumlah + 1, nilai, mulai, teks) if nilai > terbaik else (jumlah + 1, terbaik, m, t)
        for rapat_id, isi, topeng in self.db.execute(
                f"SELECT * FROM (SELECT rapat_id, isi, {cocok.replace('teks', 'isi')} AS topeng FROM ringkasan) WHERE topeng > 0", pola):
            ada[rapat_id] |= topeng
            ringkasan.setdefault(rapat_id, isi)
        hasil = {}
        for rapat_id, topeng in ada.items():
            if topeng != lengkap:
                continue
            if rapat_id in kalimat:
                jumlah, _, m, t = kalimat[rapat_id]
                hasil[rapat_id] = (jumlah, m, t)
            elif rapat_id in ringkasan:
                baris = [b.strip(" #-*|") for b in ringkasan[rapat_id].splitlines()]
                hasil[rapat_id] = (0, None, next((b for b in baris if any(k in b.lower() for k in istilah)), ""))
            else:
                hasil[rapat_id] = (0, None, "")  # hanya judulnya yang cocok
        return hasil

    def semua_teks(self):
        """Gabungan teks semua transkrip, untuk menghitung istilah kamus yang sering dipakai."""
        return "\n".join(b[0] for b in self.db.execute("SELECT teks FROM segmen"))

    # Nama pembicara: disimpan terpisah dari label asli supaya bisa dikembalikan.
    # Dua label boleh sama namanya bila suara satu orang terpecah menjadi dua kelompok.

    def label_pembicara(self, rapat_id):
        """Label yang dipakai di transkrip rapat, urut menurut kemunculan pertama."""
        return [
            b[0]
            for b in self.db.execute(
                "SELECT pembicara FROM segmen WHERE rapat_id = ? GROUP BY pembicara ORDER BY MIN(mulai)",
                (rapat_id,),
            )
        ]

    def atur_nama(self, rapat_id, label, nama):
        """Beri nama untuk satu label. Nama kosong atau sama dengan label mengembalikan ke label asli."""
        nama = " ".join((nama or "").split())
        with self.db:
            if not nama or nama == label:
                self.db.execute("DELETE FROM nama_pembicara WHERE rapat_id = ? AND label = ?", (rapat_id, label))
            else:
                self.db.execute(
                    "INSERT INTO nama_pembicara (rapat_id, label, nama) VALUES (?, ?, ?) "
                    "ON CONFLICT (rapat_id, label) DO UPDATE SET nama = excluded.nama",
                    (rapat_id, label, nama),
                )

    def catat_pemakaian(self, rapat_id, catatan):
        """Simpan catatan pemakaian AI (daftar dict: sumber, layanan, model, token_masuk, token_keluar, detik).
        Hanya angka dan nama model; tidak pernah teks rapat."""
        if not catatan:
            return
        sekarang = datetime.now().isoformat(timespec="seconds")
        with self.db:
            self.db.executemany(
                "INSERT INTO pemakaian (rapat_id, dibuat, sumber, layanan, model, token_masuk, token_keluar, detik) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(rapat_id, sekarang, c["sumber"], c["layanan"], c["model"], int(c.get("token_masuk") or 0),
                  int(c.get("token_keluar") or 0), float(c.get("detik") or 0)) for c in catatan])

    def ringkas_pemakaian(self, bulan=None):
        """Total per layanan dan model untuk satu bulan ('YYYY-MM', bawaan bulan ini), plus kecepatan nyata (token/detik)."""
        bulan = bulan or datetime.now().strftime("%Y-%m")
        baris = self.db.execute(
            "SELECT sumber, layanan, model, COUNT(*), SUM(token_masuk), SUM(token_keluar), SUM(detik) FROM pemakaian "
            "WHERE substr(dibuat, 1, 7) = ? GROUP BY sumber, layanan, model ORDER BY SUM(token_masuk + token_keluar) DESC",
            (bulan,)).fetchall()
        return [{"sumber": s, "layanan": l, "model": m, "panggilan": n, "token_masuk": tm or 0, "token_keluar": tk or 0,
                 "detik": round(d or 0.0, 1), "token_per_detik": round(tk / d, 1) if d and tk else 0.0}
                for s, l, m, n, tm, tk, d in baris]

    def kecepatan_lokal(self, batas=30):
        """Median token keluar per detik dari panggilan AI laptop terakhir; None bila belum ada data cukup (minimal 3)."""
        baris = self.db.execute(
            "SELECT token_keluar, detik FROM pemakaian WHERE sumber = 'lokal' AND detik > 0 AND token_keluar >= 50 "
            "ORDER BY id DESC LIMIT ?", (batas,)).fetchall()
        laju = sorted(tk / d for tk, d in baris)
        return round(laju[len(laju) // 2], 1) if len(laju) >= 3 else None

    def simpan_sidik(self, rapat_id, sidik):
        """Sidik suara rata-rata tiap label hasil pemisahan ({label: vektor}); mengganti yang lama."""
        import numpy as np

        with self.db:
            self.db.execute("DELETE FROM sidik_pembicara WHERE rapat_id = ?", (rapat_id,))
            self.db.executemany("INSERT INTO sidik_pembicara (rapat_id, label, sidik) VALUES (?, ?, ?)",
                                [(rapat_id, label, np.asarray(v, dtype="<f4").tobytes()) for label, v in sidik.items()])

    # Tebakan nama dari isi transkrip (lihat tebak_nama.py)

    def simpan_tebakan(self, rapat_id, tebakan):
        """Ganti tebakan yang belum diputuskan dengan hasil baru. Tebakan yang sudah diabaikan pemakai tidak muncul lagi
        selama nama dan labelnya sama."""
        diabaikan = {(l, n) for l, n in self.db.execute(
            "SELECT label, nama FROM tebakan_nama WHERE rapat_id = ? AND status = 'diabaikan'", (rapat_id,))}
        with self.db:
            self.db.execute("DELETE FROM tebakan_nama WHERE rapat_id = ?", (rapat_id,))
            self.db.executemany(
                "INSERT INTO tebakan_nama (rapat_id, label, nama, sumber, bukti, waktu, yakin, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(rapat_id, t.label, t.nama, t.sumber, t.bukti, t.waktu, t.yakin,
                  "diabaikan" if (t.label, t.nama) in diabaikan else "baru") for t in tebakan])

    def ambil_tebakan(self, rapat_id):
        """{label: dict} tebakan yang belum diabaikan dan labelnya belum bernama."""
        sudah = self.daftar_nama(rapat_id)
        kolom = ("label", "nama", "sumber", "bukti", "waktu", "yakin")
        return {b[0]: dict(zip(kolom, b)) for b in self.db.execute(
            f"SELECT {', '.join(kolom)} FROM tebakan_nama WHERE rapat_id = ? AND status = 'baru' ORDER BY waktu", (rapat_id,))
            if b[0] not in sudah}

    def abaikan_tebakan(self, rapat_id, label):
        with self.db:
            self.db.execute("UPDATE tebakan_nama SET status = 'diabaikan' WHERE rapat_id = ? AND label = ?", (rapat_id, label))

    def semua_nama(self):
        """Nama yang pernah diberikan pemakai di rapat mana pun (bahan pengenal nama tanpa sapaan)."""
        return [b[0] for b in self.db.execute("SELECT DISTINCT nama FROM nama_pembicara")]

    def tebak_nama(self, rapat_id):
        """Tebak nama label yang belum bernama dari isi transkrip, simpan, dan kembalikan jumlahnya."""
        from notula.tebak_nama import tebak

        hasil = tebak(self.ambil_segmen(rapat_id), sudah_nama=self.daftar_nama(rapat_id), dikenal=self.semua_nama())
        self.simpan_tebakan(rapat_id, hasil)
        return len(self.ambil_tebakan(rapat_id))

    def saran_nama(self, rapat_id, ambang=AMBANG_SARAN, selisih=SELISIH_SARAN):
        """{label: (nama, kemiripan)} untuk label yang belum bernama, dari nama yang pernah diberikan di rapat lain.

        Hanya saran: tidak ada nama yang dipasang sendiri. Pusat tiap nama dihitung ulang dari semua rapat yang
        kini memakainya, jadi nama yang dikoreksi pemakai langsung ikut berubah.
        """
        import numpy as np

        sudah = self.daftar_nama(rapat_id)
        punya = {l: np.frombuffer(b, "<f4") for l, b in self.db.execute(
            "SELECT label, sidik FROM sidik_pembicara WHERE rapat_id = ?", (rapat_id,)) if l not in sudah}
        if not punya:
            return {}
        kelompok = {}
        for nama, b in self.db.execute(
                "SELECT n.nama, s.sidik FROM nama_pembicara n JOIN sidik_pembicara s ON s.rapat_id = n.rapat_id AND s.label = n.label "
                "WHERE n.rapat_id != ?", (rapat_id,)):
            kelompok.setdefault(nama, []).append(np.frombuffer(b, "<f4"))
        pusat = {}
        for nama, v in kelompok.items():
            rata = np.mean(v, axis=0)
            norma = np.linalg.norm(rata)
            if norma > 0:
                pusat[nama] = rata / norma
        calon = {}
        for label, v in punya.items():
            norma = np.linalg.norm(v)
            if norma == 0:
                continue
            skor = sorted(((float(v / norma @ c), nama) for nama, c in pusat.items()), reverse=True)
            if skor and skor[0][0] >= ambang and (len(skor) == 1 or skor[0][0] - skor[1][0] >= selisih):
                calon[label] = (skor[0][1], skor[0][0])
        terbaik = {}  # satu nama tidak disarankan untuk dua label di rapat yang sama: ambil yang paling mirip
        for label, (nama, skor) in calon.items():
            if nama not in terbaik or skor > terbaik[nama][1]:
                terbaik[nama] = (label, skor)
        return {label: (nama, skor) for nama, (label, skor) in terbaik.items()}

    def daftar_nama(self, rapat_id):
        """{label: nama} untuk label yang sudah diberi nama."""
        return dict(self.db.execute("SELECT label, nama FROM nama_pembicara WHERE rapat_id = ?", (rapat_id,)))

    # Notulen

    def terapkan_koreksi(self, rapat_id, fungsi):
        """Ubah teks ringkasan (semua template), notulen, bab, dan transkrip rapat dengan `fungsi(teks) -> teks`.

        Waktu pembuatan ringkasan tidak ikut berubah. Mengembalikan jumlah baris yang berubah.
        """
        diubah = 0
        with self.db:
            for tabel, kolom, kunci in (("ringkasan", "isi", "template"), ("notulen", "isi", None), ("bab", "judul", "id"),
                                        ("bab", "ringkas", "id"), ("segmen", "teks", "id")):
                if kunci:
                    baris = self.db.execute(f"SELECT {kunci}, {kolom} FROM {tabel} WHERE rapat_id = ?", (rapat_id,)).fetchall()
                else:
                    baris = [(None, b[0]) for b in self.db.execute(f"SELECT {kolom} FROM {tabel} WHERE rapat_id = ?", (rapat_id,))]
                for k, teks in baris:
                    baru = fungsi(teks)
                    if baru != teks:
                        diubah += 1
                        if kunci:
                            self.db.execute(f"UPDATE {tabel} SET {kolom} = ? WHERE rapat_id = ? AND {kunci} = ?", (baru, rapat_id, k))
                        else:
                            self.db.execute(f"UPDATE {tabel} SET {kolom} = ? WHERE rapat_id = ?", (baru, rapat_id))
        return diubah

    def simpan_notulen(self, rapat_id, isi):
        """Satu notulen per rapat; menyimpan lagi menimpa notulen sebelumnya."""
        with self.db:
            self.db.execute(
                "INSERT INTO notulen (rapat_id, isi, disimpan) VALUES (?, ?, ?) "
                "ON CONFLICT (rapat_id) DO UPDATE SET isi = excluded.isi, disimpan = excluded.disimpan",
                (rapat_id, isi, datetime.now().isoformat(timespec="seconds")),
            )

    def ambil_notulen(self, rapat_id):
        baris = self.db.execute("SELECT isi FROM notulen WHERE rapat_id = ?", (rapat_id,)).fetchone()
        return baris[0] if baris else None

    # Ringkasan (satu per template per rapat)

    def simpan_ringkasan(self, rapat_id, template, isi, model, masalah=(), peserta=None, alasan_lama="sebelum dibuat ulang"):
        """`model` adalah nama AI lokal, atau 'tempel' bila hasil ditempel dari AI lain.

        `peserta` adalah nama pembicara saat ringkasan dibuat; bila nama diganti sesudahnya,
        tampilan bisa memberi tahu bahwa ringkasan memakai nama lama. Bawaan: nama saat ini.
        Ringkasan lama yang tergantikan disimpan ke riwayat (termasuk hasil suntingan pemakai), supaya tidak hilang
        saat ringkasan dibuat ulang. Ringkasan baru dari AI dianggap asli lagi (`diubah` dikosongkan).
        """
        if peserta is None:
            peserta = list(dict.fromkeys(s.pembicara for s in self.segmen_bernama(rapat_id)))
        with self.db:
            self._simpan_riwayat(rapat_id, template, alasan_lama, isi_baru=isi)
            self.db.execute(
                "INSERT INTO ringkasan (rapat_id, template, isi, model, masalah, dibuat, peserta, diubah) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, '') "
                "ON CONFLICT (rapat_id, template) DO UPDATE SET isi = excluded.isi, model = excluded.model, "
                "masalah = excluded.masalah, dibuat = excluded.dibuat, peserta = excluded.peserta, diubah = ''",
                (rapat_id, template, isi, model, json.dumps(list(masalah), ensure_ascii=False),
                 datetime.now().isoformat(timespec="seconds"), json.dumps(list(peserta), ensure_ascii=False)),
            )

    def ambil_ringkasan(self, rapat_id, template):
        baris = self.db.execute(
            "SELECT isi, model, masalah, peserta, diubah FROM ringkasan WHERE rapat_id = ? AND template = ?",
            (rapat_id, template),
        ).fetchone()
        if not baris:
            return None
        return {"isi": baris[0], "model": baris[1], "masalah": json.loads(baris[2]), "peserta": json.loads(baris[3]),
                "diubah": baris[4]}

    # Riwayat ringkasan: versi sebelum disunting, dikoreksi, atau dibuat ulang

    BATAS_RIWAYAT = 10  # versi lama yang disimpan per ringkasan

    def _simpan_riwayat(self, rapat_id, template, alasan, isi_baru=None):
        """Simpan ringkasan yang sekarang ke riwayat. Dilewati bila belum ada atau isinya sama dengan `isi_baru`."""
        lama = self.db.execute(
            "SELECT isi, model, dibuat FROM ringkasan WHERE rapat_id = ? AND template = ?", (rapat_id, template)).fetchone()
        if lama is None or (isi_baru is not None and lama[0] == isi_baru):
            return False
        self.db.execute(
            "INSERT INTO ringkasan_riwayat (rapat_id, template, isi, model, dibuat, diganti, alasan) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (rapat_id, template, lama[0], lama[1], lama[2], datetime.now().isoformat(timespec="seconds"), alasan))
        self.db.execute(
            "DELETE FROM ringkasan_riwayat WHERE rapat_id = ? AND template = ? AND id NOT IN "
            "(SELECT id FROM ringkasan_riwayat WHERE rapat_id = ? AND template = ? ORDER BY id DESC LIMIT ?)",
            (rapat_id, template, rapat_id, template, self.BATAS_RIWAYAT))
        return True

    def ubah_ringkasan(self, rapat_id, template, isi, alasan, masalah=None):
        """Ganti teks ringkasan yang sudah ada (sunting atau koreksi). Versi lamanya masuk riwayat.

        Mengembalikan False bila ringkasannya tidak ada atau isinya tidak berubah. Pembuat aslinya (`model`) tidak berubah;
        `diubah` mencatat waktu perubahan. `masalah`: hasil pemeriksa untuk teks baru, bila sudah dihitung.
        """
        with self.db:
            lama = self.db.execute(
                "SELECT isi FROM ringkasan WHERE rapat_id = ? AND template = ?", (rapat_id, template)).fetchone()
            if lama is None or lama[0] == isi:
                return False
            self._simpan_riwayat(rapat_id, template, alasan)
            sekarang = datetime.now().isoformat(timespec="seconds")
            if masalah is None:
                self.db.execute("UPDATE ringkasan SET isi = ?, diubah = ? WHERE rapat_id = ? AND template = ?",
                                (isi, sekarang, rapat_id, template))
            else:
                self.db.execute("UPDATE ringkasan SET isi = ?, diubah = ?, masalah = ? WHERE rapat_id = ? AND template = ?",
                                (isi, sekarang, json.dumps(list(masalah), ensure_ascii=False), rapat_id, template))
        return True

    def daftar_riwayat_ringkasan(self, rapat_id, template):
        """Versi lama ringkasan, terbaru dulu: id, alasan, kapan diganti, dan awal isinya."""
        return [{"id": b[0], "alasan": b[1], "diganti": b[2], "awal": " ".join(b[3].split())[:140]}
                for b in self.db.execute(
                    "SELECT id, alasan, diganti, isi FROM ringkasan_riwayat WHERE rapat_id = ? AND template = ? ORDER BY id DESC",
                    (rapat_id, template))]

    def ambil_riwayat_ringkasan(self, rapat_id, template, riwayat_id):
        b = self.db.execute(
            "SELECT id, isi, model, alasan, diganti FROM ringkasan_riwayat WHERE id = ? AND rapat_id = ? AND template = ?",
            (riwayat_id, rapat_id, template)).fetchone()
        return None if b is None else {"id": b[0], "isi": b[1], "model": b[2], "alasan": b[3], "diganti": b[4]}

    def pulihkan_ringkasan(self, rapat_id, template, riwayat_id, masalah=None):
        """Kembalikan ringkasan ke versi riwayat. Versi yang sedang dipakai masuk riwayat, jadi pemulihan pun bisa dibatalkan."""
        versi = self.ambil_riwayat_ringkasan(rapat_id, template, riwayat_id)
        if versi is None:
            return False
        return self.ubah_ringkasan(rapat_id, template, versi["isi"], "sebelum dikembalikan ke versi lama", masalah=masalah)

    def daftar_ringkasan(self, rapat_id):
        """Kode template yang sudah punya ringkasan untuk rapat ini, terbaru dulu."""
        return [b[0] for b in self.db.execute(
            "SELECT template FROM ringkasan WHERE rapat_id = ? ORDER BY dibuat DESC", (rapat_id,))]

    # Momen saat merekam (Tandai momen dan catatan cepat)

    def tambah_momen(self, rapat_id, detik, jenis="tanda", teks=""):
        if jenis not in JENIS_MOMEN:
            raise ValueError(f"jenis momen tidak dikenal: {jenis}")
        with self.db:
            cur = self.db.execute(
                "INSERT INTO momen (rapat_id, detik, jenis, teks, dibuat) VALUES (?, ?, ?, ?, ?)",
                (rapat_id, max(0.0, float(detik)), jenis, " ".join((teks or "").split()),
                 datetime.now().isoformat(timespec="seconds")),
            )
        return cur.lastrowid

    def ambil_momen(self, rapat_id):
        return [Momen(*b) for b in self.db.execute(
            "SELECT id, detik, jenis, teks FROM momen WHERE rapat_id = ? ORDER BY detik, id", (rapat_id,))]

    def hapus_momen(self, momen_id):
        with self.db:
            self.db.execute("DELETE FROM momen WHERE id = ?", (momen_id,))

    # Bab rapat

    def simpan_bab(self, rapat_id, daftar_bab):
        """Ganti semua bab rapat (misalnya setelah ringkasan dibuat ulang)."""
        with self.db:
            self.db.execute("DELETE FROM bab WHERE rapat_id = ?", (rapat_id,))
            self.db.executemany(
                "INSERT INTO bab (rapat_id, mulai, judul, ringkas) VALUES (?, ?, ?, ?)",
                [(rapat_id, b.mulai, b.judul, b.ringkas) for b in daftar_bab],
            )

    def ambil_bab(self, rapat_id):
        return [Bab(*b) for b in self.db.execute(
            "SELECT mulai, judul, ringkas FROM bab WHERE rapat_id = ? ORDER BY mulai, id", (rapat_id,))]

    # Centang tindak lanjut

    def tandai_tugas(self, rapat_id, teks, selesai=True):
        kunci = kunci_tugas(teks)
        if not kunci:
            raise ValueError("teks tugas kosong")
        with self.db:
            if selesai:
                self.db.execute(
                    "INSERT OR REPLACE INTO tugas_selesai (rapat_id, kunci, selesai) VALUES (?, ?, ?)",
                    (rapat_id, kunci, datetime.now().isoformat(timespec="seconds")))
            else:
                self.db.execute("DELETE FROM tugas_selesai WHERE rapat_id = ? AND kunci = ?", (rapat_id, kunci))

    def tugas_selesai(self, rapat_id):
        """Kunci tugas yang sudah dicentang (lihat kunci_tugas)."""
        return {b[0] for b in self.db.execute("SELECT kunci FROM tugas_selesai WHERE rapat_id = ?", (rapat_id,))}

    # Antrean kerja (satu baris per rapat; dikerjakan oleh notula.antrean)

    def antre(self, rapat_id, langkah, jenis="", template=None):
        """Masukkan rapat ke antrean mulai dari `langkah`. Rapat yang sudah ada di antrean diulang dari langkah itu.
        `template`: template pilihan pengguna; tanpa itu template dipilih lewat saran AI."""
        sekarang = datetime.now().isoformat(timespec="seconds")
        # Catatan hasil sebelumnya (usulan istilah, saran template) dipertahankan saat rapat diantre lagi
        lama = (self.ambil_antrean(rapat_id) or {}).get("hasil", {})
        hasil = json.dumps({**lama, "jenis": jenis, "template_pilihan": template}, ensure_ascii=False)
        with self.db:
            self.db.execute(
                "INSERT INTO antrean (rapat_id, langkah, status, kemajuan, pesan, hasil, antre_pada, diperbarui) "
                "VALUES (?, ?, 'menunggu', 0, '', ?, ?, ?) "
                "ON CONFLICT (rapat_id) DO UPDATE SET langkah = excluded.langkah, status = 'menunggu', kemajuan = 0, "
                "pesan = '', hasil = excluded.hasil, antre_pada = excluded.antre_pada, diperbarui = excluded.diperbarui",
                (rapat_id, langkah, hasil, sekarang, sekarang))

    def ambil_antrean(self, rapat_id=None):
        """Satu baris antrean (dict) bila `rapat_id` diberikan, selain itu semua baris urut waktu masuk."""
        kolom = ("rapat_id", "langkah", "status", "kemajuan", "pesan", "hasil", "antre_pada", "diperbarui")
        sql = f"SELECT {', '.join(kolom)} FROM antrean"
        baris = (self.db.execute(sql + " WHERE rapat_id = ?", (rapat_id,)).fetchall() if rapat_id is not None
                 else self.db.execute(sql + " ORDER BY antre_pada, rapat_id").fetchall())
        hasil = [dict(zip(kolom, b), hasil=json.loads(b[5])) for b in baris]
        return (hasil[0] if hasil else None) if rapat_id is not None else hasil

    def antrean_berikut(self):
        """Rapat yang paling lama menunggu, atau None."""
        b = self.db.execute(
            "SELECT rapat_id FROM antrean WHERE status = 'menunggu' ORDER BY antre_pada, rapat_id LIMIT 1").fetchone()
        return b[0] if b else None

    def perbarui_antrean(self, rapat_id, **ubah):
        """Ubah kolom antrean: langkah, status, kemajuan, pesan, atau hasil (dict, digabung dengan yang lama)."""
        if "hasil" in ubah:
            lama = (self.ambil_antrean(rapat_id) or {}).get("hasil", {})
            ubah["hasil"] = json.dumps({**lama, **ubah["hasil"]}, ensure_ascii=False)
        boleh = {"langkah", "status", "kemajuan", "pesan", "hasil"}
        if not ubah or set(ubah) - boleh:
            raise ValueError(f"kolom antrean tidak dikenal: {set(ubah) - boleh}")
        ubah["diperbarui"] = datetime.now().isoformat(timespec="seconds")
        with self.db:
            self.db.execute(f"UPDATE antrean SET {', '.join(f'{k} = ?' for k in ubah)} WHERE rapat_id = ?",
                            (*ubah.values(), rapat_id))

    def pulihkan_antrean(self):
        """Pekerjaan yang tercatat 'berjalan' saat aplikasi dibuka berarti aplikasi tertutup di tengah jalan:
        kembalikan ke 'menunggu' supaya dilanjutkan dari langkah yang sama. Mengembalikan jumlahnya."""
        with self.db:
            cur = self.db.execute("UPDATE antrean SET status = 'menunggu', kemajuan = 0, "
                                  "pesan = 'Dilanjutkan setelah aplikasi dibuka kembali' WHERE status = 'berjalan'")
        return cur.rowcount

    def segmen_bernama(self, rapat_id):
        """Segmen dengan label diganti nama bila sudah diberi nama. Dipakai untuk tampilan dan notulen."""
        nama = self.daftar_nama(rapat_id)
        return [replace(s, pembicara=nama.get(s.pembicara, s.pembicara)) for s in self.ambil_segmen(rapat_id)]
