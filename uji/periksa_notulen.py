"""Pemeriksa notulen otomatis: cocokkan notulen dengan transkrip dan glosarium.

Cara pakai (dari folder Notula):
    .venv\\Scripts\\python.exe uji\\periksa_notulen.py NOTULEN.md TRANSKRIP-berlabel.txt

Yang diperiksa:
    1. Setiap keputusan dan tugas punya rujukan [mm:ss]
    2. Setiap rujukan [mm:ss] di notulen benar-benar ada di transkrip
    3. Kolom PIC dan Tenggat terisi (nama, tanggal, atau BELUM DITENTUKAN)
    4. Tidak ada istilah glosarium yang masih ditulis dengan ejaan salah dengar
    5. Tidak ada em dash
Keluar dengan kode 1 bila ada yang GAGAL.
"""

import argparse
import re
import sys
from pathlib import Path

FOLDER_KONFIGURASI = Path(__file__).resolve().parent.parent / "konfigurasi"
POLA_WAKTU = re.compile(r"\[(\d{2}:\d{2}(?::\d{2})?)\]")


def bagian(notulen, judul):
    cocok = re.search(rf"^## {judul}\s*$(.*?)(?=^## |\Z)", notulen, flags=re.M | re.S)
    return cocok.group(1) if cocok else None


def salah_dengar():
    pasangan = []
    for b in (FOLDER_KONFIGURASI / "glosarium.txt").read_text(encoding="utf-8").splitlines():
        if b.strip() and not b.startswith("#"):
            kolom = [k.strip() for k in b.split("|")] + ["", ""]
            for salah in filter(None, (s.strip() for s in kolom[2].split(","))):
                pasangan.append((kolom[0], salah))
    return pasangan


def periksa(notulen, transkrip):
    gagal = []
    waktu_transkrip = set(POLA_WAKTU.findall(transkrip))

    keputusan = bagian(notulen, "Keputusan")
    tindak = bagian(notulen, "Tindak Lanjut")
    if keputusan is None:
        gagal.append("Bagian '## Keputusan' tidak ada")
    if tindak is None:
        gagal.append("Bagian '## Tindak Lanjut' tidak ada")

    if keputusan:
        for b in re.findall(r"^\d+\.\s+(.*)$", keputusan, flags=re.M):
            if not POLA_WAKTU.search(b):
                gagal.append(f"Keputusan tanpa rujukan timestamp: {b}")

    if tindak:
        baris_tabel = [b for b in tindak.splitlines() if b.strip().startswith("|")][2:]
        for b in baris_tabel:
            kolom = [k.strip() for k in b.strip().strip("|").split("|")]
            if len(kolom) < 5:
                gagal.append(f"Baris tindak lanjut tidak lengkap: {b.strip()}")
                continue
            _, tugas, pic, tenggat, rujukan = kolom[:5]
            if not pic:
                gagal.append(f"PIC kosong: {tugas}")
            if not tenggat:
                gagal.append(f"Tenggat kosong: {tugas}")
            if not POLA_WAKTU.search(rujukan):
                gagal.append(f"Tugas tanpa rujukan timestamp: {tugas}")

    for w in POLA_WAKTU.findall(notulen):
        if w not in waktu_transkrip:
            gagal.append(f"Rujukan [{w}] tidak ada di transkrip")

    for benar, salah in salah_dengar():
        if re.search(rf"(?<!\w){re.escape(salah)}(?!\w)", notulen):
            gagal.append(f"Istilah salah eja: '{salah}' seharusnya '{benar}'")

    if "—" in notulen:
        gagal.append(f"Ada {notulen.count(chr(0x2014))} em dash")

    return gagal


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("notulen")
    parser.add_argument("transkrip")
    args = parser.parse_args()

    notulen = Path(args.notulen).read_text(encoding="utf-8")
    transkrip = Path(args.transkrip).read_text(encoding="utf-8")
    gagal = periksa(notulen, transkrip)
    rujukan = POLA_WAKTU.findall(notulen)
    print(f"Rujukan timestamp diperiksa: {len(rujukan)}")
    if gagal:
        print(f"HASIL: GAGAL ({len(gagal)} masalah)")
        for g in gagal:
            print(f"  - {g}")
        raise SystemExit(1)
    print("HASIL: LULUS")


if __name__ == "__main__":
    main()
