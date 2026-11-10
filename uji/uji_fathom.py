"""Uji Tahap 3d: bandingkan pemisahan pembicara Notula dengan nama pembicara dari Fathom.

Cara pakai (dari folder Notula):
    .venv\\Scripts\\python.exe uji\\uji_fathom.py rekaman\\FATHOM --menit 10

Folder berisi rekaman.wav dan transcript.txt dari Fathom (baris "m:ss - Nama" lalu isi).
Dari transkrip Fathom hanya waktu dan nama yang dibaca. Laporan memakai nama samaran
(Orang A, B, C); pasangan samaran dan nama asli disimpan di nama-samaran.txt di folder itu.
Isi kalimat rapat tidak pernah dicetak.
"""

import argparse
import itertools
import json
import re
import sys
import time
import wave
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from notula.pembicara import PemisahPembicara  # noqa: E402
from notula.penyimpanan import Segmen  # noqa: E402
from notula.transkripsi import Transkriptor  # noqa: E402

POLA_GILIRAN = re.compile(r"^(\d+):(\d{2})(?::(\d{2}))?\s+-\s+(.+?)\s*$")


def baca_fathom(path):
    giliran = []
    for b in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = POLA_GILIRAN.match(b)
        if m:
            a, b2, c, nama = m.groups()
            detik = int(a) * 3600 + int(b2) * 60 + int(c) if c else int(a) * 60 + int(b2)
            giliran.append((detik, nama))
    hasil = []
    for i, (mulai, nama) in enumerate(giliran):
        selesai = giliran[i + 1][0] if i + 1 < len(giliran) else mulai + 30
        hasil.append((mulai, selesai, nama))
    return hasil


def potong_wav(asal, tujuan, menit):
    with wave.open(str(asal)) as r, wave.open(str(tujuan), "wb") as w:
        w.setparams(r.getparams())
        w.writeframes(r.readframes(int(menit * 60 * r.getframerate())))


def nama_terbanyak(mulai, selesai, fathom):
    tumpang = Counter()
    for a, b, nama in fathom:
        irisan = min(selesai, b) - max(mulai, a)
        if irisan > 0:
            tumpang[nama] += irisan
    return tumpang.most_common(1)[0][0] if tumpang else None


def ketepatan(label, asli, durasi):
    """(satu-ke-satu, kemurnian), berbobot durasi kalimat."""
    total = sum(d for d, a in zip(durasi, asli) if a)
    nama_label = sorted(set(label))
    nama_asli = sorted({a for a in asli if a})
    # Satu-ke-satu: tiap label paling banyak satu orang, tiap orang paling banyak satu label
    terbaik = 0.0
    if len(nama_label) <= len(nama_asli):
        pasangan = (dict(zip(nama_label, p)) for p in itertools.permutations(nama_asli, len(nama_label)))
    else:
        pasangan = ({l: a for l, a in zip(p, nama_asli)} for p in itertools.permutations(nama_label, len(nama_asli)))
    for peta in pasangan:
        terbaik = max(terbaik, sum(d for l, a, d in zip(label, asli, durasi) if a and peta.get(l) == a))
    # Kemurnian: tiap label dihitung sebagai orang yang paling sering ia wakili
    per_label = defaultdict(Counter)
    for l, a, d in zip(label, asli, durasi):
        if a:
            per_label[l][a] += d
    murni = sum(c.most_common(1)[0][1] for c in per_label.values())
    return terbaik / total, murni / total


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder")
    parser.add_argument("--menit", type=float, default=10)
    args = parser.parse_args()

    folder = Path(args.folder)
    fathom = [g for g in baca_fathom(folder / "transcript.txt") if g[0] < args.menit * 60]
    urutan_nama = list(dict.fromkeys(n for _, _, n in fathom))
    samaran = {n: f"Orang {chr(65 + i)}" for i, n in enumerate(urutan_nama)}
    (folder / "nama-samaran.txt").write_text(
        "".join(f"{s} = {n}\n" for n, s in samaran.items()), encoding="utf-8")

    potongan = folder / f"potongan-{args.menit:g}-menit.wav"
    simpanan = potongan.with_suffix(".segmen.json")
    t = time.perf_counter()
    if simpanan.exists():  # transkrip disimpan supaya percobaan pengelompokan tidak perlu transkrip ulang
        segmen = [Segmen(**s) for s in json.loads(simpanan.read_text(encoding="utf-8"))]
    else:
        potong_wav(folder / "rekaman.wav", potongan, args.menit)
        segmen = Transkriptor().transkrip_jalur(potongan, "sistem", "Peserta online")
        simpanan.write_text(json.dumps([asdict(s) for s in segmen]), encoding="utf-8")
    t_transkrip = time.perf_counter() - t
    asli = [samaran.get(nama_terbanyak(s.mulai, s.selesai, fathom)) for s in segmen]
    durasi = [s.selesai - s.mulai for s in segmen]
    tercakup = sum(1 for a in asli if a)

    print(f"Potongan: {args.menit:g} menit pertama | giliran Fathom: {len(fathom)} | orang menurut Fathom: {len(samaran)}")
    print(f"Transkripsi: {len(segmen)} kalimat dalam {t_transkrip:.0f} detik | kalimat yang punya nama Fathom: {tercakup}")
    bicara = Counter()
    for a, d in zip(asli, durasi):
        if a:
            bicara[a] += d
    print("Lama bicara menurut Fathom: " + ", ".join(f"{a} {d:.0f} dtk" for a, d in sorted(bicara.items())))

    pemisah = PemisahPembicara()
    for jumlah in (len(samaran), -1):
        t = time.perf_counter()
        label = pemisah.label_jalur(potongan, segmen, jumlah)
        t_pisah = time.perf_counter() - t
        satu, murni = ketepatan(label, asli, durasi)
        judul = f"jumlah {jumlah}" if jumlah > 0 else "Tebak"
        print(f"\n== Notula, {judul}: {len(set(label))} pembicara, {t_pisah:.0f} detik")
        print(f"   Ketepatan satu-ke-satu: {satu:.0%} | kemurnian per label: {murni:.0%} (berbobot lama bicara)")
        tabel = defaultdict(Counter)
        for l, a, d in zip(label, asli, durasi):
            tabel[l][a or "tanpa nama"] += d
        for l in sorted(tabel, key=lambda x: int(x.split()[-1])):
            print(f"   {l}: " + ", ".join(f"{a} {d:.0f} dtk" for a, d in tabel[l].most_common()))


if __name__ == "__main__":
    main()
