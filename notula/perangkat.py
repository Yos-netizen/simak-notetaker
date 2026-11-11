"""Membaca perangkat (RAM, CPU, GPU, disk) dan memberi saran pengaturan yang cocok untuk laptop ini.

Hanya membaca. Tidak ada yang dikirim ke internet dan tidak ada pengaturan yang diubah di sini: saran
ditampilkan, pemakai yang memutuskan. Angka ambang di `buat_saran` adalah aturan praktis (belum diuji di
banyak laptop), karena itu setiap saran memuat alasannya dan kecepatan nyata dari catatan pemakaian lebih
diutamakan daripada tebakan dari spesifikasi.
"""

import json
import os
import platform
import re
import shutil
import subprocess
import sys

BATAS_WAKTU = 6  # detik untuk setiap perintah luar; lebih dari ini dianggap tidak tersedia
GB = 1024 ** 3
# Perkiraan kasar model terkuantisasi 4 bit di Ollama: sekitar 0,7 GB per miliar parameter, ditambah 1,5 GB untuk
# konteks 8192 token dan keperluan runtime.
GB_PER_MILIAR = 0.7
GB_TAMBAHAN = 1.5


def _ram_windows():
    import ctypes

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    m = MEMORYSTATUSEX()
    m.dwLength = ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        return None, None
    return m.ullTotalPhys / GB, m.ullAvailPhys / GB


def _ram_proc():
    nilai = {}
    with open("/proc/meminfo", encoding="ascii") as f:
        for baris in f:
            k, _, v = baris.partition(":")
            if k in ("MemTotal", "MemAvailable"):
                nilai[k] = int(v.split()[0]) * 1024 / GB
    return nilai.get("MemTotal"), nilai.get("MemAvailable")


def baca_ram():
    """(total_gb, tersedia_gb); (None, None) bila tidak terbaca."""
    try:
        return _ram_windows() if sys.platform == "win32" else _ram_proc()
    except (OSError, ValueError, AttributeError):
        return None, None


def _jalankan(perintah, jalankan=subprocess.run):
    try:
        h = jalankan(perintah, capture_output=True, text=True, timeout=BATAS_WAKTU, check=False,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return ""
    return h.stdout if h.returncode == 0 else ""


def baca_gpu(jalankan=subprocess.run):
    """Daftar GPU: [{'nama', 'vram_gb'}]. VRAM hanya diketahui untuk NVIDIA (nvidia-smi); lainnya None, karena
    angka VRAM dari Windows terpotong di 4 GB dan menyesatkan."""
    hasil = []
    if shutil.which("nvidia-smi"):
        for baris in _jalankan(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], jalankan).splitlines():
            nama, _, mb = baris.rpartition(",")
            if nama.strip() and mb.strip().isdigit():
                hasil.append({"nama": nama.strip(), "vram_gb": round(int(mb) / 1024, 1)})
    if hasil or sys.platform != "win32":
        return hasil
    teks = _jalankan(["powershell", "-NoProfile", "-Command",
                      "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name | ConvertTo-Json"], jalankan)
    try:
        nama = json.loads(teks) if teks.strip() else []
    except json.JSONDecodeError:
        nama = []
    for n in [nama] if isinstance(nama, str) else nama:
        if isinstance(n, str) and n.strip():
            hasil.append({"nama": n.strip(), "vram_gb": None})
    return hasil


def baca_perangkat(folder_data=".", gpu=baca_gpu):
    """Gambaran laptop ini. Semua bidang boleh None/kosong bila tidak terbaca; pemanggil harus siap dengan itu."""
    total, tersedia = baca_ram()
    try:
        bebas = shutil.disk_usage(folder_data).free / GB
    except OSError:
        bebas = None
    return {"sistem": f"{platform.system()} {platform.release()}".strip(), "cpu": platform.processor() or "",
            "cpu_logis": os.cpu_count() or None, "ram_gb": _bulat(total), "ram_tersedia_gb": _bulat(tersedia),
            "gpu": gpu(), "disk_bebas_gb": _bulat(bebas)}


def _bulat(x):
    return None if x is None else round(x, 1)


def ukuran_model(nama):
    """Miliar parameter dari nama model Ollama ('qwen3.5:4b' -> 4.0, 'x:270m' -> 0.27); None bila tidak ada di nama."""
    m = re.search(r"[:\-_](\d+(?:\.\d+)?)([bm])\b", (nama or "").lower())
    if not m:
        return None
    n = float(m.group(1))
    return n if m.group(2) == "b" else n / 1000


def butuh_gb(miliar):
    return miliar * GB_PER_MILIAR + GB_TAMBAHAN


def buat_saran(spek, model_ai, kecepatan_lokal=None, atur=None):
    """Daftar saran: [{'kode', 'tingkat' ('info'|'saran'|'peringatan'), 'judul', 'isi', 'atur' (opsional)}].
    `kecepatan_lokal`: token per detik nyata dari catatan pemakaian, atau None bila belum ada data cukup."""
    atur = atur or {}
    saran = []
    ram, inti = spek.get("ram_gb"), spek.get("cpu_logis")
    vram = max((g["vram_gb"] for g in spek.get("gpu", []) if g.get("vram_gb")), default=None)

    def tambah(kode, tingkat, judul, isi, **lebih):
        saran.append({"kode": kode, "tingkat": tingkat, "judul": judul, "isi": isi, **lebih})

    if ram is not None and ram < 8:
        tambah("ram_kecil", "peringatan", f"RAM hanya {ram:g} GB",
               "Model AI dan Whisper bersaing memakai memori. Tutup aplikasi lain saat memproses rapat, dan pakai model AI "
               "kecil (sekitar 1 sampai 2 miliar parameter). Untuk rapat tidak rahasia, layanan awan lebih ringan bagi laptop.")
    miliar = ukuran_model(model_ai)
    if miliar and ram:
        perlu = butuh_gb(miliar)
        if vram is not None and perlu <= vram:
            tambah("model_di_gpu", "info", "Model AI muat di GPU", f"{model_ai} butuh sekitar {perlu:.1f} GB, GPU punya {vram:g} GB.")
        elif perlu > ram * 0.6:
            tambah("model_berat", "peringatan", f"Model {model_ai} berat untuk RAM {ram:g} GB",
                   f"Perkiraan kebutuhannya {perlu:.1f} GB, lebih dari 60% RAM. Windows bisa melambat atau model dimuat bolak-balik. "
                   "Pilih model dengan parameter lebih sedikit di Pengaturan, bagian AI.")
    if kecepatan_lokal is not None:
        menit = 700 / kecepatan_lokal / 60  # satu ringkasan biasanya sekitar 700 token keluaran
        if kecepatan_lokal < 4:
            tambah("ai_lambat", "peringatan", f"AI laptop lambat: {kecepatan_lokal:g} token per detik",
                   f"Satu ringkasan butuh sekitar {menit:.0f} menit. Coba model lebih kecil, atau layanan awan untuk rapat yang tidak rahasia.")
        elif kecepatan_lokal >= 15:
            tambah("ai_cepat", "info", f"AI laptop cepat: {kecepatan_lokal:g} token per detik",
                   "Tidak perlu layanan awan untuk kecepatan. Awan hanya berguna bila ingin kualitas lebih tinggi.")
    elif miliar:
        tambah("belum_diukur", "info", "Kecepatan AI belum terukur", "Setelah tiga ringkasan, Simak menampilkan kecepatan nyata di laptop ini.")
    if not atur.get("mode_cepat") and ((inti is not None and inti <= 4) or (ram is not None and ram < 12)):
        tambah("mode_cepat", "saran", "Aktifkan mode cepat untuk transkrip",
               "CPU atau RAM laptop ini terbatas. Mode cepat sekitar 30% lebih cepat dengan sekitar satu kata lebih banyak salah per seratus kata.",
               atur={"mode_cepat": True})
    disk = spek.get("disk_bebas_gb")
    if disk is not None and disk < 10:
        tambah("disk_sempit", "peringatan", f"Sisa disk {disk:g} GB", "Satu jam rekaman memakai sekitar 1,4 GB. Bersihkan audio rapat lama di bagian Penyimpanan.")
    if not spek.get("gpu"):
        tambah("tanpa_gpu", "info", "GPU tidak terdeteksi", "AI dan transkrip berjalan di CPU. Itu normal untuk laptop kantor; hanya lebih lambat.")
    return saran
