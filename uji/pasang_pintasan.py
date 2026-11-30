"""Buat ikon Simak dan pintasan di Desktop serta menu Start, supaya Simak dibuka dengan klik dua kali.

    .venv\\Scripts\\python.exe uji\\pasang_pintasan.py           (pasang)
    .venv\\Scripts\\python.exe uji\\pasang_pintasan.py --hapus   (buang kedua pintasan)

Ikon memakai notula/tampilan/simak.ico yang sudah ada (dibuat oleh pemasang/buat_ikon.py); skrip ini tidak
menggambar atau menimpa ikon. Pintasan menjalankan pythonw.exe, jadi tidak ada jendela Terminal yang ikut terbuka.
"""

import os
import subprocess
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
IKON = AKAR / "notula" / "tampilan" / "simak.ico"


def tempat_pintasan():
    desktop = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
                             capture_output=True, text=True, check=True).stdout.strip()
    start = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    return [Path(desktop) / "Simak.lnk", start / "Simak.lnk"]


SKRIP_PINTASAN = """
param($Lnk, $Target, $Argumen, $Folder, $Ikon)
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($Lnk)
$s.TargetPath = $Target
$s.Arguments = $Argumen
$s.WorkingDirectory = $Folder
$s.IconLocation = $Ikon
$s.Description = 'Simak: pencatat rapat'
$s.Save()
"""


def pasang():
    ikon = IKON
    if not ikon.exists():
        raise SystemExit(f"Ikon tidak ada: {ikon}. Jalankan pemasang\\buat_ikon.py lebih dulu.")
    pythonw = AKAR / ".venv" / "Scripts" / "pythonw.exe"
    for lnk in tempat_pintasan():
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"& {{{SKRIP_PINTASAN}}} -Lnk '{lnk}' -Target '{pythonw}' "
                        f"-Argumen '\"{AKAR / 'jalankan_simak.py'}\"' -Folder '{AKAR}' -Ikon '{ikon},0'"],
                       check=True)
        print(f"Pintasan dibuat: {lnk}")
    print(f"Ikon: {ikon} ({ikon.stat().st_size // 1024} KB)")


def hapus():
    for lnk in tempat_pintasan():
        if lnk.exists():
            lnk.unlink()
            print(f"Pintasan dibuang: {lnk}")


if __name__ == "__main__":
    hapus() if "--hapus" in sys.argv else pasang()
