"""Uji Tahap 5e dengan AI sungguhan: ringkas ulang rapat yang ada, lewat antrean, di SALINAN database.

Yang dicetak hanya angka (lama, jumlah bab, potongan teks mengalir, hasil pemeriksa), bukan isi rapat.

    .venv\\Scripts\\python.exe uji\\uji_ringkasan_nyata.py [kode-template]
"""

import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

import jalankan_simak as js  # noqa: E402
from notula import lokasi  # noqa: E402
from notula.antrean import Antrean, persen  # noqa: E402
from notula.penyimpanan import Penyimpanan  # noqa: E402
from notula.transkripsi import jam  # noqa: E402


def main():
    kode = sys.argv[1] if len(sys.argv) > 1 else "notulen"
    nomor = int(sys.argv[2]) if len(sys.argv) > 2 else None  # nomor rapat; tanpa nomor: rapat pertama yang punya transkrip
    kerja = Path(tempfile.mkdtemp(prefix="simak-uji-ringkasan-"))
    db = kerja / "notula.db"
    shutil.copy2(lokasi.DATABASE, db)
    simpan = Penyimpanan(db, lokasi.REKAMAN)
    rapat = next(r for r in simpan.daftar_rapat() if simpan.ambil_segmen(r.id) and nomor in (None, r.id))
    if nomor is not None:
        simpan.simpan_bab(rapat.id, [])  # bab dibuat ulang supaya ikut diuji
    jumlah_segmen = len(simpan.ambil_segmen(rapat.id))
    waktu_ada = {jam(s.mulai) for s in simpan.ambil_segmen(rapat.id)}
    simpan.tutup()
    print(f"Rapat uji: {jumlah_segmen} kalimat, template {kode} (salinan database: {db})", flush=True)

    asli = js.buat_antrean()
    antrean = Antrean(db, lokasi.REKAMAN, asli.buat_transkriptor, asli.buat_pemisah, asli.buat_ai)
    antrean.mulai()
    mulai = time.time()
    antrean.tambah(rapat.id, dari="ringkas", template=kode)
    panjang, potret, pertama = [], 0, None
    while True:
        s = antrean.status(rapat.id)
        teks = antrean.teks_sementara(rapat.id)
        if teks and pertama is None:
            pertama = time.time() - mulai
        if teks and (not panjang or len(teks) != panjang[-1]):
            panjang.append(len(teks))
        if time.time() - mulai > potret:
            potret += 5
            print(f"  {time.time() - mulai:5.0f} detik  {persen(s):3d}%  teks tampil: {len(teks):5d} huruf", flush=True)
        if s["status"] not in ("menunggu", "berjalan"):
            break
        time.sleep(0.3)
    antrean.berhenti()
    total = time.time() - mulai

    simpan = Penyimpanan(db, lokasi.REKAMAN)
    ring = simpan.ambil_ringkasan(rapat.id, kode)
    bab = simpan.ambil_bab(rapat.id)
    simpan.tutup()
    print(f"\nStatus            : {s['status']} {s['pesan']}")
    print(f"Total             : {total:.0f} detik; kata pertama tampil setelah {pertama or 0:.1f} detik")
    print(f"Teks mengalir     : {len(panjang)} kali bertambah, akhirnya {panjang[-1] if panjang else 0} huruf")
    print(f"Bab rapat         : {len(bab)} bab, waktu {[jam(b.mulai) for b in bab]}")
    print(f"Pemeriksa         : {ring['masalah'] if ring and ring['masalah'] else 'LULUS'}")
    # Sebaran rujukan [mm:ss] di ringkasan: awal, tengah, dan akhir rapat harus ikut terbaca
    rujukan = sorted(sum(int(x) * 60 ** i for i, x in enumerate(reversed(w.split(":"))))
                     for w in re.findall(r"\[(\d{2}:\d{2}(?::\d{2})?)\]", ring["isi"] if ring else ""))
    durasi = max(1.0, rapat.durasi_detik or 1.0)
    sebaran = [sum(a * durasi / 3 <= r < (a + 1) * durasi / 3 for r in rujukan) for a in range(3)]
    print(f"Rujukan waktu     : {len(rujukan)}, per sepertiga rapat (awal, tengah, akhir) {sebaran}")
    lulus = (s["status"] == "selesai" and ring is not None and len(panjang) > 10 and bab
             and all(jam(b.mulai) in waktu_ada for b in bab) and all(sebaran))
    print("HASIL:", "LULUS" if lulus else "GAGAL")
    return 0 if lulus else 1


if __name__ == "__main__":
    sys.exit(main())
