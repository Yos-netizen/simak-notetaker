"""Hitung Word Error Rate (WER) transkrip terhadap teks kunci.

Cara pakai (dari folder Notula):
    .venv\\Scripts\\python.exe uji\\uji_wer.py uji\\kunci\\rapat-contoh.txt rekaman\\uji\\...-transkrip-....txt

Timestamp, tanda baca, dan huruf besar diabaikan sebelum dibandingkan. Ejaan "Bapa" (Alkitab) dan "Bapak"
(rapat) dianggap sama, karena di rapat yang dipakai hampir selalu "Bapak" dan "Bapa" hanya muncul saat membaca ayat.
"""

import argparse
import re
import sys
from pathlib import Path

import jiwer

# Pasangan ejaan yang dianggap sama (keputusan pemilik, 11-11-2026): ke bentuk Alkitab sebagai pembanding bersama.
EJAAN_SETARA = [(r"\bbapakku\b", "bapaku"), (r"\bbapaknya\b", "bapanya"), (r"\bbapakmu\b", "bapamu"), (r"\bbapak\b", "bapa")]


def setarakan_ejaan(teks):
    for pola, ganti in EJAAN_SETARA:
        teks = re.sub(pola, ganti, teks)
    return teks


def rapikan(teks):
    teks = re.sub(r"\[[^\]]*\]", " ", teks)  # buang timestamp [00:01 - 00:05]
    teks = re.sub(r"\((id|en)\)", " ", teks)  # buang label bahasa mode dwibahasa
    teks = teks.lower().replace("-", " ")
    teks = re.sub(r"[^\w\s]", " ", teks)
    return setarakan_ejaan(" ".join(teks.split()))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kunci")
    parser.add_argument("transkrip", nargs="+")
    args = parser.parse_args()

    kunci = rapikan(Path(args.kunci).read_text(encoding="utf-8"))
    print(f"Kunci ({len(kunci.split())} kata): {kunci}\n")
    for f in args.transkrip:
        hasil = rapikan(Path(f).read_text(encoding="utf-8"))
        ukur = jiwer.process_words(kunci, hasil)
        print(f"== {Path(f).name}")
        print(f"   WER {ukur.wer:.1%}  (salah ganti {ukur.substitutions}, hilang {ukur.deletions}, tambahan {ukur.insertions})")
        print(f"   Hasil: {hasil}")
        salah = []
        for blok in ukur.alignments[0]:
            if blok.type != "equal":
                k = " ".join(ukur.references[0][blok.ref_start_idx:blok.ref_end_idx]) or "-"
                h = " ".join(ukur.hypotheses[0][blok.hyp_start_idx:blok.hyp_end_idx]) or "-"
                salah.append(f"'{k}' -> '{h}'")
        if salah:
            print("   Beda : " + "; ".join(salah))
        print()


if __name__ == "__main__":
    main()
