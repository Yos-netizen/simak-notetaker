"""Pemeriksa notulen otomatis (dipindah dari uji/periksa_notulen.py, Tahap 1d).

Yang diperiksa:
    1. Bagian wajib dari template ada (bawaan: Keputusan dan Tindak Lanjut)
    2. Setiap keputusan dan tugas punya rujukan [mm:ss]
    3. Setiap rujukan [mm:ss] di notulen benar-benar ada di transkrip
    4. Kolom PIC dan Tenggat terisi (nama, tanggal, atau BELUM DITENTUKAN)
    5. Tidak ada istilah glosarium yang masih ditulis dengan ejaan salah dengar
    6. Tidak ada em dash
"""

import re

POLA_WAKTU = re.compile(r"\[(\d{2}:\d{2}(?::\d{2})?)\]")
EM_DASH = "—"


def _bagian(notulen, judul):
    cocok = re.search(rf"^## {judul}\s*$(.*?)(?=^## |\Z)", notulen, flags=re.M | re.S)
    return cocok.group(1) if cocok else None


BAGIAN_BAWAAN = ("Keputusan", "Tindak Lanjut")


def periksa(notulen, waktu_transkrip, istilah, bagian=BAGIAN_BAWAAN):
    """Kembalikan daftar masalah; daftar kosong berarti LULUS.

    `waktu_transkrip` adalah himpunan teks waktu ("01:05") dari awal setiap kalimat transkrip.
    `bagian` adalah judul `## ...` yang wajib ada, dari template yang dipakai.
    """
    masalah = []
    for judul in bagian:
        if _bagian(notulen, judul) is None:
            masalah.append(f"Bagian '## {judul}' tidak ada")
    keputusan = _bagian(notulen, "Keputusan")
    tindak = _bagian(notulen, "Tindak Lanjut")

    if keputusan:
        for b in re.findall(r"^\d+\.\s+(.*)$", keputusan, flags=re.M):
            if not POLA_WAKTU.search(b):
                masalah.append(f"Keputusan tanpa rujukan waktu: {b}")

    if tindak:
        baris_tabel = [b for b in tindak.splitlines() if b.strip().startswith("|")][2:]
        for b in baris_tabel:
            kolom = [k.strip() for k in b.strip().strip("|").split("|")]
            if len(kolom) < 5:
                masalah.append(f"Baris tindak lanjut tidak lengkap: {b.strip()}")
                continue
            _, tugas, pic, tenggat, rujukan = kolom[:5]
            if not pic:
                masalah.append(f"PIC kosong: {tugas}")
            if not tenggat:
                masalah.append(f"Tenggat kosong: {tugas}")
            if not POLA_WAKTU.search(rujukan):
                masalah.append(f"Tugas tanpa rujukan waktu: {tugas}")
        # Template berbentuk daftar (misalnya Ringkasan umum): setiap butir tugas wajib punya rujukan
        for b in re.findall(r"^\s*-\s+(.*)$", tindak, flags=re.M):
            if not POLA_WAKTU.search(b) and not b.lower().startswith("tidak ada"):
                masalah.append(f"Tugas tanpa rujukan waktu: {b}")

    for w in POLA_WAKTU.findall(notulen):
        if w not in waktu_transkrip:
            masalah.append(f"Rujukan [{w}] tidak ada di transkrip")

    for i in istilah:
        for salah in i.salah:
            if re.search(rf"(?<!\w){re.escape(salah)}(?!\w)", notulen):
                masalah.append(f"Istilah salah eja: '{salah}' seharusnya '{i.benar}'")

    if EM_DASH in notulen:
        masalah.append(f"Ada {notulen.count(EM_DASH)} em dash")
    return masalah
