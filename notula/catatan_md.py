"""Catatan rapat sebagai Markdown untuk folder Obsidian (vault): YAML di kepala, tugas bercentang, transkrip terlipat.

Berkas ditulis di folder yang dipilih pemakai. Berkas yang sudah ada tidak pernah ditimpa tanpa persetujuan, karena pemakai
mungkin sudah menambah catatannya sendiri di Obsidian.
"""

import json
import os
import re
from pathlib import Path

from notula.penyimpanan import kunci_tugas
from notula.transkripsi import jam

BAGIAN_TUGAS = re.compile(r"tindak lanjut|kesepakatan", re.I)  # sama dengan centang di tampilan (aplikasi.js)
NAMA_JENIS = {"online": "online", "tatap_muka": "tatap muka", "campuran": "campuran"}


def nama_berkas(judul, mulai):
    """Tanggal di depan: urut di Obsidian, dan tidak pernah menjadi nama terlarang Windows seperti CON."""
    aman = " ".join(re.sub(r'[\\/:*?"<>|#^\[\]\x00-\x1f]', " ", judul).split())[:80].rstrip(". ") or "Rapat"
    return f"{mulai:%Y-%m-%d %H.%M} {aman}.md"


def beri_centang(md, selesai=frozenset()):
    """Butir di bagian tindak lanjut menjadi '- [ ]', atau '- [x]' bila sudah dicentang di Simak."""
    keluar, tugas = [], False
    for baris in md.splitlines():
        if baris.startswith("#"):
            tugas = bool(BAGIAN_TUGAS.search(baris))
        butir = re.match(r"^(\s*)[-*]\s+(?!\[[ xX]\])(.*)", baris) if tugas else None
        if butir:
            baris = f"{butir[1]}- [{'x' if kunci_tugas(butir[2]) in selesai else ' '}] {butir[2]}"
        keluar.append(baris)
    return "\n".join(keluar)


def susun(rapat, peserta, ringkasan, bab, segmen, selesai=frozenset()):
    # Teks dalam kutip ganda JSON juga sah di YAML, jadi judul seperti 'Q4: "final"' tidak merusak kepala berkas
    def teks(nilai):
        return json.dumps(nilai, ensure_ascii=False)

    kepala = ["---", f"judul: {teks(rapat.judul)}", f"tanggal: {rapat.mulai:%Y-%m-%d}", f'jam: "{rapat.mulai:%H:%M}"']
    if rapat.durasi_detik:
        kepala.append(f"durasi_menit: {max(1, round(rapat.durasi_detik / 60))}")
    if rapat.jenis in NAMA_JENIS:
        kepala.append(f"jenis: {NAMA_JENIS[rapat.jenis]}")
    if peserta:
        kepala += ["peserta:"] + [f"  - {teks(p)}" for p in peserta]
    kepala += ["tags:", "  - rapat"] + (["  - rahasia"] if rapat.rahasia else []) + ["---"]

    bagian = ["\n".join(kepala), f"# {rapat.judul}"]
    if ringkasan:
        bagian.append(beri_centang(re.sub(r"^# .*\n?", "", ringkasan.strip(), count=1).strip(), selesai))
    if bab:
        bagian.append("## Bab rapat\n\n" + "\n".join(
            f"- **{jam(b.mulai)}** {b.judul}" + (f": {b.ringkas}" if b.ringkas else "") for b in bab))
    if segmen:
        bagian.append("> [!quote]- Transkrip\n" + "\n>\n".join(f"> **{jam(s.mulai)} {s.pembicara}** {s.teks}" for s in segmen))
    return "\n\n".join(b for b in bagian if b) + "\n"


def nama_salinan(path):
    """Nama kosong berikutnya: 'Rapat.md' menjadi 'Rapat (2).md'."""
    n = 2
    while (calon := path.with_name(f"{path.stem} ({n}){path.suffix}")).exists():
        n += 1
    return calon


def tulis(path, isi):
    """Tulis lewat berkas sementara, supaya Obsidian atau aplikasi sinkron tidak membaca berkas setengah jadi."""
    path = Path(path)
    sementara = path.with_name(f".{path.name}.tmp")
    try:
        sementara.write_text(isi, encoding="utf-8", newline="\n")
        os.replace(sementara, path)
    finally:
        sementara.unlink(missing_ok=True)
    return path
