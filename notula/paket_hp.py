"""Paket rapat dari HP (Simak Android): berkas `.simak` berisi satu rekaman dan catatan yang diketik pemakai.

Paket adalah berkas zip dengan dua isi:

- `rapat.json`: judul, waktu mulai, durasi, jenis rapat, tanda Rahasia, dan momen (tanda serta catatan cepat).
- Satu berkas suara yang namanya tertulis di `rapat.json` (`audio.berkas`), misalnya `audio.ogg` (Opus).

Paket dibagikan lewat menu Bagikan Android (Quick Share, kabel USB, aplikasi lain). Tidak ada server. Isi paket tidak
dipercaya: berkas dibaca tanpa diekstrak, nama berkas dicek, dan ukuran dibatasi, karena paket bisa datang dari mana saja.

Kontrak dua sisi: `kontrak/paket-simak.md` menjelaskan format, `tests/test_paket_hp.py` dan tes Android memakai contoh yang sama.
"""

import json
import re
import shutil
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from notula import impor
from notula.penyimpanan import JENIS_MOMEN, JENIS_RAPAT

FORMAT = "simak-paket"
VERSI_PAKET = 1  # paket dengan versi lebih tinggi ditolak: dibuat oleh Simak yang lebih baru
NAMA_RAPAT = "rapat.json"
BATAS_RAPAT_JSON = 4 * 1024 * 1024  # 2000 momen x 500 huruf sekitar 1,1 MB; sisanya ruang untuk kolom tambahan
BATAS_AUDIO = 2 * 1024 ** 3  # 2 GB, jauh di atas rapat sepuluh jam berformat Opus
BATAS_MOMEN = 2000
BATAS_TEKS_MOMEN = 500
BATAS_JUDUL = 120
BATAS_DETIK = 48 * 3600
TAHUN_MASUK_AKAL = (1990, 2100)  # HP dengan jam salah masih diterima; tanggal di luar ini hampir pasti rusak
NAMA_AUDIO_AMAN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


class PaketTidakValid(Exception):
    """Pesan dalam Bahasa Indonesia sederhana, langsung bisa ditampilkan ke pemakai."""


@dataclass
class MomenPaket:
    detik: float
    jenis: str
    teks: str = ""


@dataclass
class Paket:
    uid: str
    judul: str
    mulai: datetime  # waktu lokal komputer ini, tanpa zona
    durasi_detik: float | None
    jenis: str
    rahasia: bool
    audio_nama: str
    perangkat: str = ""
    momen: list[MomenPaket] = field(default_factory=list)


def _bersih(teks, batas):
    """Teks dari paket menjadi satu baris yang aman disimpan: karakter kontrol dibuang, pasangan surrogat yang
    rusak (misalnya emoji yang terpotong di HP) diganti tanda tanya, spasi dirapikan, lalu dipotong."""
    teks = str(teks).encode("utf-8", "replace").decode("utf-8")
    teks = re.sub(r"[\x00-\x1f\x7f]", " ", teks)
    return " ".join(teks.split())[:batas]


def _waktu_lokal(teks):
    try:
        waktu = datetime.fromisoformat(str(teks).strip())
        if waktu.tzinfo is not None:
            waktu = waktu.astimezone().replace(tzinfo=None)
    except (ValueError, OverflowError, OSError) as e:
        raise PaketTidakValid("Waktu mulai rapat di paket tidak bisa dibaca.") from e
    if not TAHUN_MASUK_AKAL[0] <= waktu.year <= TAHUN_MASUK_AKAL[1]:
        raise PaketTidakValid("Waktu mulai rapat di paket tidak masuk akal.")
    return waktu.replace(microsecond=0)


def _angka(nilai, nama, boleh_kosong=False):
    if nilai is None and boleh_kosong:
        return None
    if isinstance(nilai, bool) or not isinstance(nilai, (int, float)) or nilai != nilai or nilai < 0 or nilai > BATAS_DETIK:
        raise PaketTidakValid(f"Nilai {nama} di paket tidak masuk akal.")
    return float(nilai)


def _momen(daftar):
    if not isinstance(daftar, list) or len(daftar) > BATAS_MOMEN:
        raise PaketTidakValid("Daftar momen di paket terlalu panjang atau rusak.")
    hasil = []
    for m in daftar:
        if not isinstance(m, dict):
            raise PaketTidakValid("Ada momen di paket yang rusak.")
        jenis = m.get("jenis")
        if jenis not in JENIS_MOMEN:
            raise PaketTidakValid("Ada momen dengan jenis yang tidak dikenal.")
        teks = _bersih(m.get("teks") or "", BATAS_TEKS_MOMEN) if jenis == "catatan" else ""
        if jenis == "catatan" and not teks:
            continue  # catatan kosong dilewati, bukan kesalahan
        hasil.append(MomenPaket(_angka(m.get("detik"), "waktu momen"), jenis, teks))
    return hasil


def baca_paket(path):
    """Baca dan periksa paket tanpa mengekstrak apa pun. Melempar PaketTidakValid dengan pesan yang bisa ditampilkan."""
    path = Path(path)
    if not path.is_file():
        raise PaketTidakValid("Berkas paket tidak ditemukan.")
    try:
        with zipfile.ZipFile(path) as z:
            try:
                info = z.getinfo(NAMA_RAPAT)
            except KeyError as e:
                raise PaketTidakValid("Ini bukan paket Simak: rapat.json tidak ada.") from e
            if info.file_size > BATAS_RAPAT_JSON:
                raise PaketTidakValid("Isi paket terlalu besar untuk dibaca.")
            try:
                data = json.loads(z.read(info).decode("utf-8-sig"))
            except (ValueError, UnicodeDecodeError, RecursionError) as e:
                raise PaketTidakValid("rapat.json di paket rusak.") from e
            if not isinstance(data, dict) or data.get("format") != FORMAT:
                raise PaketTidakValid("Ini bukan paket Simak.")
            versi = data.get("versi")
            if isinstance(versi, bool) or not isinstance(versi, int) or versi < 1:
                raise PaketTidakValid("Versi paket tidak dikenal.")
            if versi > VERSI_PAKET:
                raise PaketTidakValid("Paket ini dibuat oleh Simak yang lebih baru. Perbarui Simak di laptop ini dulu.")
            audio = data.get("audio")
            nama = audio.get("berkas") if isinstance(audio, dict) else None
            if not isinstance(nama, str) or not NAMA_AUDIO_AMAN.fullmatch(nama) \
                    or Path(nama).suffix.lower() not in impor.JENIS_FILE:
                raise PaketTidakValid("Nama berkas suara di paket tidak aman atau tidak didukung.")
            try:
                z_audio = z.getinfo(nama)
            except KeyError as e:
                raise PaketTidakValid("Berkas suara yang disebut di paket tidak ada.") from e
            if z_audio.file_size <= 0:
                raise PaketTidakValid("Berkas suara di paket kosong.")
            if z_audio.file_size > BATAS_AUDIO:
                raise PaketTidakValid("Berkas suara di paket terlalu besar.")
    except zipfile.BadZipFile as e:
        raise PaketTidakValid("Berkas ini bukan paket Simak yang utuh.") from e

    judul = _bersih(data.get("judul") or "", BATAS_JUDUL) or "Rekaman dari HP"
    jenis = data.get("jenis") or ""
    if jenis not in JENIS_RAPAT:
        raise PaketTidakValid("Jenis rapat di paket tidak dikenal.")
    uid = str(data.get("uid") or "")
    if uid and not re.fullmatch(r"[A-Za-z0-9-]{8,64}", uid):
        raise PaketTidakValid("Id paket tidak valid.")
    return Paket(
        uid=uid, judul=judul, mulai=_waktu_lokal(data.get("mulai")),
        durasi_detik=_angka(data.get("durasi_detik"), "durasi", boleh_kosong=True),
        jenis=jenis, rahasia=data.get("rahasia") is True, audio_nama=nama,
        perangkat=_bersih(data.get("perangkat") or "", 60), momen=_momen(data.get("momen", [])),
    )


def salin_audio(path, paket, tujuan):
    """Salin berkas suara dari paket ke `tujuan` (folder sementara) sambil membatasi ukuran yang benar-benar terbaca."""
    tujuan = Path(tujuan)
    tujuan.mkdir(parents=True, exist_ok=True)
    hasil = tujuan / paket.audio_nama
    terbaca = 0
    with zipfile.ZipFile(path) as z, z.open(paket.audio_nama) as sumber, open(hasil, "wb") as keluar:
        while True:
            potongan = sumber.read(1024 * 1024)
            if not potongan:
                break
            terbaca += len(potongan)
            if terbaca > BATAS_AUDIO:
                keluar.close()
                hasil.unlink(missing_ok=True)
                raise PaketTidakValid("Berkas suara di paket terlalu besar.")
            keluar.write(potongan)
    return hasil


def hapus_sementara(folder):
    shutil.rmtree(folder, ignore_errors=True)
