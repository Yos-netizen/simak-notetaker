"""Ubah notulen Markdown menjadi file Word (DOCX) dengan pengubah milik Simak (notula/ekspor.py).

Cara pakai (dari folder Notula):
    .venv\\Scripts\\python.exe uji\\uji_docx.py rekaman\\uji\\Notulen-Persiapan-PRK-23-10-2026.md

File DOCX disimpan di sebelah file Markdown dengan nama yang sama.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notula.ekspor import buat_dokumen  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("notulen")
    args = parser.parse_args()

    sumber = Path(args.notulen)
    tujuan = sumber.with_suffix(".docx")
    buat_dokumen(sumber.read_text(encoding="utf-8")).save(tujuan)
    print(f"DOCX disimpan: {tujuan}")


if __name__ == "__main__":
    main()
