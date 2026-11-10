"""Uji rapat panjang: impor satu rekaman ke database Simak, lalu proses penuh lewat antrean.

Yang dicetak hanya angka (lama tiap langkah, jumlah kalimat, pembicara, bab, hasil pemeriksa), bukan isi rapat.
Rapatnya tetap tersimpan di Simak setelah uji, supaya bisa dipakai lagi untuk ringkasan panjang (Tahap 5i).

    .venv\\Scripts\\python.exe uji\\uji_rapat_panjang.py "rekaman\\FATHOM\\rekaman.mp3"
    .venv\\Scripts\\python.exe uji\\uji_rapat_panjang.py 2     (lanjutkan rapat nomor 2)
"""

import sys
import time
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

import jalankan_simak as js  # noqa: E402
from notula.antrean import persen  # noqa: E402
from notula.jembatan import Jembatan  # noqa: E402


def main():
    antrean = js.buat_antrean()
    j = Jembatan(antrean=antrean)
    if sys.argv[1].isdigit():
        # Nomor rapat: lanjutkan rapat yang gagal atau tertahan dari langkah yang belum beres
        rid = int(sys.argv[1])
        antrean.ulangi(rid)
        print(f"Melanjutkan rapat nomor {rid} dari langkah {antrean.status(rid)['langkah']}", flush=True)
    else:
        sumber = Path(sys.argv[1]).resolve()
        print(f"Impor {sumber.name} ...", flush=True)
        t0 = time.time()
        h = j.impor_file(sumber)
        if not h["ok"]:
            print("GAGAL impor:", h["pesan"])
            return 1
        rid = h["rapat_id"]
        j.ganti_judul(rid, "Uji rapat panjang 77 menit")
        print(f"Impor selesai dalam {time.time() - t0:.0f} detik, durasi {h['durasi']}, rapat nomor {rid}", flush=True)

    antrean.mulai()
    mulai, langkah_lalu, catatan_langkah = time.time(), None, {}
    try:
        while True:
            s = antrean.status(rid)
            if s["langkah"] != langkah_lalu:
                catatan_langkah[s["langkah"]] = time.time()
                langkah_lalu = s["langkah"]
            menit = (time.time() - mulai) / 60
            print(f"  {menit:5.1f} menit  {s['status']:9s} langkah {s['langkah']:9s} {persen(s):3d}%", flush=True)
            if s["status"] not in ("menunggu", "berjalan"):
                break
            time.sleep(30)
    finally:
        antrean.berhenti()

    r = j.ambil_rapat(rid)
    urutan = sorted(catatan_langkah.items(), key=lambda x: x[1]) + [("akhir", time.time())]
    print(f"\nStatus      : {s['status']} {s['pesan']}")
    print(f"Total       : {(time.time() - mulai) / 60:.1f} menit")
    for (nama, t), (_, t_berikut) in zip(urutan, urutan[1:]):
        print(f"  {nama:9s}: {(t_berikut - t) / 60:.1f} menit")
    print(f"Kalimat     : {len(r['segmen'])}, pembicara {len(r['peserta'])}, bab {len(r['bab'])}")
    ring = [t["kode"] for t in r["templates"] if t["ada"]]
    print(f"Ringkasan   : {ring or 'belum ada'}")
    for kode in ring:
        print(f"  pemeriksa {kode}: {j.ambil_ringkasan(rid, kode)['masalah'] or 'LULUS'}")
    return 0 if r["ada_transkrip"] else 1


if __name__ == "__main__":
    sys.exit(main())
