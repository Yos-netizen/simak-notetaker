"""Uji WER satu rekaman dengan dan tanpa kata petunjuk (hotwords), memakai Transkriptor aplikasi.

Kata petunjuk diberikan langsung lewat --petunjuk, jadi kamus istilah pengguna tidak diubah.

    .venv\\Scripts\\python.exe uji\\uji_wer_petunjuk.py AUDIO KUNCI --model large-v3-turbo-int8 --petunjuk "Bapa, lembu tambun"
"""

import argparse
import sys
import time
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))
sys.path.insert(0, str(AKAR / "uji"))

import jiwer  # noqa: E402
from uji_wer import rapikan  # noqa: E402

from notula.transkripsi import Transkriptor  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("audio")
    parser.add_argument("kunci")
    parser.add_argument("--model", default=None)
    parser.add_argument("--petunjuk", default="", help="kata petunjuk dipisah koma; kosong berarti tanpa petunjuk")
    args = parser.parse_args()

    kunci = rapikan(Path(args.kunci).read_text(encoding="utf-8"))
    for nama, petunjuk in (("tanpa petunjuk", ""), ("dengan petunjuk", args.petunjuk)):
        if nama == "dengan petunjuk" and not args.petunjuk:
            continue
        t = Transkriptor(args.model, "id", petunjuk=petunjuk)
        mulai = time.time()
        segmen = t.transkrip_jalur(args.audio, "mikrofon", "Pembaca")
        hasil = rapikan(" ".join(s.teks for s in segmen))
        print(f"{args.model:9} {nama:16} WER {jiwer.wer(kunci, hasil) * 100:5.1f}%  "
              f"({time.time() - mulai:5.0f} detik)  'bapa' benar: {hasil.split().count('bapa')}")


if __name__ == "__main__":
    main()
