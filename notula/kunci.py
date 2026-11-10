"""Kunci API disimpan di Windows Credential Manager (terenkripsi atas akun Windows pemakai).

Tanpa paket tambahan: memanggil advapi32 lewat ctypes. Kunci tidak pernah ditulis ke file, ke pengaturan,
ke variabel lingkungan, atau ke log. Tampilan hanya bisa menulis kunci dan bertanya "ada atau tidak";
hanya `penyedia.py` yang membaca isinya, saat kunci dipakai.
"""

import ctypes
import re
from ctypes import wintypes

AWALAN = "Simak:"
CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2
ERROR_NOT_FOUND = 1168

# Bentuk kunci yang dikenal; dipakai membersihkan teks sebelum masuk log atau pesan galat
POLA_KUNCI = re.compile(r"AIza[0-9A-Za-z_\-]{20,}|sk-ant-[0-9A-Za-z_\-]{20,}|sk-or-[0-9A-Za-z_\-]{20,}|gsk_[0-9A-Za-z]{20,}|sk-[0-9A-Za-z]{20,}")


def bersihkan(teks, *rahasia):
    """Ganti kunci (yang diberikan atau yang berbentuk kunci) dengan *** supaya aman dicatat."""
    teks = str(teks)
    for r in rahasia:
        if r:
            teks = teks.replace(r, "***")
    return POLA_KUNCI.sub("***", teks)


class _CREDENTIAL(ctypes.Structure):
    _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
                ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]


class GudangWindows:
    def __init__(self):
        self._api = ctypes.WinDLL("advapi32", use_last_error=True)
        self._api.CredWriteW.argtypes = [ctypes.POINTER(_CREDENTIAL), wintypes.DWORD]
        self._api.CredWriteW.restype = wintypes.BOOL
        self._api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                        ctypes.POINTER(ctypes.POINTER(_CREDENTIAL))]
        self._api.CredReadW.restype = wintypes.BOOL
        self._api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._api.CredDeleteW.restype = wintypes.BOOL
        self._api.CredFree.argtypes = [ctypes.c_void_p]

    def simpan(self, nama, nilai):
        data = nilai.encode("utf-8")
        penyangga = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        cred = _CREDENTIAL()
        cred.Type = CRED_TYPE_GENERIC
        cred.TargetName = AWALAN + nama
        cred.CredentialBlobSize = len(data)
        cred.CredentialBlob = ctypes.cast(penyangga, ctypes.POINTER(ctypes.c_ubyte))
        cred.Persist = CRED_PERSIST_LOCAL_MACHINE
        cred.UserName = "Simak"
        if not self._api.CredWriteW(ctypes.byref(cred), 0):
            raise OSError(f"Credential Manager menolak menyimpan (kode {ctypes.get_last_error()})")

    def baca(self, nama):
        penunjuk = ctypes.POINTER(_CREDENTIAL)()
        if not self._api.CredReadW(AWALAN + nama, CRED_TYPE_GENERIC, 0, ctypes.byref(penunjuk)):
            galat = ctypes.get_last_error()
            if galat == ERROR_NOT_FOUND:
                return None
            raise OSError(f"Credential Manager gagal membaca (kode {galat})")
        try:
            isi = penunjuk.contents
            return ctypes.string_at(isi.CredentialBlob, isi.CredentialBlobSize).decode("utf-8")
        finally:
            self._api.CredFree(penunjuk)

    def hapus(self, nama):
        if not self._api.CredDeleteW(AWALAN + nama, CRED_TYPE_GENERIC, 0):
            galat = ctypes.get_last_error()
            if galat != ERROR_NOT_FOUND:
                raise OSError(f"Credential Manager gagal menghapus (kode {galat})")


class GudangMemori:
    """Pengganti untuk tes: kunci hanya di memori."""

    def __init__(self):
        self.isi = {}

    def simpan(self, nama, nilai):
        self.isi[nama] = nilai

    def baca(self, nama):
        return self.isi.get(nama)

    def hapus(self, nama):
        self.isi.pop(nama, None)


gudang = None  # dibuat saat pertama dipakai; tes menggantinya dengan GudangMemori


def _gudang():
    global gudang
    if gudang is None:
        gudang = GudangWindows()
    return gudang


def simpan(nama, nilai):
    _gudang().simpan(nama, nilai)


def baca(nama):
    return _gudang().baca(nama)


def ada(nama):
    return bool(_gudang().baca(nama))


def hapus(nama):
    _gudang().hapus(nama)
