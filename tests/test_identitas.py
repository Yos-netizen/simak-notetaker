"""Notifikasi atas nama Simak: identitas, pendaftaran registri, pemasang, dan isi pemberitahuan yang aman."""

import base64
import re
import sys
from datetime import datetime
from pathlib import Path

import pytest

from notula import identitas, jembatan as modul_jembatan
from notula.jembatan import ISI_RAHASIA, Jembatan, beri_tahu_windows
from notula.penyimpanan import Penyimpanan

AKAR = Path(__file__).resolve().parent.parent
ISS = (AKAR / "pemasang" / "Simak.iss").read_text(encoding="utf-8-sig")
SKRIP = modul_jembatan.SKRIP_PEMBERITAHUAN
AUMID_POWERSHELL = "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}"


class RegPalsu:
    """Pengganti winreg: mencatat tulisan, tanpa menyentuh registri sungguhan."""

    HKEY_CURRENT_USER, KEY_SET_VALUE, REG_SZ = "HKCU", 2, 1

    def __init__(self, gagal=False):
        self.nilai, self.dihapus, self.gagal = {}, [], gagal

    def CreateKeyEx(self, akar, jalur, _, akses):
        if self.gagal:
            raise PermissionError("ditolak")
        self.jalur = (akar, jalur)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def SetValueEx(self, kunci, nama, _, jenis, data):
        self.nilai[nama] = (jenis, data)

    def DeleteKey(self, akar, jalur):
        if self.gagal:
            raise FileNotFoundError(jalur)
        self.dihapus.append((akar, jalur))


def test_identitas_sama_di_kode_dan_pemasang_dan_bukan_milik_powershell():
    assert re.search(rf'^#define Aumid "{re.escape(identitas.AUMID)}"$', ISS, flags=re.M)
    assert identitas.AUMID == "YSB.OAA.Simak" and "powershell" not in identitas.AUMID.lower()
    assert AUMID_POWERSHELL not in SKRIP and "powershell.exe" not in SKRIP, "jangan lagi memakai identitas PowerShell"


def test_pemasang_memberi_identitas_ke_kedua_pintasan_dan_membersihkan_registri():
    pintasan = [b for b in re.findall(r"^Name: \"\{auto(?:programs|desktop)\}\\Simak\".*$", ISS, flags=re.M)]
    assert len(pintasan) == 2 and all('AppUserModelID: "{#Aumid}"' in b for b in pintasan)
    assert re.search(r'^Root: HKCU; Subkey: "Software\\Classes\\AppUserModelId\\\{#Aumid\}".*Flags: uninsdeletekey', ISS, flags=re.M)
    assert re.search(r"^PrivilegesRequired=lowest", ISS, flags=re.M), "HKCU cukup, tanpa administrator"


def test_daftarkan_menulis_nama_ikon_dan_latar_ke_registri_pengguna():
    reg = RegPalsu()
    assert identitas.daftarkan(ikon="C:/Simak/simak-notifikasi.png", winreg=reg) is True
    assert reg.jalur == ("HKCU", r"Software\Classes\AppUserModelId\YSB.OAA.Simak")
    assert reg.nilai["DisplayName"] == (1, "Simak")
    assert reg.nilai["IconUri"][1].replace("\\", "/") == "C:/Simak/simak-notifikasi.png"
    assert re.fullmatch(r"[0-9A-F]{8}", reg.nilai["IconBackgroundColor"][1])


def test_daftarkan_dan_setel_proses_tidak_pernah_melempar_galat():
    assert identitas.daftarkan(winreg=RegPalsu(gagal=True)) is False

    class Shell32Rusak:
        def SetCurrentProcessExplicitAppUserModelID(self, _):
            raise OSError("tidak ada")

    class Shell32:
        def __init__(self, hasil):
            self.hasil, self.diterima = hasil, None

        def SetCurrentProcessExplicitAppUserModelID(self, nama):
            self.diterima = nama
            return self.hasil

    assert identitas.setel_proses(shell32=Shell32Rusak()) is False
    ok = Shell32(0)
    assert identitas.setel_proses(shell32=ok) is True and ok.diterima == "YSB.OAA.Simak"
    assert identitas.setel_proses(shell32=Shell32(-2147024809)) is False, "HRESULT bukan nol berarti gagal"
    assert identitas.hapus(winreg=RegPalsu(gagal=True)) is True, "kunci yang memang tidak ada dianggap beres"


@pytest.mark.skipif(sys.platform == "win32", reason="khusus mesin selain Windows")
def test_di_luar_windows_semuanya_false_tanpa_galat():
    assert identitas.siapkan() == {"proses": False, "registri": False}


@pytest.mark.skipif(sys.platform != "win32", reason="registri dan shell32 nyata hanya ada di Windows")
def test_windows_registri_dan_identitas_proses_nyata():
    import ctypes
    import winreg

    uji = "YSB.OAA.Simak.UjiOtomatis"  # bukan identitas asli, supaya pendaftaran pemakai tidak tertimpa
    try:
        assert identitas.daftarkan(aumid=uji, ikon=AKAR / "notula" / "tampilan" / "simak-notifikasi.png") is True
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{uji}") as k:
            assert winreg.QueryValueEx(k, "DisplayName")[0] == "Simak"
            assert Path(winreg.QueryValueEx(k, "IconUri")[0]).exists()
    finally:
        assert identitas.hapus(aumid=uji) is True
    with pytest.raises(FileNotFoundError):
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{uji}")
    assert identitas.setel_proses(aumid=uji) is True
    ptr = ctypes.c_wchar_p()
    assert ctypes.windll.shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(ptr)) == 0 and ptr.value == uji


def test_ikon_notifikasi_ada_dan_sama_dengan_hasil_pembuat():
    png = (AKAR / "notula" / "tampilan" / "simak-notifikasi.png").read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and int.from_bytes(png[16:20], "big") == 256 == int.from_bytes(png[20:24], "big")
    assert identitas.berkas_ikon().name == "simak-notifikasi.png"


class PopenPalsu:
    def __init__(self):
        self.panggilan = []

    def __call__(self, perintah, **kw):
        self.panggilan.append((perintah, kw))


def test_pemberitahuan_atas_nama_simak_dan_teks_hanya_lewat_lingkungan():
    """Judul rapat tidak boleh ikut ke baris perintah: spasi, kutip, dan $(...) tidak boleh memotong atau dijalankan."""
    popen = PopenPalsu()
    judul = 'Rapat "Q4" $(Start-Process calc); `x`'
    beri_tahu_windows("Ringkasan siap", judul, popen=popen)
    (perintah, kw), = popen.panggilan
    assert perintah[0] == "powershell" and "-EncodedCommand" in perintah and "-Command" not in perintah
    assert all(judul not in bagian and "Start-Process" not in bagian for bagian in perintah)
    kode = perintah[perintah.index("-EncodedCommand") + 1]
    assert base64.b64decode(kode).decode("utf-16-le") == SKRIP
    assert kw["env"]["SIMAK_JUDUL"] == "Ringkasan siap" and kw["env"]["SIMAK_ISI"] == judul
    assert kw["env"]["SIMAK_AUMID"] == "YSB.OAA.Simak"
    assert "$env:SIMAK_AUMID" in SKRIP and "$Judul" not in SKRIP


def test_pemberitahuan_gagal_dikirim_tidak_menghentikan_proses():
    def rusak(*a, **kw):
        raise OSError("powershell tidak ada")

    beri_tahu_windows("Ringkasan siap", "Rapat", popen=rusak)  # tidak melempar


@pytest.fixture
def jembatan_tiruan(tmp_path):
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    simpan = Penyimpanan(db, folder)
    biasa = simpan.buat_rapat("Rapat Biasa", datetime(2026, 12, 1, 9, 0))
    rahasia = simpan.buat_rapat("Pembahasan Donatur Utama", datetime(2026, 12, 1, 10, 0))
    simpan.atur_rahasia(rahasia.id, True)
    for r in (biasa, rahasia):
        simpan.selesaikan_rekaman(r.id, 30.0)
        simpan.antre(r.id, "ringkas")
        simpan.perbarui_antrean(r.id, status="selesai", langkah="selesai")
    simpan.tutup()
    pesan = []
    j = Jembatan(db, folder, beri_tahu=lambda judul, isi: pesan.append((judul, isi)))
    j.biasa, j.rahasia, j.pesan = biasa.id, rahasia.id, pesan
    return j


def test_judul_rapat_rahasia_tidak_muncul_di_notifikasi(jembatan_tiruan):
    j = jembatan_tiruan
    j._saat_antrean_berubah(j.biasa)
    j._saat_antrean_berubah(j.rahasia)
    assert j.pesan == [("Ringkasan siap", "Rapat Biasa"), ("Ringkasan siap", ISI_RAHASIA)]
    assert "Donatur" not in " ".join(sum(j.pesan, ()))


def test_uji_notifikasi_mengirim_satu_pemberitahuan_contoh(jembatan_tiruan):
    j = jembatan_tiruan
    h = j.uji_notifikasi()
    assert h["ok"] and "Jangan ganggu" in h["pesan"]
    assert j.pesan == [("Notifikasi Simak berfungsi", "Beginilah Simak memberi tahu saat ringkasan selesai.")]


def test_aplikasi_memanggil_siapkan_identitas_dan_tampilan_punya_tombol_uji():
    mulai = (AKAR / "jalankan_simak.py").read_text(encoding="utf-8")
    assert "identitas.siapkan()" in mulai and mulai.index("--cek-paket") < mulai.index("identitas.siapkan()")
    js = (AKAR / "notula" / "tampilan" / "aplikasi.js").read_text(encoding="utf-8")
    assert 'data-aksi="ujiNotifikasi"' in js and "api.uji_notifikasi()" in js


class User32Palsu:
    """Pengganti user32: mencatat ukuran yang dimuat dan pesan yang dikirim ke jendela."""

    def __init__(self, jendela=1234, gagal_muat=False):
        self.jendela, self.gagal_muat = jendela, gagal_muat
        self.dimuat, self.pesan = [], []

    def FindWindowW(self, kelas, judul):
        self.judul = judul
        return self.jendela

    def GetSystemMetrics(self, indeks):
        return {identitas.SM_CXICON: 48, identitas.SM_CYICON: 48, identitas.SM_CXSMICON: 24, identitas.SM_CYSMICON: 24}[indeks]

    def LoadImageW(self, instans, berkas, jenis, lebar, tinggi, bendera):
        if self.gagal_muat:
            return 0
        self.dimuat.append((berkas, jenis, lebar, tinggi, bendera))
        return 1000 + lebar

    def SendMessageW(self, hwnd, pesan, wparam, lparam):
        self.pesan.append((hwnd, pesan, wparam, lparam))


def test_ikon_jendela_besar_dan_kecil_dipasang_dari_ico_aplikasi():
    u = User32Palsu()
    assert identitas.pasang_ikon_jendela("Simak", user32=u) is True
    assert u.judul == "Simak"
    assert [(d[2], d[3]) for d in u.dimuat] == [(48, 48), (24, 24)]
    assert all(d[0].endswith("simak.ico") and d[1] == identitas.IMAGE_ICON and d[4] == identitas.LR_LOADFROMFILE for d in u.dimuat)
    assert u.pesan == [(1234, 0x0080, identitas.ICON_BESAR, 1048), (1234, 0x0080, identitas.ICON_KECIL, 1024)]
    assert identitas.berkas_ikon_aplikasi().exists()


def test_ikon_jendela_false_bila_jendela_belum_ada_atau_ikon_gagal_dimuat():
    assert identitas.pasang_ikon_jendela("Simak", user32=User32Palsu(jendela=0)) is False
    gagal = User32Palsu(gagal_muat=True)
    assert identitas.pasang_ikon_jendela("Simak", user32=gagal) is False and gagal.pesan == []

    class Rusak(User32Palsu):
        def FindWindowW(self, kelas, judul):
            raise OSError("user32 tidak tersedia")

    assert identitas.pasang_ikon_jendela("Simak", user32=Rusak()) is False


@pytest.mark.skipif(sys.platform == "win32", reason="khusus mesin selain Windows")
def test_ikon_jendela_false_di_luar_windows():
    assert identitas.pasang_ikon_jendela("Simak") is False


def test_aplikasi_memasang_ikon_ke_jendela_utama_dan_mini_dan_pemasang_menyegarkan_ikon():
    mulai = (AKAR / "jalankan_simak.py").read_text(encoding="utf-8")
    assert "pasang_ikon(jendela, NAMA_APLIKASI)" in mulai and 'pasang_ikon(mini, f"{NAMA_APLIKASI} mini")' in mulai
    assert "events.shown += pasang" in mulai and "events.loaded += pasang" in mulai
    assert re.search(r"^ChangesAssociations=yes$", ISS, flags=re.M)
