# Spesifikasi PyInstaller untuk Simak. Dijalankan dari folder Notula lewat pemasang/bangun.ps1.
import os

from PyInstaller.utils.hooks import collect_all

AKAR = os.path.abspath(os.path.join(SPECPATH, ".."))

paket = []
biner = []
for nama in ("faster_whisper", "ctranslate2", "sherpa_onnx", "av", "webview"):
    d, b, h = collect_all(nama)
    paket += d
    biner += b

a = Analysis(
    [os.path.join(AKAR, "jalankan_simak.py")],
    pathex=[AKAR],
    binaries=biner,
    datas=paket + [(os.path.join(AKAR, "notula", "tampilan"), "notula/tampilan"), (os.path.join(AKAR, "konfigurasi", "template"), "konfigurasi/template"), (os.path.join(AKAR, "notula", "data"), "notula/data")],
    hiddenimports=["clr_loader", "pythonnet"],
    excludes=["PySide6", "pytest", "jiwer", "tkinter", "matplotlib", "IPython", "notebook"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Simak", console=False, icon=os.path.join(AKAR, "notula", "tampilan", "simak.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="Simak")
