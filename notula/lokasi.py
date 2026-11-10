"""Letak folder yang dipakai Simak.

Dari folder proyek (saat dikembangkan) semuanya di dalam folder itu. Dari versi terpasang, program ada di folder
pemasangan yang tidak boleh ditulisi, jadi data, model, dan konfigurasi pemakai ada di %LOCALAPPDATA%\Simak.
"""

import os
import shutil
import sys
from pathlib import Path

TERPASANG = bool(getattr(sys, "frozen", False))
if TERPASANG:
    PROGRAM = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    AKAR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Simak"
else:
    PROGRAM = AKAR = Path(__file__).resolve().parent.parent
DATA = AKAR / "data"
DATABASE = DATA / "notula.db"
REKAMAN = DATA / "rekaman"
MODEL = AKAR / "models"
KONFIGURASI = AKAR / "konfigurasi"

KEPALA_GLOSARIUM = """# Glosarium istilah Simak
# Boleh diedit sendiri. Satu istilah per baris, format:
#   Penulisan benar | arti (boleh dikosongkan) | salah dengar yang pernah muncul, dipisah koma
# Baris yang diawali tanda # diabaikan.
"""


def siapkan():
    """Pertama kali dibuka dari versi terpasang: salin template bawaan dan buat glosarium kosong."""
    for folder in (DATA, REKAMAN, MODEL, KONFIGURASI):
        folder.mkdir(parents=True, exist_ok=True)
    bawaan = PROGRAM / "konfigurasi" / "template"
    tujuan = KONFIGURASI / "template"
    if TERPASANG and bawaan.exists() and not tujuan.exists():
        shutil.copytree(bawaan, tujuan)
    glosarium = KONFIGURASI / "glosarium.txt"
    if not glosarium.exists():
        glosarium.write_text(KEPALA_GLOSARIUM, encoding="utf-8")
    if TERPASANG and sys.stderr is None:  # tanpa jendela konsol: catatan galat ke berkas
        sys.stderr = sys.stdout = open(AKAR / "catatan.log", "a", encoding="utf-8", buffering=1)
