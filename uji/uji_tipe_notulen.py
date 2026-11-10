"""Uji tipe notulen dengan AI sungguhan (Ollama) memakai skenario FIKTIF di uji/skenario_fiktif.py.

Tidak merekam, tidak membaca database atau data pengguna, dan tidak pernah memakai layanan awan.
Untuk tiap tipe: (1) AI diminta menyarankan tipe dan dibandingkan dengan yang diharapkan,
(2) notulen dibuat, lalu diperiksa pemeriksa Simak dan jebakan khusus tipe itu
(keputusan yang dikarang, komitmen yang salah angka, gagasan yang tidak dipilih, dan sebagainya).

    .venv\\Scripts\\python.exe uji\\uji_tipe_notulen.py                 semua tipe
    .venv\\Scripts\\python.exe uji\\uji_tipe_notulen.py mitra-donatur   satu tipe
    .venv\\Scripts\\python.exe uji\\uji_tipe_notulen.py --model qwen3.5:4b
    .venv\\Scripts\\python.exe uji\\uji_tipe_notulen.py mitra-donatur --ulang 3   tiga kali, lihat apakah stabil

Hasil teks disimpan di folder sementara (dicetak di akhir) supaya bisa dibaca sendiri.
Kode keluar 0 bila semua LULUS, 1 bila ada yang GAGAL.
"""

import re
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from skenario_fiktif import SKENARIO  # noqa: E402

from notula.penyimpanan import Rapat, Segmen  # noqa: E402
from notula.periksa import _bagian  # noqa: E402
from notula.ringkasan import buat_ringkasan, sarankan_template  # noqa: E402
from notula.template import ambil_template  # noqa: E402


def buat_segmen(skenario):
    k = skenario["kalimat"]
    return [Segmen(float(d), float(k[i + 1][0] if i + 1 < len(k) else d + 8), "sistem", p, t) for i, (d, p, t) in enumerate(k)]


def buat_rapat(skenario):
    akhir = skenario["kalimat"][-1][0] + 10
    return Rapat(1, skenario["judul"], datetime(2026, 11, 10, 9, 0), float(akhir), Path("."), "ditranskrip")


def cek_jebakan(teks, skenario):
    """Daftar masalah dari jebakan khusus skenario (kata wajib hilang, kata terlarang muncul di bagian yang salah)."""
    masalah = []
    for judul, kata in skenario["harus_ada"]:
        isi = (_bagian(teks, judul) or "").lower()
        if not any(k.lower() in isi for k in kata):
            masalah.append(f"Bagian '{judul}' tidak memuat: {' / '.join(kata)}")
    for judul, kata in skenario["tidak_boleh"]:
        isi = (_bagian(teks, judul) or "").lower()
        for k in kata:
            if k.lower() in isi:
                masalah.append(f"Bagian '{judul}' tidak boleh memuat '{k}'")
    return masalah


def bagian_terkait(teks, masalah):
    """Isi bagian notulen yang disebut dalam pesan masalah (judulnya di antara tanda petik tunggal), untuk dicetak."""
    judul = dict.fromkeys(re.findall(r"Bagian '([^']+)'", " ".join(masalah)))
    return {j: (_bagian(teks, j) or "(bagian tidak ditemukan)").strip() for j in judul}


def uji_satu(ai, kode, skenario, folder_hasil, nama_berkas=None):
    segmen, template = buat_segmen(skenario), ambil_template(kode)
    t = time.perf_counter()
    saran = sarankan_template(ai, segmen)
    hasil = buat_ringkasan(ai, buat_rapat(skenario), segmen, template, istilah=[])
    masalah_jebakan = cek_jebakan(hasil.teks, skenario)
    (folder_hasil / f"{nama_berkas or kode}.md").write_text(hasil.teks, encoding="utf-8")
    return {"kode": kode, "saran": saran, "saran_cocok": saran == skenario["saran"], "pemeriksa": hasil.masalah,
            "jebakan": masalah_jebakan, "isi_bagian": bagian_terkait(hasil.teks, masalah_jebakan), "detik": time.perf_counter() - t, "lulus": not hasil.masalah and not masalah_jebakan}


def cetak(h):
    status = "LULUS" if h["lulus"] else "GAGAL"
    print(f"\n[{status}] {h['kode']}  ({h['detik']:.0f} detik)")
    print(f"  saran AI: {h['saran']} ({'cocok' if h['saran_cocok'] else 'BEDA dari yang diharapkan'})")
    for m in h["pemeriksa"]:
        print(f"  pemeriksa: {m}")
    for m in h["jebakan"]:
        print(f"  jebakan:   {m}")
    for judul, isi in h["isi_bagian"].items():  # skenario fiktif, aman dicetak
        print(f"  --- isi bagian '{judul}' ---")
        print("\n".join("  | " + baris for baris in isi.splitlines()))


def main(argv):
    model = None
    if "--model" in argv:
        i = argv.index("--model")
        model = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    ulang = 1
    if "--ulang" in argv:
        i = argv.index("--ulang")
        ulang = max(1, int(argv[i + 1]))
        argv = argv[:i] + argv[i + 2:]
    kode_diminta = argv or list(SKENARIO)
    tak_dikenal = [k for k in kode_diminta if k not in SKENARIO]
    if tak_dikenal:
        print("Skenario tidak ada:", ", ".join(tak_dikenal), "| tersedia:", ", ".join(SKENARIO))
        return 2
    from notula.ai_lokal import AILokal, AITidakTersedia  # hanya AI di laptop: tidak ada jalan ke awan

    ai = AILokal(model)
    try:
        ai.periksa_siap()
    except AITidakTersedia as e:
        print("AI belum siap:", e)
        return 2
    folder = Path(tempfile.mkdtemp(prefix="simak-uji-tipe-"))
    print(f"Model: {ai.model} | {len(kode_diminta)} skenario fiktif x {ulang} | hasil teks: {folder}")
    semua = []
    for kode in kode_diminta:
        for k in range(ulang):
            h = uji_satu(ai, kode, SKENARIO[kode], folder, nama_berkas=kode if ulang == 1 else f"{kode}-{k + 1}")
            cetak(h)
            semua.append(h)
    lulus = sum(h["lulus"] for h in semua)
    cocok = sum(h["saran_cocok"] for h in semua)
    print(f"\nRINGKAS: {lulus}/{len(semua)} uji LULUS, saran tipe benar {cocok}/{len(semua)}. Hasil teks: {folder}")
    return 0 if lulus == len(semua) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
