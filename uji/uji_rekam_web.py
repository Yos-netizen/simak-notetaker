"""Uji Tahap 5d dengan mikrofon asli: rekam 60 detik lewat tampilan baru, tandai, catat, jendela mini, Stop.

Memakai SALINAN database di folder sementara, jadi daftar rapat Anda tidak bertambah.
Selama 60 detik, bicaralah atau putar video supaya ada suara.

    .venv\\Scripts\\python.exe uji\\uji_rekam_web.py [folder-gambar]
"""

import json
import shutil
import sys
import tempfile
import time
import wave
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))
sys.path.insert(0, str(AKAR / "uji"))

import webview  # noqa: E402

import jalankan_simak as js  # noqa: E402
from notula import lokasi  # noqa: E402
from notula.antrean import Antrean  # noqa: E402
from notula.jembatan import Jembatan  # noqa: E402
from notula.penyimpanan import Penyimpanan  # noqa: E402
from notula.perekam import Perekam, daftar_mikrofon  # noqa: E402
from uji_tampilan_web import simpan_gambar  # noqa: E402

FOLDER_GAMBAR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir())
TANDA = (10, 30, 50)  # detik: tanda, catatan, tanda
LAMA = 60
hasil = []


def cek(nama, kondisi, rincian=""):
    hasil.append(bool(kondisi))
    print(("LULUS " if kondisi else "GAGAL ") + nama + (f" ({rincian})" if rincian else ""), flush=True)


def jalankan(jendela, jembatan, antrean, db, rekaman):
    import uji_tampilan_web

    uji_tampilan_web.FOLDER_GAMBAR = FOLDER_GAMBAR
    j = jendela.evaluate_js
    try:
        for _ in range(40):
            if j("!!(window.Simak && document.querySelector('.sidebar [data-aksi=\"rekam\"]'))"):
                break
            time.sleep(0.25)
        j("document.querySelector('.sidebar [data-aksi=\"rekam\"]').click()")
        time.sleep(1.5)
        cek("kotak persetujuan muncul", j("document.querySelector('.kotak-modal h2').textContent") == "Sebelum merekam")
        jumlah_mik = j("document.querySelectorAll('#mikRekam option').length")
        cek("mikrofon asli terdaftar", jumlah_mik >= 1, f"{jumlah_mik} mikrofon")
        j("document.getElementById('judulRekam').value = 'Uji rekam 60 detik'")
        j("document.querySelector('.kotak-modal [data-jenis=\"tatap_muka\"]').click()")
        print("\n>>> MULAI BICARA SEKARANG (atau putar video) selama 60 detik <<<\n", flush=True)
        j("document.querySelector('[data-aksi=\"mulaiRekam\"]').click()")
        mulai = time.time()
        time.sleep(2)
        cek("layar merekam muncul", j("!!document.querySelector('.layar-rekam')"))

        level_tertinggi = [0.0]
        detik_klik = []  # waktu menurut jam perekam saat tombol ditekan

        def tunggu_sampai(detik):
            while time.time() - mulai < detik:
                s = jembatan.status_rekam()
                level_tertinggi[0] = max(level_tertinggi[0], s.get("level_mikrofon", 0.0))
                time.sleep(0.1)

        def info_jendela(w):
            return json.loads(w.evaluate_js(
                "JSON.stringify({w: innerWidth, h: innerHeight, isi: document.getElementById('mini').scrollHeight, "
                "timer: (document.getElementById('timer') || {}).textContent, pil: document.body.classList.contains('pil')})"))

        tunggu_sampai(TANDA[0])
        detik_klik.append(jembatan.status_rekam()["detik"])
        j("document.querySelector('[data-aksi=\"tandaiMomen\"]').click()")
        print(f"  {time.time() - mulai:5.1f} detik: tandai", flush=True)
        tunggu_sampai(15)
        simpan_gambar("Simak", "simak-5d-merekam.png")
        tunggu_sampai(18)
        # Tombol kuning (kecilkan) saat merekam: jendela utama berganti jendela mini
        j("document.querySelector('[data-aksi=\"kecilkan\"]').click()")
        time.sleep(3)
        mini = next((w for w in webview.windows if w.title == "Simak mini"), None)
        cek("tombol kecilkan saat merekam membuka jendela mini", mini is not None)
        if mini:
            ukuran = info_jendela(mini)
            cek("isi jendela mini muat (skala layar diperhitungkan)", ukuran["isi"] <= ukuran["h"] + 2, str(ukuran))
            simpan_gambar("Simak mini", "simak-5d-mini.png")
            tunggu_sampai(23)
            mini.evaluate_js("document.querySelector('[data-aksi=\"ciutkanMini\"]').click()")
            time.sleep(2)
            ukuran = info_jendela(mini)
            cek("menciut menjadi pil REC kecil yang tetap terlihat", ukuran["pil"] and ukuran["w"] <= 160 and ukuran["h"] <= 50,
                str(ukuran))
            simpan_gambar("Simak mini", "simak-5d-pil.png")
            tunggu_sampai(27)
            mini.evaluate_js("document.querySelector('.tombol-pil').click()")
            time.sleep(2)
            ukuran = info_jendela(mini)
            cek("klik pil membuka jendela mini lagi", not ukuran["pil"] and ukuran["isi"] <= ukuran["h"] + 2, str(ukuran))
        tunggu_sampai(TANDA[1])
        detik_klik.append(jembatan.status_rekam()["detik"])
        j("document.getElementById('catatanRekam').value = 'Catatan uji di detik tiga puluh'")
        j("document.querySelector('[data-aksi=\"simpanCatatan\"]').click()")
        print(f"  {time.time() - mulai:5.1f} detik: catatan", flush=True)
        tunggu_sampai(40)
        if mini:
            mini.evaluate_js("document.querySelector('[data-aksi=\"kembaliPenuh\"]').click()")
            time.sleep(2)
            cek("kembalikan menutup mini", not any(w.title == "Simak mini" for w in webview.windows))
        tunggu_sampai(TANDA[2])
        detik_klik.append(jembatan.status_rekam()["detik"])
        j("document.querySelector('[data-aksi=\"tandaiMomen\"]').click()")
        print(f"  {time.time() - mulai:5.1f} detik: tandai", flush=True)
        tunggu_sampai(LAMA)
        cek("meter mikrofon bergerak selama merekam", level_tertinggi[0] > 0.02, f"tertinggi {level_tertinggi[0]:.2f}")
        j("document.querySelector('[data-aksi=\"stopRekam\"]').click()")
        print(f"  {time.time() - mulai:5.1f} detik: stop", flush=True)
        time.sleep(3)
        cek("setelah Stop pindah ke layar diproses", j("!!document.querySelector('.kartu-proses')"))
        simpan_gambar("Simak", "simak-5d-diproses.png")

        simpan = Penyimpanan(db, rekaman)
        rapat = simpan.daftar_rapat()[0]
        momen = simpan.ambil_momen(rapat.id)
        durasi = {}
        for f in rapat.folder.glob("*.wav"):
            with wave.open(str(f)) as w:
                durasi[f.name] = w.getnframes() / w.getframerate()
        simpan.tutup()
        cek("judul dan jenis rapat tersimpan", (rapat.judul, rapat.jenis) == ("Uji rekam 60 detik", "tatap_muka"))
        cek("dua file suara sekitar 60 detik", len(durasi) == 2 and all(abs(d - LAMA) <= 2 for d in durasi.values()),
            ", ".join(f"{k} {v:.1f} detik" for k, v in durasi.items()))
        # Dibandingkan dengan jam perekam saat tombol ditekan (perekam butuh sekitar 1 detik membuka mikrofon)
        selisih = [abs(m.detik - t) for m, t in zip(momen, detik_klik)]
        cek("tiga momen tercatat dengan waktu yang cocok (selisih paling banyak 1 detik)",
            len(momen) == 3 and max(selisih) <= 1.0,
            ", ".join(f"{m.detik:.1f} vs {t:.1f}" for m, t in zip(momen, detik_klik)))
        cek("catatan cepat tersimpan", momen[1].jenis == "catatan" and "detik tiga puluh" in momen[1].teks)

        print("\nMenunggu antrean memproses rekaman...", flush=True)
        for _ in range(600):
            s = antrean.status(rapat.id)
            if s and s["status"] not in ("menunggu", "berjalan"):
                break
            time.sleep(1)
        cek("rekaman diproses penuh oleh antrean", s["status"] == "selesai", f"{s['status']} {s['pesan']}")
    except Exception as e:  # laporkan lalu tutup
        cek(f"uji berjalan tanpa pengecualian: {type(e).__name__}: {e}", False)
    finally:
        for w in list(webview.windows):
            w.destroy()


def main():
    kerja = Path(tempfile.mkdtemp(prefix="simak-uji-rekam-"))
    db, rekaman = kerja / "notula.db", kerja / "rekaman"
    shutil.copy2(lokasi.DATABASE, db)
    asli = js.buat_antrean()
    antrean = Antrean(db, rekaman, asli.buat_transkriptor, asli.buat_pemisah, asli.buat_ai)
    antrean.mulai()
    jembatan = Jembatan(db, rekaman, antrean=antrean, perekam=Perekam(), daftar_mikrofon=daftar_mikrofon)
    jendela = js.buat_jendela(jembatan, focus=False, x=40, y=40)
    js.pasang_jendela_mini(jembatan, jendela)
    webview.start(jalankan, (jendela, jembatan, antrean, db, rekaman), http_server=True, private_mode=True)
    antrean.berhenti()
    print(f"\nGambar disimpan di: {FOLDER_GAMBAR}")
    print(f"HASIL: {sum(hasil)} dari {len(hasil)} LULUS")
    return 0 if hasil and all(hasil) else 1


if __name__ == "__main__":
    sys.exit(main())
