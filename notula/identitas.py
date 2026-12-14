"""Identitas Simak di Windows (AppUserModelID), supaya notifikasi dan taskbar tertulis atas nama Simak.

Windows menentukan nama dan ikon sebuah notifikasi dari identitas aplikasi pengirimnya. Sebelumnya Simak mengirim
notifikasi lewat PowerShell dengan identitas PowerShell, sehingga tampil sebagai "Windows PowerShell". Di sini Simak
memakai identitasnya sendiri:

- `siapkan()` dipanggil sekali saat aplikasi mulai: memberi tahu Windows identitas proses ini, dan menulis nama serta
  ikon ke registri pengguna (HKCU, tanpa hak administrator).
- Pemasang membuat pintasan Start Menu dengan identitas yang sama dan menghapus kunci registrinya saat Simak dihapus.

- `pasang_ikon_jendela()` memasang ikon Simak langsung ke jendela yang sedang berjalan (WM_SETICON), supaya tombol di
  taskbar, Alt+Tab, dan pojok jendela memakai ikon yang sama dengan pintasan, walau Simak dijalankan dari Python
  (ikon bawaannya ikon Python) atau berkas .exe lama masih membawa ikon lama.

Semuanya hanya tambahan: kegagalan apa pun diam-diam menghasilkan False dan tidak pernah menghentikan aplikasi.
"""

import ctypes
import sys
from pathlib import Path

from notula import lokasi

AUMID = "YSB.OAA.Simak"  # harus sama dengan #define Aumid di pemasang\Simak.iss (dijaga tests/test_identitas.py)
NAMA_TAMPIL = "Simak"
LATAR_IKON = "FF0F4C5C"  # ARGB: teal logo, dipakai Windows di belakang ikon bila perlu
CABANG = r"Software\Classes\AppUserModelId"


def berkas_ikon():
    return lokasi.PROGRAM / "notula" / "tampilan" / "simak-notifikasi.png"


def berkas_ikon_aplikasi():
    """Ikon .ico sembilan ukuran (16 sampai 256 px) yang sama dengan ikon pada Simak.exe dan pintasan."""
    return lokasi.PROGRAM / "notula" / "tampilan" / "simak.ico"


def _winreg(winreg):
    if winreg is not None:
        return winreg
    if sys.platform != "win32":
        return None
    import winreg as asli

    return asli


def daftarkan(aumid=AUMID, ikon=None, winreg=None):
    """Tulis nama tampilan dan ikon ke HKCU\\Software\\Classes\\AppUserModelId\\<aumid>. True bila berhasil."""
    reg = _winreg(winreg)
    if reg is None:
        return False
    ikon = Path(ikon) if ikon else berkas_ikon()
    try:
        with reg.CreateKeyEx(reg.HKEY_CURRENT_USER, f"{CABANG}\\{aumid}", 0, reg.KEY_SET_VALUE) as kunci:
            reg.SetValueEx(kunci, "DisplayName", 0, reg.REG_SZ, NAMA_TAMPIL)
            reg.SetValueEx(kunci, "IconUri", 0, reg.REG_SZ, str(ikon))
            reg.SetValueEx(kunci, "IconBackgroundColor", 0, reg.REG_SZ, LATAR_IKON)
    except OSError:
        return False
    return True


def hapus(aumid=AUMID, winreg=None):
    """Buang kunci identitas (dipakai tes dan pembersihan). True bila kunci sudah tidak ada."""
    reg = _winreg(winreg)
    if reg is None:
        return False
    try:
        reg.DeleteKey(reg.HKEY_CURRENT_USER, f"{CABANG}\\{aumid}")
    except FileNotFoundError:
        pass
    except OSError:
        return False
    return True


def setel_proses(aumid=AUMID, shell32=None):
    """Beri tahu Windows identitas proses ini, supaya jendela dan notifikasi Simak dikelompokkan sebagai satu aplikasi."""
    if shell32 is None:
        if sys.platform != "win32":
            return False
        shell32 = ctypes.windll.shell32
        shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [ctypes.c_wchar_p]
        shell32.SetCurrentProcessExplicitAppUserModelID.restype = ctypes.c_long
    try:
        return shell32.SetCurrentProcessExplicitAppUserModelID(aumid) == 0
    except (OSError, AttributeError):
        return False


WM_SETICON, ICON_KECIL, ICON_BESAR = 0x0080, 0, 1
IMAGE_ICON, LR_LOADFROMFILE = 1, 0x0010
SM_CXICON, SM_CYICON, SM_CXSMICON, SM_CYSMICON = 11, 12, 49, 50


def _user32_asli():
    if sys.platform != "win32":
        return None
    from ctypes import c_int, c_uint, c_void_p, c_wchar_p

    u = ctypes.windll.user32
    u.FindWindowW.argtypes, u.FindWindowW.restype = [c_wchar_p, c_wchar_p], c_void_p
    u.LoadImageW.argtypes, u.LoadImageW.restype = [c_void_p, c_wchar_p, c_uint, c_int, c_int, c_uint], c_void_p
    u.SendMessageW.argtypes, u.SendMessageW.restype = [c_void_p, c_uint, c_void_p, c_void_p], c_void_p
    u.GetSystemMetrics.argtypes, u.GetSystemMetrics.restype = [c_int], c_int
    return u


def pasang_ikon_jendela(judul, ikon=None, user32=None):
    """Pasang ikon Simak ke jendela berjudul `judul` milik proses ini. True bila setidaknya satu ukuran terpasang.

    Ukuran besar (taskbar, Alt+Tab) dan kecil (pojok judul) dimuat dari simak.ico sesuai pengaturan layar Windows."""
    u = user32 if user32 is not None else _user32_asli()
    if u is None:
        return False
    try:
        hwnd = u.FindWindowW(None, judul)
        if not hwnd:
            return False
        berkas = str(ikon or berkas_ikon_aplikasi())
        terpasang = False
        for (lebar, tinggi), jenis in (((SM_CXICON, SM_CYICON), ICON_BESAR), ((SM_CXSMICON, SM_CYSMICON), ICON_KECIL)):
            pegangan = u.LoadImageW(None, berkas, IMAGE_ICON, u.GetSystemMetrics(lebar), u.GetSystemMetrics(tinggi),
                                    LR_LOADFROMFILE)
            if pegangan:
                u.SendMessageW(hwnd, WM_SETICON, jenis, pegangan)
                terpasang = True
        return terpasang
    except (OSError, AttributeError):
        return False


def siapkan():
    """Dipanggil sekali saat Simak mulai. Tidak pernah melempar galat."""
    return {"proses": setel_proses(), "registri": daftarkan()}
