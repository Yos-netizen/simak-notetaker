"""Uji Tahap 5c dengan mesin sungguhan: satu rekaman diproses penuh oleh antrean.

Memakai SALINAN database di folder sementara, jadi database asli tidak berubah. Rekaman uji
disalin sebagai rapat baru (mikrofon.wav dan sistem.wav), lalu antrean menjalankan Whisper,
pemisah pembicara, dan AI di laptop. Yang dicetak hanya waktu, jumlah, dan status.

    .venv\\Scripts\\python.exe uji\\uji_antrean_nyata.py MIKROFON.wav SISTEM.wav [--tutup-di-tengah]
"""

import argparse
import shutil
import sys
import tempfile
import time
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

from jalankan_simak import buat_antrean  # noqa: E402
from notula import lokasi  # noqa: E402
from notula.antrean import Antrean, persen  # noqa: E402
from notula.penyimpanan import Penyimpanan  # noqa: E402
from notula.perekam import NAMA_MIKROFON, NAMA_SISTEM  # noqa: E402


def tunggu(antrean, rapat_id, berhenti_bila, batas=1800):
    mulai, terakhir, waktu_langkah = time.time(), None, {}
    while time.time() - mulai < batas:
        s = antrean.status(rapat_id)
        if s["langkah"] != terakhir:
            if terakhir:
                waktu_langkah[terakhir] = round(time.time() - waktu_langkah[terakhir])
            waktu_langkah[s["langkah"]] = time.time()
            terakhir = s["langkah"]
            print(f"  {time.time() - mulai:6.0f} detik: langkah {s['langkah']} ({s['status']}, {persen(s)}%)")
        if berhenti_bila(s):
            return s, {k: v for k, v in waktu_langkah.items() if isinstance(v, int)}
        time.sleep(1)
    raise TimeoutError("antrean terlalu lama")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mikrofon")
    parser.add_argument("sistem")
    parser.add_argument("--tutup-di-tengah", action="store_true",
                        help="hentikan antrean saat transkrip berjalan, lalu buka lagi (uji lanjut setelah ditutup)")
    args = parser.parse_args()

    kerja = Path(tempfile.mkdtemp(prefix="simak-uji-antrean-"))
    db, rekaman = kerja / "notula.db", kerja / "rekaman"
    shutil.copy2(lokasi.DATABASE, db)
    simpan = Penyimpanan(db, rekaman)
    rapat = simpan.buat_rapat("Uji antrean: bacaan Lukas 15")
    shutil.copy2(args.mikrofon, rapat.folder / NAMA_MIKROFON)
    shutil.copy2(args.sistem, rapat.folder / NAMA_SISTEM)
    simpan.selesaikan_rekaman(rapat.id, 210.0)
    simpan.tutup()
    print(f"Salinan database: {db}")

    asli = buat_antrean()

    def antrean_baru():
        return Antrean(db, rekaman, asli.buat_transkriptor, asli.buat_pemisah, asli.buat_ai)

    antrean = antrean_baru()
    antrean.mulai()
    mulai = time.time()
    antrean.tambah(rapat.id, jenis="tatap_muka")
    if args.tutup_di_tengah:
        tunggu(antrean, rapat.id, lambda s: s["status"] == "berjalan" and s["kemajuan"] > 0)
        print("  Aplikasi 'ditutup' di tengah transkrip...")
        antrean.berhenti()
        s = antrean.status(rapat.id)
        print(f"  Status setelah ditutup: {s['status']} di langkah {s['langkah']}")
        antrean = antrean_baru()
        print("  Aplikasi 'dibuka' lagi")
        antrean.mulai()
    s, waktu = tunggu(antrean, rapat.id, lambda s: s["status"] not in ("menunggu", "berjalan"))
    antrean.berhenti()
    total = time.time() - mulai

    simpan = Penyimpanan(db, rekaman)
    r = simpan.ambil_rapat(rapat.id)
    ringkasan = simpan.daftar_ringkasan(rapat.id)
    print(f"Status akhir      : {s['status']} ({s['pesan'] or 'tanpa pesan'})")
    print(f"Waktu per langkah : {waktu}")
    print(f"Total             : {total:.0f} detik untuk audio 210 detik")
    print(f"Kalimat transkrip : {len(simpan.ambil_segmen(rapat.id))}, pembicara: {len(simpan.label_pembicara(rapat.id))}")
    print(f"Jenis rapat       : {r.jenis}, template: {ringkasan}, saran: {s['hasil'].get('saran_template')}")
    if ringkasan:
        print(f"Pemeriksa         : {simpan.ambil_ringkasan(rapat.id, ringkasan[0])['masalah'] or 'LULUS'}")
    simpan.tutup()
    lulus = s["status"] == "selesai" and bool(ringkasan)
    print("HASIL:", "LULUS" if lulus else "GAGAL")
    return 0 if lulus else 1


if __name__ == "__main__":
    sys.exit(main())
