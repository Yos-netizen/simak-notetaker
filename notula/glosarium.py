"""Kamus istilah dari konfigurasi/glosarium.txt: satu kamus untuk semua rapat, bisa diedit
sendiri dan bertambah dari usulan AI.

Format satu baris:  Penulisan benar | arti (boleh kosong) | salah dengar, dipisah koma
Baris kosong dan baris yang diawali # diabaikan.

Kamus dipakai di tiga tempat: kata petunjuk Whisper, perbaikan ejaan hasil AI, dan pemeriksa.
"""

import re
from datetime import date
from dataclasses import dataclass, field

from notula import lokasi

FILE_GLOSARIUM = lokasi.KONFIGURASI / "glosarium.txt"
BATAS_TOKEN_PETUNJUK = 223  # faster-whisper memotong petunjuk di max_length // 2 - 1 token (dicek 24-10-2026)


@dataclass
class Istilah:
    benar: str
    arti: str = ""
    salah: list[str] = field(default_factory=list)


def baca_glosarium(path=None):
    path = path or FILE_GLOSARIUM
    hasil = []
    for baris in path.read_text(encoding="utf-8").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#"):
            continue
        kolom = [k.strip() for k in baris.split("|")] + ["", ""]
        salah = [s.strip() for s in kolom[2].split(",") if s.strip()]
        hasil.append(Istilah(kolom[0], kolom[1], salah))
    return hasil


def kata_petunjuk(istilah):
    """Istilah glosarium sebagai kata petunjuk (hotwords) Whisper.

    Uji 4b (24-10-2026): WER rata-rata bacaan pemilik dan naskah PRK turun dari 4,9% ke 1,9%,
    'Golf YKN' dan 'Lina' tidak lagi salah dengar, dan tidak ada istilah yang dipaksakan
    muncul di rekaman tanpa ucapan maupun rekaman Zoom. Tanda kurung dibuang supaya
    'Marlina (Lina)' menjadi 'Marlina Lina'.
    """
    return ", ".join(re.sub(r"[()]", "", i.benar).strip() for i in istilah)


def _pola(kata):
    return re.compile(rf"(?<!\w){re.escape(kata)}(?!\w)", flags=re.IGNORECASE)


def frekuensi(istilah, teks):
    """Berapa kali setiap istilah (termasuk ejaan salahnya) muncul di teks."""
    return {i.benar: sum(len(_pola(k).findall(teks)) for k in [i.benar, *i.salah]) for i in istilah}


def urutkan_menurut_frekuensi(istilah, teks):
    """Istilah yang paling sering muncul di rapat-rapat sebelumnya di depan; seri tetap urutan file."""
    hitung = frekuensi(istilah, teks)
    return sorted(istilah, key=lambda i: -hitung[i.benar])


def pilih_petunjuk(istilah, hitung_token, batas=BATAS_TOKEN_PETUNJUK):
    """Ambil istilah dari depan selama muat dalam batas token Whisper.

    Mengembalikan (teks petunjuk, istilah yang tidak muat), supaya pengguna bisa diberi tahu.
    """
    masuk, tidak_muat = [], []
    for i in istilah:
        calon = kata_petunjuk(masuk + [i])
        if hitung_token(calon) <= batas:
            masuk.append(i)
        else:
            tidak_muat.append(i)
    return kata_petunjuk(masuk), tidak_muat


def betulkan_ejaan(teks, istilah):
    """Ganti ejaan salah (dan huruf besar kecil yang salah) dengan penulisan di kamus.

    Uji 24-10-2026: ketiga model AI lokal menulis 'dana sentosa' padahal kamus 'Dana Sentosa'.
    Mengembalikan (teks baru, jumlah perbaikan).
    """
    jumlah = 0
    pasangan = []
    for i in istilah:
        for salah in i.salah:
            pasangan.append((salah, i.benar))
        if "(" not in i.benar:  # 'Marlina (Lina)' tidak dipakai untuk mencocokkan huruf besar kecil
            pasangan.append((i.benar, i.benar))
    # Yang panjang dulu, supaya 'golf ykn' dibetulkan utuh sebelum 'ykn'
    for salah, benar in sorted(pasangan, key=lambda p: -len(p[0])):
        def ganti(m, benar=benar):
            nonlocal jumlah
            if m.group(0) != benar:
                jumlah += 1
            return benar

        teks = _pola(salah).sub(ganti, teks)
    return teks, jumlah


def tambah_istilah(baru, path=None, keterangan=""):
    """Tambahkan istilah baru ke akhir file kamus. Yang sudah ada (termasuk sebagai ejaan salah) dilewati.

    Mengembalikan daftar istilah yang benar-benar ditambahkan.
    """
    path = path or FILE_GLOSARIUM
    lama = baca_glosarium(path) if path.exists() else []
    sudah = {k.lower() for i in lama for k in [i.benar, *i.salah]}
    ditambah = []
    for b in baru:
        b = " ".join(str(b).replace("|", " ").split())
        if b and b.lower() not in sudah:
            ditambah.append(b)
            sudah.add(b.lower())
    if ditambah:
        catatan = f"\n# Ditambahkan {date.today():%d-%m-%Y}" + (f" dari {keterangan}" if keterangan else "") + "\n"
        isi = path.read_text(encoding="utf-8") if path.exists() else ""
        if isi and not isi.endswith("\n"):
            isi += "\n"
        path.write_text(isi + catatan + "".join(f"{b} | |\n" for b in ditambah), encoding="utf-8")
    return ditambah


def _bersih(teks):
    return " ".join(str(teks or "").replace("|", " ").split())


def simpan_istilah(benar, arti="", salah="", lama=None, path=None):
    """Tambah atau ubah satu istilah dari halaman Pengaturan. `lama`: penulisan sebelum diubah.

    Baris lain dan komentar di file tidak disentuh. Mengembalikan pesan galat, atau None bila berhasil.
    """
    path = path or FILE_GLOSARIUM
    benar, arti = _bersih(benar), _bersih(arti)
    salah = ", ".join(s for s in (_bersih(x) for x in str(salah or "").split(",")) if s)
    if not benar:
        return "Penulisan yang benar belum diisi."
    # Istilah baru tidak boleh menimpa yang sudah ada; saat mengubah, istilah lamanya sendiri dikecualikan
    kunci = (lama or "").lower()
    baris = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    lain = [i for i in (baca_glosarium(path) if path.exists() else []) if i.benar.lower() != kunci]
    if any(i.benar.lower() == benar.lower() for i in lain):
        return f"'{benar}' sudah ada di kamus."
    baru = f"{benar} | {arti} | {salah}".rstrip()
    for n, b in enumerate(baris):
        if b.strip() and not b.lstrip().startswith("#") and b.split("|")[0].strip().lower() == kunci:
            baris[n] = baru
            break
    else:
        baris.append(baru)
    path.write_text("\n".join(baris) + "\n", encoding="utf-8")
    return None


def hapus_istilah(benar, path=None):
    """Buang satu istilah dari kamus. True bila ada yang dibuang."""
    path = path or FILE_GLOSARIUM
    if not path.exists():
        return False
    baris = path.read_text(encoding="utf-8").splitlines()
    sisa = [b for b in baris if b.lstrip().startswith("#") or b.split("|")[0].strip().lower() != _bersih(benar).lower()]
    if len(sisa) == len(baris):
        return False
    path.write_text("\n".join(sisa) + "\n", encoding="utf-8")
    return True


def teks_untuk_perintah(istilah):
    """Daftar glosarium untuk paket notulen Claude."""
    baris = []
    for i in istilah:
        teks = f"- {i.benar}"
        if i.arti:
            teks += f": {i.arti}"
        if i.salah:
            teks += f" (bisa tertulis salah sebagai: {', '.join(i.salah)})"
        baris.append(teks)
    return "\n".join(baris)


def gabung_dari(path_lama, path_baru=None):
    """Salin istilah dari kamus lama yang belum ada di kamus tujuan (dicocokkan dari penulisan yang benar).

    Kamus tujuan dicadangkan dulu ke berkas .bak. Istilah yang sudah ada tidak diubah. Mengembalikan jumlah yang ditambah.
    """
    import shutil

    path_baru = path_baru or FILE_GLOSARIUM
    if path_baru.exists():
        shutil.copy2(path_baru, path_baru.with_name(path_baru.name + ".bak"))
    ditambah = 0
    for i in baca_glosarium(path_lama):
        galat = simpan_istilah(i.benar, i.arti, ", ".join(i.salah), None, path=path_baru)
        ditambah += 0 if galat else 1
    return ditambah
