"""Paket ringkasan (perintah template, data rapat, kamus, transkrip) dan pemeriksaannya.

Paket yang sama dipakai untuk AI lokal di laptop dan untuk disalin ke AI lain
(Claude.ai, ChatGPT, dan lain-lain). Modul ini tidak mengirim apa pun ke internet.
"""

import re

from notula import pengaturan
from notula.glosarium import baca_glosarium, teks_untuk_perintah
from notula.periksa import periksa
from notula.template import KODE_BAWAAN, ambil_template
from notula.transkripsi import jam


def nama_file(judul, tanggal, awalan="Notulen"):
    """Awalan-Judul-DD-MM-YYYY, aman untuk nama file Windows."""
    aman = re.sub(r"[^\w]+", "-", judul).strip("-") or "Rapat"
    return f"{awalan}-{aman}-{tanggal:%d-%m-%Y}"


def peserta(segmen):
    """Nama atau label pembicara, urut menurut kemunculan pertama."""
    return list(dict.fromkeys(s.pembicara for s in segmen))


def template_terpilih(template=None):
    if template is not None:
        return template
    return ambil_template(pengaturan.baca()["template_bawaan"]) or ambil_template(KODE_BAWAAN)


def teks_momen(momen):
    """Momen yang ditandai saat merekam, sebagai petunjuk bagian penting untuk AI."""
    if not momen:
        return ""
    baris = [f"- [{jam(m.detik)}] " + (f"catatan: {m.teks}" if m.jenis == "catatan" else "ditandai penting")
             for m in momen]
    return ("MOMEN YANG DITANDAI PESERTA SAAT RAPAT (utamakan bagian transkrip di sekitar waktu ini; "
            "catatan ditulis peserta sendiri)\n" + "\n".join(baris) + "\n\n")


def data_rapat(rapat, segmen, istilah, momen=None, catatan=None):
    """`catatan`: untuk rapat panjang, catatan per bagian menggantikan transkrip lengkap."""
    durasi = jam(rapat.durasi_detik) if rapat.durasi_detik else "tidak diketahui"
    if catatan:
        isi = ("CATATAN PER BAGIAN RAPAT (rapat ini panjang, jadi transkrip lengkapnya sudah dicatat per bagian; "
               f"pakai catatan ini sebagai pengganti TRANSKRIP dan salin rujukan [mm:ss] apa adanya)\n{catatan}\n")
    else:
        isi = "TRANSKRIP\n" + "\n".join(f"[{jam(s.mulai)}] {s.pembicara}: {s.teks}" for s in segmen) + "\n"
    return (
        f"DATA RAPAT\n"
        f"- Judul: {rapat.judul}\n"
        f"- Tanggal: {rapat.mulai:%d-%m-%Y}\n"
        f"- Peserta: {', '.join(peserta(segmen))}\n"
        f"- Durasi rekaman: {durasi}\n\n"
        f"KAMUS (GLOSARIUM)\n{teks_untuk_perintah(istilah)}\n\n"
        f"{teks_momen(momen)}"
        f"{isi}"
    )


def susun_paket(rapat, segmen, istilah=None, template=None, perintah=None):
    """Satu teks utuh untuk ditempel ke AI lain: perintah template lalu data rapat.

    `segmen` sebaiknya dari Penyimpanan.segmen_bernama, supaya nama yang sudah diisi ikut.
    `perintah` (teks) menggantikan template bila diberikan.
    """
    istilah = baca_glosarium() if istilah is None else istilah
    if perintah is None:
        perintah = template_terpilih(template).perintah()
    return f"{perintah}\n\n{data_rapat(rapat, segmen, istilah)}"


def tampak_seperti_notulen(teks, template=None):
    bagian = template_terpilih(template).bagian or ["Keputusan", "Tindak Lanjut"]
    return any(f"## {b}" in teks for b in bagian)


def periksa_notulen(notulen, segmen, istilah=None, template=None):
    istilah = baca_glosarium() if istilah is None else istilah
    bagian = template.bagian if template is not None else ("Keputusan", "Tindak Lanjut")
    return periksa(notulen, {jam(s.mulai) for s in segmen}, istilah, bagian)
