"""Tampilkan kemajuan antrean secara langsung: bilah, langkah, dan perkiraan sisa waktu.

    .venv\\Scripts\\python.exe uji\\pantau_antrean.py [path-database]

Tanpa path: memakai salinan database uji terbaru (folder sementara simak-uji-antrean-*),
atau database asli bila tidak ada. Hanya membaca, tidak mengubah apa pun.
"""

import sqlite3
import sys
import tempfile
import time
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

from notula import lokasi  # noqa: E402
from notula.antrean import NAMA_LANGKAH, persen  # noqa: E402


def cari_db():
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    uji = sorted(Path(tempfile.gettempdir()).glob("simak-uji-antrean-*/notula.db"), key=lambda p: p.stat().st_mtime)
    return uji[-1] if uji else lokasi.DATABASE


def baca(db):
    kon = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    try:
        return [dict(zip(("rapat_id", "judul", "langkah", "status", "kemajuan", "pesan"), b)) for b in kon.execute(
            "SELECT a.rapat_id, r.judul, a.langkah, a.status, a.kemajuan, a.pesan "
            "FROM antrean a JOIN rapat r ON r.id = a.rapat_id ORDER BY a.antre_pada")]
    finally:
        kon.close()


def jam(detik):
    detik = max(0, int(detik))
    return f"{detik // 60:02d}:{detik % 60:02d}"


def main():
    db = cari_db()
    print(f"Memantau: {db}\n(Ctrl+C untuk berhenti memantau; prosesnya sendiri tidak terganggu)\n")
    mulai = time.time()
    awal_persen = None
    while True:
        try:
            baris = baca(db)
        except sqlite3.OperationalError:
            time.sleep(1)
            continue
        aktif = [b for b in baris if b["status"] in ("menunggu", "berjalan")]
        if not aktif:
            terakhir = baris[-1] if baris else None
            print("\n" + (f"Selesai: {terakhir['judul']}, status {terakhir['status'].upper()}"
                          + (f" ({terakhir['pesan']})" if terakhir and terakhir["pesan"] else "")
                          if terakhir else "Antrean kosong."))
            return
        b = aktif[0]
        p = persen(b)
        if awal_persen is None:
            awal_persen = p
        lewat = time.time() - mulai
        # Perkiraan sisa dari laju sejak pemantau dibuka; sebelum ada kemajuan tampil "menghitung"
        laju = (p - awal_persen) / lewat if lewat > 5 and p > awal_persen else 0
        sisa = jam((100 - p) / laju) if laju > 0 else "menghitung"
        isi = int(p / 4)
        bilah = "#" * isi + "-" * (25 - isi)
        print(f"\r[{bilah}] {p:3d}%  {NAMA_LANGKAH.get(b['langkah'], b['langkah']):22} "
              f"sisa sekitar {sisa:>10}  (berjalan {jam(lewat)})   ", end="", flush=True)
        time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nBerhenti memantau.")
