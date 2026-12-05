"""Titik simpan transkrip: potongan hasil yang sudah jadi disimpan di folder rapat.

Tujuannya satu: bila transkrip terhenti di tengah jalan (aplikasi ditutup, listrik mati, layanan awan
putus), pekerjaan berikutnya melanjutkan dari bagian yang sudah selesai, bukan mengulang dari awal.

Aturan:
- Titik simpan hanya membantu melanjutkan. Hasil resmi tetap disimpan lewat `simpan_segmen` di akhir,
  dan berkas ini dihapus begitu transkrip selesai (jadi "Transkrip ulang" selalu mulai dari nol).
- Berkas dipakai lagi hanya bila identitas mesin (model, bahasa, layanan, ukuran potongan) sama,
  audio belum berubah (ukuran dan waktu ubah sama), dan umurnya kurang dari satu hari.
- Gagal menulis (disk penuh, berkas terkunci) tidak boleh menggagalkan transkrip: titik simpan dilewati.
- Isinya teks transkrip, jadi berkas ini tinggal di folder rapat seperti rekamannya dan ikut terhapus bersama rapat.
"""

import json
import os
import threading
import time
from pathlib import Path

from notula.penyimpanan import Segmen

NAMA_BERKAS = "titik-simpan.json"
VERSI = 1
UMUR_MAKS = 24 * 3600  # detik


def sidik_audio(path):
    """Ciri berkas audio: berubah bila rekaman diperbaiki atau diganti. None bila berkas tidak ada."""
    try:
        st = Path(path).stat()
    except OSError:
        return None
    return f"{st.st_size}:{st.st_mtime_ns}"


class TitikSimpan:
    def __init__(self, folder, identitas, sekarang=time.time):
        self.path = Path(folder) / NAMA_BERKAS
        self.identitas = identitas
        self._sekarang = sekarang
        self._kunci = threading.RLock()
        self._data = self._muat()

    def _baru(self):
        return {"versi": VERSI, "identitas": self.identitas, "dibuat": self._sekarang(), "jalur": {}}

    def _muat(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return self._baru()
        sah = (
            isinstance(data, dict)
            and data.get("versi") == VERSI
            and data.get("identitas") == self.identitas
            and isinstance(data.get("jalur"), dict)
            and isinstance(data.get("dibuat"), (int, float))
            and 0 <= self._sekarang() - data["dibuat"] < UMUR_MAKS
        )
        return data if sah else self._baru()

    def _tulis(self):
        sementara = self.path.with_name(self.path.name + ".tmp")
        try:
            sementara.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")
            os.replace(sementara, self.path)
        except OSError:
            try:
                sementara.unlink()
            except OSError:
                pass

    def _jalur(self, sumber, path):
        """Catatan satu jalur. Dibuang bila audionya sudah berbeda dari saat disimpan."""
        sidik = sidik_audio(path)
        catatan = self._data["jalur"].get(sumber)
        bentuk_sah = isinstance(catatan, dict) and isinstance(catatan.get("potongan"), dict)
        if not bentuk_sah or catatan.get("sidik") != sidik or sidik is None:
            catatan = {"sidik": sidik, "selesai": None, "potongan": {}}
            self._data["jalur"][sumber] = catatan
        return catatan

    @staticmethod
    def _ke_daftar(segmen):
        return [[s.mulai, s.selesai, s.teks] for s in segmen]

    @staticmethod
    def _dari_daftar(daftar, sumber, pembicara):
        return [Segmen(float(m), float(a), sumber, pembicara, str(t)) for m, a, t in daftar]

    def _aman(self, daftar, sumber, pembicara):
        """Berkas yang diubah atau rusak dianggap tidak ada: pekerjaannya diulang, bukan galat."""
        if daftar is None:
            return None
        try:
            return self._dari_daftar(daftar, sumber, pembicara)
        except (TypeError, ValueError):
            return None

    def ambil_jalur(self, sumber, path, pembicara):
        """Hasil satu jalur yang sudah selesai, atau None."""
        with self._kunci:
            daftar = self._jalur(sumber, path)["selesai"]
        return self._aman(daftar, sumber, pembicara)

    def simpan_jalur(self, sumber, path, segmen):
        with self._kunci:
            catatan = self._jalur(sumber, path)
            catatan["selesai"] = self._ke_daftar(segmen)
            catatan["potongan"] = {}  # hasil jalur utuh sudah ada, rincian potongan tidak diperlukan lagi
            self._tulis()

    def ambil_potongan(self, sumber, path, nomor, pembicara):
        """Hasil satu potongan (waktu sudah dihitung dari awal jalur), atau None."""
        with self._kunci:
            potongan = self._jalur(sumber, path)["potongan"]
            daftar = potongan.get(str(nomor)) if isinstance(potongan, dict) else None
        return self._aman(daftar, sumber, pembicara)

    def simpan_potongan(self, sumber, path, nomor, segmen):
        with self._kunci:
            self._jalur(sumber, path)["potongan"][str(nomor)] = self._ke_daftar(segmen)
            self._tulis()

    def bersihkan(self):
        with self._kunci:
            self._data = self._baru()
            for p in (self.path, self.path.with_name(self.path.name + ".tmp")):
                try:
                    p.unlink()
                except OSError:
                    pass
