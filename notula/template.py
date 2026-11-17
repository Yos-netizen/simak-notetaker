"""Template ringkasan dari konfigurasi/template/*.md, yang bisa diubah dan ditambah sendiri.

Bentuk file:
    ---
    nama: Ringkasan umum
    kategori: Umum
    cocok_untuk: Rapat apa pun; Bila ragu memilih tipe
    deskripsi: satu kalimat penjelasan
    bagian: Ringkasan, Poin Penting, Tindak Lanjut
    ---
    (perintah dan format keluaran)

`kategori` mengelompokkan tipe di pemilih (lihat URUTAN_KATEGORI; yang tidak dikenal ditaruh di akhir).
`cocok_untuk` adalah daftar contoh pemakaian, dipisah tanda titik koma, ditampilkan sebagai "Biasanya untuk".
Keduanya boleh kosong pada template buatan sendiri.
`bagian` adalah judul `## ...` yang wajib ada; dipakai pemeriksa. ATURAN_UMUM selalu
ditambahkan di depan setiap template, supaya template buatan sendiri ikut aturan dasar.
"""

import re
from dataclasses import dataclass, field

from notula import lokasi

FOLDER_TEMPLATE = lokasi.KONFIGURASI / "template"
KODE_BAWAAN = "ringkasan-umum"
# 24-10-2026: Notulen formal dan Notulen YKN digabung menjadi satu template Notulen
URUTAN_KATEGORI = ("Umum", "Resmi", "Kerja tim", "Hubungan eksternal", "Percakapan dan belajar")
ALIAS = {"notulen-lai": "notulen", "notulen-formal": "notulen"}

ATURAN_UMUM = """ATURAN WAJIB
1. Tulis dalam Bahasa Indonesia yang baku dan ringkas. Istilah bahasa Inggris yang dipakai peserta boleh tetap apa adanya.
2. Jangan pernah memakai karakter em dash. Pakai koma, titik dua, atau tanda kurung.
3. Hanya catat yang benar-benar ada di transkrip. Jangan menebak, jangan menambah.
4. Keputusan hanya hal yang disepakati bersama secara jelas. Permintaan agar seseorang mengerjakan sesuatu adalah TUGAS, bukan keputusan. Usulan, pendapat, atau diskusi yang belum disepakati juga bukan keputusan.
5. Jika PIC atau tenggat tidak disebut, tulis BELUM DITENTUKAN. Jangan menebak dari konteks.
6. Rujukan waktu ditulis [mm:ss] persis seperti waktu mulai baris transkrip yang menjadi dasarnya. Jangan membuat waktu yang tidak ada di transkrip.
7. Transkrip dibuat mesin dan bisa salah dengar. Eja istilah dan nama sesuai KAMUS bila ada. Jangan mengubah makna.
8. Nama atau label pembicara dipakai apa adanya.
9. Bila di tengah atau akhir rapat ada koreksi atau perubahan (tanggal, angka, nama, keputusan yang diralat atau diperluas), pakai versi TERAKHIR yang disebut, jangan versi pertama. Jangan menulis keduanya sebagai fakta yang berlaku.
10. Tanggal atau waktu yang berupa rentang ditulis lengkap dari awal sampai akhir (misalnya 29 November sampai 20 Desember), dengan menggabungkan semua bagian rapat yang menyebutnya. Jangan hanya menulis salah satu ujungnya."""


@dataclass
class Template:
    kode: str
    nama: str
    deskripsi: str = ""
    bagian: list[str] = field(default_factory=list)
    isi: str = ""
    kategori: str = ""
    cocok_untuk: list[str] = field(default_factory=list)

    def perintah(self):
        return f"{ATURAN_UMUM}\n\n{self.isi.strip()}"


def baca_template(path):
    teks = path.read_text(encoding="utf-8")
    data = {}
    cocok = re.match(r"^---\s*\n(.*?)\n---\s*\n", teks, flags=re.S)
    if cocok:
        for baris in cocok.group(1).splitlines():
            if ":" in baris:
                kunci, nilai = baris.split(":", 1)
                data[kunci.strip()] = nilai.strip()
        teks = teks[cocok.end():]
    bagian = [b.strip() for b in data.get("bagian", "").split(",") if b.strip()]
    if not bagian:  # tanpa keterangan: ambil semua judul '## ' dari format
        bagian = re.findall(r"^## (.+?)\s*$", teks, flags=re.M)
    cocok = [c.strip() for c in data.get("cocok_untuk", "").split(";") if c.strip()]
    return Template(path.stem, data.get("nama", path.stem.replace("-", " ").capitalize()),
                    data.get("deskripsi", ""), bagian, teks, data.get("kategori", ""), cocok)


def daftar_template(folder=None):
    """Semua template: Ringkasan umum dulu, lalu per kategori (urutan URUTAN_KATEGORI), lalu menurut nama."""
    folder = folder or FOLDER_TEMPLATE
    semua = [baca_template(p) for p in sorted(folder.glob("*.md"))]
    return sorted(semua, key=lambda t: (t.kode != KODE_BAWAAN, _urutan_kategori(t.kategori), t.nama.lower()))


def _urutan_kategori(kategori):
    return URUTAN_KATEGORI.index(kategori) if kategori in URUTAN_KATEGORI else len(URUTAN_KATEGORI)


def ambil_template(kode, folder=None):
    kode = ALIAS.get(kode, kode)
    for t in daftar_template(folder):
        if t.kode == kode:
            return t
    return None
