# Spesifikasi PyInstaller untuk Simak. Dijalankan dari folder Notula lewat pemasang/bangun.ps1.
import importlib.util
import os

from PyInstaller.utils.hooks import collect_all

AKAR = os.path.abspath(os.path.join(SPECPATH, ".."))

# Mesin cepat (OpenVINO) ikut dibungkus bila paketnya ada di lingkungan pembangun. Pemasang membaginya menjadi komponen
# pilihan (lihat Simak.iss). SIMAK_TANPA_OPENVINO=1 membangun edisi ringkas tanpa paket itu, misalnya untuk build otomatis di GitHub.
OPENVINO = ("openvino", "openvino_genai", "openvino_tokenizers")
ada_openvino = os.environ.get("SIMAK_TANPA_OPENVINO") != "1" and all(importlib.util.find_spec(n) for n in OPENVINO)

paket = []
biner = []
for nama in ("faster_whisper", "ctranslate2", "sherpa_onnx", "av", "webview") + (OPENVINO if ada_openvino else ()):
    d, b, h = collect_all(nama)
    paket += d
    biner += b

a = Analysis(
    [os.path.join(AKAR, "jalankan_simak.py")],
    pathex=[AKAR],
    binaries=biner,
    datas=paket + [(os.path.join(AKAR, "notula", "tampilan"), "notula/tampilan"), (os.path.join(AKAR, "konfigurasi", "template"), "konfigurasi/template"), (os.path.join(AKAR, "notula", "data"), "notula/data")],
    hiddenimports=["clr_loader", "pythonnet"],
    excludes=["PySide6", "pytest", "jiwer", "tkinter", "matplotlib", "IPython", "notebook"] + ([] if ada_openvino else list(OPENVINO)),
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Simak", console=False, icon=os.path.join(AKAR, "notula", "tampilan", "simak.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="Simak")
