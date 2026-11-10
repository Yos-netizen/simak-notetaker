"""Cadangan dan pemulihan data Simak, serta pemindahan rapat dari database lama (misalnya dari versi Python).

Aturan:
- Cadangan berisi database (disalin dengan fasilitas cadangan SQLite, aman walau terbuka), pengaturan, kamus istilah, dan template.
  Rekaman suara dan kunci layanan awan TIDAK ikut. Persetujuan privasi layanan awan juga tidak dipulihkan.
- Sebelum data sekarang diganti atau digabung, salinannya disimpan dulu di folder cadangan.
- Pemindahan hanya menyalin: database dan folder suara lama tidak diubah.
"""

import json
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from notula import migrasi

TIDAK_DIPULIHKAN = ("penyedia", "awan_dikonfirmasi", "awan_setuju", "transkrip_awan", "awan_suara_setuju", "sambutan_selesai")
TABEL_ANAK = ("segmen", "ringkasan", "bab", "momen", "nama_pembicara", "notulen", "tugas_selesai", "sidik_pembicara")
VERSI_TERLAMA = 3  # data lama dari versi ini ke atas boleh dipindahkan (tabel yang belum ada dilewati)
APLIKASI = "Simak"


def _baca_versi(db):
    return db.execute("PRAGMA user_version").fetchone()[0]


def _jumlah_rapat(path):
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return db.execute("SELECT COUNT(*) FROM rapat").fetchone()[0]
    finally:
        db.close()


def buat_cadangan(path_db, tujuan, file_pengaturan, folder_konfigurasi):
    """Tulis satu berkas zip cadangan ke `tujuan`. Mengembalikan ringkasan."""
    tujuan = Path(tujuan)
    with tempfile.TemporaryDirectory(prefix="simak-cadangan-") as sementara:
        salinan = Path(sementara) / "notula.db"
        sumber = sqlite3.connect(f"file:{path_db}?mode=ro", uri=True)
        hasil = sqlite3.connect(salinan)
        try:
            sumber.backup(hasil)
            versi = _baca_versi(hasil)
            jumlah = hasil.execute("SELECT COUNT(*) FROM rapat").fetchone()[0]
        finally:
            sumber.close()
            hasil.close()
        info = {"aplikasi": APLIKASI, "versi_skema": versi, "dibuat": datetime.now().isoformat(timespec="seconds"),
                "jumlah_rapat": jumlah}
        with zipfile.ZipFile(tujuan, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(salinan, "notula.db")
            z.writestr("info.json", json.dumps(info))
            if Path(file_pengaturan).exists():
                atur = json.loads(Path(file_pengaturan).read_text(encoding="utf-8"))
                z.writestr("pengaturan.json", json.dumps({k: v for k, v in atur.items() if k not in TIDAK_DIPULIHKAN}))
            konfigurasi = Path(folder_konfigurasi)
            if (konfigurasi / "glosarium.txt").exists():
                z.write(konfigurasi / "glosarium.txt", "konfigurasi/glosarium.txt")
            for t in sorted((konfigurasi / "template").glob("*.md")) if (konfigurasi / "template").exists() else []:
                z.write(t, f"konfigurasi/template/{t.name}")
    return {"jumlah_rapat": jumlah, "ukuran_mb": round(tujuan.stat().st_size / 1e6, 1), "nama": tujuan.name}


def periksa_cadangan(path_zip):
    """Pastikan berkas adalah cadangan Simak yang utuh. Mengembalikan infonya, atau melempar ValueError."""
    try:
        with zipfile.ZipFile(path_zip) as z:
            nama = set(z.namelist())
            if not {"info.json", "notula.db"} <= nama:
                raise ValueError("Ini bukan berkas cadangan Simak.")
            info = json.loads(z.read("info.json"))
            if info.get("aplikasi") != APLIKASI:
                raise ValueError("Ini bukan berkas cadangan Simak.")
            if int(info.get("versi_skema", 0)) > migrasi.VERSI_TERBARU:
                raise ValueError("Cadangan ini dibuat oleh Simak yang lebih baru. Perbarui Simak dulu.")
            with tempfile.TemporaryDirectory(prefix="simak-periksa-") as sementara:
                z.extract("notula.db", sementara)
                db = sqlite3.connect(Path(sementara) / "notula.db")
                try:
                    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise ValueError("Isi cadangan rusak.")
                finally:
                    db.close()
            return info
    except (zipfile.BadZipFile, json.JSONDecodeError, OSError):
        raise ValueError("Berkas tidak bisa dibaca sebagai cadangan Simak.") from None


def pulihkan(path_db, path_zip, file_pengaturan, folder_konfigurasi):
    """Ganti isi database dengan cadangan. Salinan data sekarang disimpan dulu di folder cadangan."""
    info = periksa_cadangan(path_zip)
    folder_cadangan = Path(path_db).parent / "cadangan"
    sekarang = sqlite3.connect(path_db)
    try:
        migrasi.buat_cadangan(sekarang, folder_cadangan, f"sebelum-pulihkan-{_baca_versi(sekarang)}")
        with tempfile.TemporaryDirectory(prefix="simak-pulihkan-") as sementara, zipfile.ZipFile(path_zip) as z:
            z.extract("notula.db", sementara)
            asal = sqlite3.connect(Path(sementara) / "notula.db")
            try:
                asal.backup(sekarang)
            finally:
                asal.close()
            nama = set(z.namelist())
            if "pengaturan.json" in nama:
                lama = json.loads(Path(file_pengaturan).read_text(encoding="utf-8")) if Path(file_pengaturan).exists() else {}
                baru = {k: v for k, v in json.loads(z.read("pengaturan.json")).items() if k not in TIDAK_DIPULIHKAN}
                Path(file_pengaturan).write_text(json.dumps({**lama, **baru}, indent=2), encoding="utf-8")
            konfigurasi = Path(folder_konfigurasi)
            for n in sorted(nama):
                if n.startswith("konfigurasi/") and not n.endswith("/") and ".." not in n:
                    tujuan = konfigurasi / n.removeprefix("konfigurasi/")
                    tujuan.parent.mkdir(parents=True, exist_ok=True)
                    if tujuan.exists():
                        shutil.copy2(tujuan, tujuan.with_name(tujuan.name + ".bak"))
                    tujuan.write_bytes(z.read(n))
    finally:
        sekarang.close()
    return {"jumlah_rapat": info.get("jumlah_rapat", 0)}


def _kolom(db, tabel):
    return [r[1] for r in db.execute(f"PRAGMA table_info({tabel})")]


def pratinjau_pemindahan(path_lama, path_db):
    """Berapa rapat di database lama yang belum ada di database sekarang (dicocokkan dari judul dan waktu mulai)."""
    lama = sqlite3.connect(f"file:{path_lama}?mode=ro", uri=True)
    sekarang = sqlite3.connect(f"file:{path_db}?mode=ro", uri=True)
    try:
        if not VERSI_TERLAMA <= _baca_versi(lama) <= migrasi.VERSI_TERBARU:
            raise ValueError("Data lama dibuat oleh versi Simak yang berbeda. Buka dulu dengan Simak lama sampai terbarui.")
        ada = {(j, m) for j, m in sekarang.execute("SELECT judul, mulai FROM rapat")}
        baru = [(i, j, m, f) for i, j, m, f in lama.execute("SELECT id, judul, mulai, folder FROM rapat ORDER BY id") if (j, m) not in ada]
        total = lama.execute("SELECT COUNT(*) FROM rapat").fetchone()[0]
    except sqlite3.DatabaseError:
        raise ValueError("Berkas itu bukan database Simak.") from None
    finally:
        lama.close()
        sekarang.close()
    mb = 0.0
    folder_lama = Path(path_lama).parent / "rekaman"
    for _, _, _, f in baru:
        d = folder_lama / f
        if d.exists():
            mb += sum(p.stat().st_size for p in d.rglob("*") if p.is_file()) / 1e6
    return {"baru": len(baru), "dilewati": total - len(baru), "audio_mb": round(mb)}


def pindahkan(path_lama, path_db, folder_rekaman):
    """Salin rapat yang belum ada dari database lama beserta folder suaranya. Database lama tidak diubah."""
    info = pratinjau_pemindahan(path_lama, path_db)
    folder_lama = Path(path_lama).parent / "rekaman"
    folder_rekaman = Path(folder_rekaman)
    lama = sqlite3.connect(f"file:{path_lama}?mode=ro", uri=True)
    db = sqlite3.connect(path_db)
    db.execute("PRAGMA foreign_keys = ON")
    disalin = []
    try:
        migrasi.buat_cadangan(db, Path(path_db).parent / "cadangan", f"sebelum-pindah-{_baca_versi(db)}")
        ada = {(j, m) for j, m in db.execute("SELECT judul, mulai FROM rapat")}
        kolom_rapat = [c for c in _kolom(lama, "rapat") if c != "id" and c in _kolom(db, "rapat")]
        with db:
            for rid, judul, mulai in lama.execute("SELECT id, judul, mulai FROM rapat ORDER BY id").fetchall():
                if (judul, mulai) in ada:
                    continue
                baris = dict(zip(kolom_rapat, lama.execute(f"SELECT {', '.join(kolom_rapat)} FROM rapat WHERE id=?", (rid,)).fetchone()))
                nama = baris["folder"]
                tujuan = folder_rekaman / nama
                n = 2
                while tujuan.exists():
                    tujuan = folder_rekaman / f"{nama}-{n}"
                    n += 1
                if (folder_lama / nama).exists():
                    shutil.copytree(folder_lama / nama, tujuan)
                    disalin.append(tujuan)
                baris["folder"] = tujuan.name
                kolom = list(baris)
                baru = db.execute(f"INSERT INTO rapat ({', '.join(kolom)}) VALUES ({', '.join('?' * len(kolom))})",
                                  [baris[k] for k in kolom]).lastrowid
                for tabel in TABEL_ANAK:
                    kolom_anak = [c for c in _kolom(lama, tabel) if c != "id" and c in _kolom(db, tabel)]
                    if not kolom_anak:
                        continue
                    for isi in lama.execute(f"SELECT {', '.join(kolom_anak)} FROM {tabel} WHERE rapat_id=?", (rid,)).fetchall():
                        nilai = [baru if c == "rapat_id" else v for c, v in zip(kolom_anak, isi)]
                        db.execute(f"INSERT INTO {tabel} ({', '.join(kolom_anak)}) VALUES ({', '.join('?' * len(kolom_anak))})", nilai)
                ada.add((judul, mulai))
    except Exception:
        for d in disalin:  # gagal di tengah: buang folder suara yang sempat disalin; database sudah di-rollback
            shutil.rmtree(d, ignore_errors=True)
        raise
    finally:
        lama.close()
        db.close()
    return info
