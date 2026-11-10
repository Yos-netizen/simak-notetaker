"""Uji AI lokal (Ollama) untuk ringkasan, notulen, konteks rapat, dan usulan istilah.

Cara pakai (dari folder Notula, Ollama sudah berjalan):
    .venv\\Scripts\\python.exe uji\\uji_ai_lokal.py qwen3.5:4b gemma4:e2b

Hasil teks disimpan di rekaman/uji/ai-lokal/ (PRK) dan rekaman/FATHOM/ai-lokal/ (Fathom).
Untuk rekaman Fathom hanya angka yang dicetak; isinya dibaca sendiri oleh Rangga.
"""

import json
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))
sys.path.insert(0, str(AKAR / "uji"))

from notula.glosarium import baca_glosarium  # noqa: E402
from notula.notulen import susun_paket  # noqa: E402
from notula.penyimpanan import Rapat, Segmen  # noqa: E402
from notula.periksa import periksa  # noqa: E402
from notula.transkripsi import jam  # noqa: E402

OLLAMA = "http://localhost:11434/api/chat"

PERINTAH_RINGKASAN = (
    "Kamu membuat ringkasan rapat dalam Bahasa Indonesia yang ringkas. Hanya tulis yang ada di transkrip. "
    "Jangan memakai karakter em dash. Format Markdown:\n"
    "## Ringkasan\n(3 sampai 5 kalimat)\n## Poin Penting\n- ...\n## Tindak Lanjut\n- tugas (PIC bila disebut) [mm:ss]"
)
PERINTAH_KONTEKS = (
    "Baca transkrip rapat. Jawab HANYA dengan JSON satu baris: "
    '{"jenis": "jenis rapat singkat", "topik": "topik utama dalam satu kalimat", "bahasa": "id/en/campuran"}'
)
PERINTAH_ISTILAH = (
    "Baca transkrip rapat. Daftarkan istilah khusus yang perlu dieja dengan benar: singkatan, nama orang, "
    "nama program, nama lembaga, istilah teknis. Jangan masukkan kata umum. Jawab HANYA dengan JSON: "
    '{"istilah": ["...", "..."]}'
)


def tanya(model, sistem, isi, json_saja=False):
    data = {
        "model": model,
        "stream": False,
        "think": False,
        "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": isi}],
        "options": {"temperature": 0.2, "num_ctx": 8192},
    }
    if json_saja:
        data["format"] = "json"
    req = urllib.request.Request(OLLAMA, json.dumps(data).encode(), {"Content-Type": "application/json"})
    t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=1800) as r:
        hasil = json.loads(r.read())
    t = time.perf_counter() - t
    kecepatan = hasil.get("eval_count", 0) / max(hasil.get("eval_duration", 1) / 1e9, 1e-9)
    return hasil["message"]["content"].strip(), t, kecepatan


def data_bda():
    teks = (AKAR / "rekaman/uji/Uji-Mikrofon-23-10-2026_134904-berlabel.txt").read_text(encoding="utf-8")
    segmen = []
    for b in teks.splitlines():
        m = re.match(r"\[(\d+):(\d+)\] ([^:]+): (.*)", b)
        if m:
            mulai = int(m[1]) * 60 + int(m[2])
            nama = {"Pembicara 1": "Rangga", "Pembicara 2": "Rekan"}.get(m[3], m[3])
            segmen.append(Segmen(mulai, mulai + 1, "mikrofon", nama, m[4]))
    rapat = Rapat(1, "Persiapan PRK", datetime(2026, 10, 23, 13, 49), 89.8, AKAR, "ditranskrip")
    return rapat, segmen


def data_fathom():
    from uji_fathom import baca_fathom, nama_terbanyak

    folder = AKAR / "rekaman" / "FATHOM"
    fathom = [g for g in baca_fathom(folder / "transcript.txt") if g[0] < 600]
    samaran = {n: f"Orang {chr(65 + i)}" for i, n in enumerate(dict.fromkeys(n for _, _, n in fathom))}
    segmen = []
    for s in json.loads((folder / "potongan-10-menit.segmen.json").read_text(encoding="utf-8")):
        s = Segmen(**s)
        s.pembicara = samaran.get(nama_terbanyak(s.mulai, s.selesai, fathom), "Orang ?")
        segmen.append(s)
    rapat = Rapat(2, "Rapat Zoom (uji)", datetime(2026, 10, 1, 9, 0), 600, folder, "ditranskrip")
    return rapat, segmen


def transkrip_teks(segmen):
    return "\n".join(f"[{jam(s.mulai)}] {s.pembicara}: {s.teks}" for s in segmen)


def uji(model, nama, rapat, segmen, folder_hasil, rahasia):
    folder_hasil.mkdir(parents=True, exist_ok=True)
    awalan = re.sub(r"[^\w.-]", "_", model)
    istilah = baca_glosarium()
    waktu = {jam(s.mulai) for s in segmen}
    transkrip = transkrip_teks(segmen)
    print(f"\n== {model} | {nama} ({len(transkrip.split())} kata transkrip)")

    paket = susun_paket(rapat, segmen, istilah)
    perintah, isi = paket.split("\n\nDATA RAPAT\n", 1)
    notulen, t, v = tanya(model, perintah, "DATA RAPAT\n" + isi)
    (folder_hasil / f"{awalan}-notulen.md").write_text(notulen, encoding="utf-8")
    masalah = periksa(notulen, waktu, istilah)
    keputusan = len(re.findall(r"^\d+\.", (re.search(r"## Keputusan(.*?)(## |\Z)", notulen, re.S) or [None, ""])[1], re.M))
    tugas = max(0, len([b for b in (re.search(r"## Tindak Lanjut(.*?)(## |\Z)", notulen, re.S) or [None, ""])[1].splitlines() if b.strip().startswith("|")]) - 2)
    print(f"   Notulen YKN : {t:5.0f} dtk, {v:4.1f} token/dtk | keputusan {keputusan}, tugas {tugas} | "
          f"pemeriksa: {'LULUS' if not masalah else f'{len(masalah)} masalah'}")
    for m in masalah[:6]:
        print(f"      - {m if not rahasia else re.sub(r':.*', ': (isi disembunyikan)', m)}")

    ringkas, t, v = tanya(model, PERINTAH_RINGKASAN, transkrip)
    (folder_hasil / f"{awalan}-ringkasan.md").write_text(ringkas, encoding="utf-8")
    salah_rujukan = [w for w in re.findall(r"\[(\d{2}:\d{2})\]", ringkas) if w not in waktu]
    print(f"   Ringkasan   : {t:5.0f} dtk | {len(ringkas.split())} kata | rujukan tidak ada di transkrip: {len(salah_rujukan)} | em dash: {ringkas.count(chr(0x2014))}")

    konteks, t, _ = tanya(model, PERINTAH_KONTEKS, transkrip, json_saja=True)
    (folder_hasil / f"{awalan}-konteks.json").write_text(konteks, encoding="utf-8")
    print(f"   Konteks     : {t:5.0f} dtk | " + ("(isi disembunyikan, lihat file)" if rahasia else konteks))

    hasil, t, _ = tanya(model, PERINTAH_ISTILAH, transkrip, json_saja=True)
    (folder_hasil / f"{awalan}-istilah.json").write_text(hasil, encoding="utf-8")
    try:
        daftar = json.loads(hasil).get("istilah", [])
    except json.JSONDecodeError:
        daftar = None
    if daftar is None:
        print(f"   Istilah     : {t:5.0f} dtk | JSON RUSAK")
    else:
        ada = [d for d in daftar if d.lower() in transkrip.lower()]
        print(f"   Istilah     : {t:5.0f} dtk | {len(daftar)} usulan, {len(ada)} benar-benar ada di transkrip" +
              ("" if rahasia else f" | {daftar}"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for model in sys.argv[1:]:
        uji(model, "Naskah PRK", *data_bda(), AKAR / "rekaman/uji/ai-lokal", rahasia=False)
        uji(model, "Fathom 10 menit", *data_fathom(), AKAR / "rekaman/FATHOM/ai-lokal", rahasia=True)


if __name__ == "__main__":
    main()
