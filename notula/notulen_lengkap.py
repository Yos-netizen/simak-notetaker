"""Salinan notulen lengkap (seperti Fathom) dan pemeriksaan nama dan lembaga yang mungkin salah dengar.

Salinan berisi judul, waktu, peserta, seluruh ringkasan, bab rapat, tindak lanjut (dengan tanda selesai), dan transkrip.
Sebelum menyalin, nama dan lembaga yang muncul di ringkasan diperiksa: yang baru, atau mirip dengan kamus atau penulisan
lain, ditampilkan supaya pemakai memastikan atau memperbaikinya. Perbaikan tidak pernah dipasang tanpa persetujuan.
"""

import re

from pathlib import Path

from rapidfuzz import fuzz, process

from notula import lokasi

from notula.penyimpanan import kunci_tugas

POLA_WAKTU = re.compile(r"\s*\[\d{1,2}:\d{2}(?::\d{2})?\]")
KATA = r"[A-ZÀ-Ý][\w'’-]*"
POLA_FRASA = re.compile(rf"{KATA}(?:\s+(?:(?:di|of)\s+)?{KATA}){{0,5}}")
BERHENTI = {
    "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember", "Jan", "Feb", "Mar", "Apr", "Jun", "Jul", "Agu", "Sep",
    "Okt", "Nov", "Des", "Rapat", "Keputusan", "Kesepakatan", "Tindak", "Lanjut", "Ringkasan", "Peserta", "Tanggal", "Agenda",
    "Catatan", "Identitas", "Bab", "Hasil", "Pembahasan", "Kesimpulan", "Notulen", "Dan", "Yang", "Dengan", "Untuk", "Jika",
    "Karena", "Namun", "Selain", "Sebagai", "Setelah", "Sebelum", "Tugas", "Penanggung", "Jawab", "Tenggat", "Status", "Ya",
    "Tidak", "Belum", "Sudah", "Waktu", "Judul", "Topik", "Poin", "Hal", "Isu", "Masalah", "Langkah", "Berikutnya",
}
# Kata pembuka kalimat dan gelar: dibuang dari awal frasa ("Lalu Marlini" -> "Marlini", "Pak Budi" -> "Budi")
PEMBUKA = BERHENTI | {"Lalu", "Kemudian", "Selanjutnya", "Akhirnya", "Sementara", "Maka", "Jadi", "Terakhir", "Pertama", "Kedua",
                      "Ketiga", "Intinya", "Pak", "Bu", "Bapak", "Ibu", "Pdt", "Ps", "Dr", "Prof", "Sdr", "Sdri", "Kak", "Mas", "Mbak"}
AMBANG_NAMA = 82  # kemiripan minimal dengan daftar nama umum untuk dijadikan saran
AMBANG_KAMUS = 80
AMBANG_KEMBAR = 84
MAKS_KANDIDAT = 30


def muat_nama_umum():
    """Nama orang yang umum di Indonesia (daftar bawaan, belum lengkap) ditambah isi konfigurasi/nama-tambahan.txt bila ada."""
    nama = set()
    for path in (lokasi.PROGRAM / "notula" / "data" / "nama-indonesia.txt", lokasi.KONFIGURASI / "nama-tambahan.txt"):
        try:
            nama |= {b.strip() for b in Path(path).read_text(encoding="utf-8").splitlines() if b.strip() and not b.startswith("#")}
        except OSError:
            pass
    return nama


def _saran_nama(frasa, daftar, pencarian):
    """Penulisan nama yang lebih umum untuk frasa pendek (satu atau dua kata) yang tidak ada di daftar."""
    kata = frasa.split()
    if len(kata) > 2:
        return []
    baru = []
    for k in kata:
        if k.lower() in daftar:
            baru.append(k)
            continue
        if len(k) < 4:
            return []
        cocok = process.extractOne(k.lower(), pencarian, scorer=fuzz.ratio, score_cutoff=AMBANG_NAMA)
        if not cocok:
            return []
        baru.append(cocok[0].capitalize())
    hasil = " ".join(baru)
    return [hasil] if hasil != frasa else []


def _bersih(md):
    """Teks polos dari Markdown ringkasan: tanpa tanda, rujukan waktu, dan label di awal baris."""
    baris = []
    for b in md.splitlines():
        t = POLA_WAKTU.sub("", b).replace("**", "").strip()
        if re.fullmatch(r"\|[\s:|-]+\|?", t):
            continue
        t = re.sub(r"^#{1,6}\s+", "", t)
        t = re.sub(r"^[-*•]\s+", "", t)
        t = t.strip("|").replace("|", ". ")
        t = re.sub(r"^[^.:\n]{1,40}:\s+", "", t)  # "Keputusan: ..." (label bukan nama)
        if t:
            baris.append(t)
    return "\n".join(baris)


def cari_kandidat(teks_md, kenal=(), kamus=(), nama_umum=frozenset()):
    """Nama dan lembaga di teks yang perlu dipastikan.

    kenal: istilah yang sudah pasti benar (kamus, nama peserta). kamus: semua penulisan di kamus (benar dan salah dengar).
    nama_umum: nama orang yang umum; nama yang ada di sini tidak ditanyakan kecuali penulisannya tidak konsisten, dan nama
    yang tidak ada di sini tetapi mirip diberi saran penulisan.
    Hasil: [{"teks", "jumlah", "alasan": [...], "cuplikan", "saran": [...]}], yang mencurigakan lebih dulu.
    """
    teks = _bersih(teks_md)
    pasti = {k.lower() for k in kenal}
    ada = {}
    for m in POLA_FRASA.finditer(teks):
        frasa = m.group(0).strip(" '’-")
        if not frasa or frasa.lower() in pasti:
            continue
        kata = frasa.split()
        sebelum = teks[:m.start()].rstrip(" \t")
        awal_kalimat = not sebelum or sebelum[-1] in ".!?:;\n"
        singkatan = len(kata) == 1 and frasa.isupper() and len(frasa) >= 2
        if len(kata) == 1 and (frasa in BERHENTI or (awal_kalimat and not singkatan)):
            ada.setdefault(frasa, {"jumlah": 0, "tengah": False, "mulai": m.start()})
            ada[frasa]["jumlah"] += 1
            continue
        semula = len(kata)
        while kata and kata[0] in PEMBUKA and len(kata) > 1:  # "Rapat Zoom" -> "Zoom"
            kata = kata[1:]
        frasa = " ".join(kata)
        if frasa.lower() in pasti or frasa in BERHENTI:
            continue
        d = ada.setdefault(frasa, {"jumlah": 0, "tengah": False, "mulai": m.start()})
        d["jumlah"] += 1
        d["tengah"] = d["tengah"] or not awal_kalimat or len(kata) > 1 or singkatan or len(kata) < semula
    hasil = []
    for frasa, d in ada.items():
        if not d["tengah"]:
            continue  # hanya pernah di awal kalimat: kemungkinan kata biasa
        alasan = []
        for k in kamus:
            if k.lower() != frasa.lower() and fuzz.ratio(frasa.lower(), k.lower()) >= AMBANG_KAMUS:
                alasan.append(f"mirip kamus: {k}")
                break
        hasil.append({"teks": frasa, "jumlah": d["jumlah"], "alasan": alasan, "mulai": d["mulai"]})
    for a in hasil:
        for b in hasil:
            if a is not b and fuzz.ratio(a["teks"].lower(), b["teks"].lower()) >= AMBANG_KEMBAR and a["teks"].lower() != b["teks"].lower():
                a["alasan"].append(f"mirip penulisan lain: {b['teks']}")
                break
    daftar = {n.lower() for n in nama_umum}
    pencarian = sorted(daftar)
    for a in hasil:
        kata = [k.lower() for k in a["teks"].split()]
        a["umum"] = bool(daftar) and len(kata) <= 3 and all(k in daftar for k in kata)
        a["saran"] = [] if a["umum"] or not daftar else _saran_nama(a["teks"], daftar, pencarian)
    for a in hasil:
        awal = max(0, a["mulai"] - 30)
        a["cuplikan"] = " ".join(teks[awal:a["mulai"] + len(a["teks"]) + 40].split())
        a["alasan"] = a["alasan"] or ["belum ada di kamus"]
        del a["mulai"]
    # nama umum yang penulisannya konsisten dianggap benar: tidak perlu ditanyakan
    hasil = [a for a in hasil if not (a.pop("umum") and a["alasan"] == ["belum ada di kamus"])]
    hasil.sort(key=lambda a: (a["alasan"] == ["belum ada di kamus"], -a["jumlah"], a["teks"].lower()))
    return hasil[:MAKS_KANDIDAT]


def terapkan_koreksi(teks, koreksi):
    """Ganti tiap penulisan lama dengan yang benar, hanya sebagai kata utuh (Budi tidak mengubah Budiman)."""
    koreksi = {a: b for a, b in koreksi.items() if a and b and a != b}
    if not koreksi:
        return teks
    pola = re.compile(r"(?<!\w)(" + "|".join(re.escape(a) for a in sorted(koreksi, key=len, reverse=True)) + r")(?!\w)")
    return pola.sub(lambda m: koreksi[m.group(1)], teks)


def koreksi_valid(koreksi):
    """Buang isian yang tidak masuk akal: bukan teks, kosong, terlalu panjang, atau lebih dari satu baris."""
    bersih = {}
    for lama, baru in (koreksi or {}).items():
        if not isinstance(lama, str) or not isinstance(baru, str):
            continue
        lama, baru = " ".join(lama.split()), " ".join(baru.split())
        if lama and baru and lama != baru and len(lama) <= 80 and len(baru) <= 80 and "|" not in baru:
            bersih[lama] = baru
    return bersih


def markdown_ke_teks(md, selesai=frozenset()):
    """Markdown ringkasan menjadi teks rapi untuk WhatsApp atau email. Tindak lanjut yang sudah dicentang diberi [selesai]."""
    keluar, bagian_tugas = [], False
    for b in md.splitlines():
        t = POLA_WAKTU.sub("", b).replace("**", "*").rstrip()
        judul = re.match(r"^#{1,3}\s+(.*)", t)
        if judul:
            bagian_tugas = bool(re.search(r"tindak lanjut|tugas", judul.group(1), re.I))
            keluar.append("\n*" + judul.group(1).replace("*", "") + "*")
            continue
        if re.fullmatch(r"\|[\s:|-]+\|?", t.strip()):
            continue
        if re.match(r"^\s*[-*]\s+", t):
            t = "• " + re.sub(r"^\s*[-*]\s+", "", t)
        elif t.startswith("|"):
            t = " | ".join(c.strip() for c in t.strip().strip("|").split("|"))
        if bagian_tugas and t.strip() and any(kunci_tugas(c) in selesai for c in re.split(r"\s\|\s|^•\s", t) if c.strip()):
            t += " [selesai]"
        keluar.append(t)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(keluar)).strip()


def susun_salinan(judul, keterangan, peserta, ringkasan_md, bab, selesai, transkrip):
    """Satu teks: kepala, ringkasan lengkap, bab rapat, lalu transkrip (bila diminta)."""
    bagian = [f"*{judul}*\n{keterangan}" + (f"\nPeserta: {', '.join(peserta)}" if peserta else "")]
    if ringkasan_md:
        bagian.append(markdown_ke_teks(re.sub(r"^# .*\n?", "", ringkasan_md.strip(), count=1), selesai))
    if bab:
        bagian.append("*Bab rapat*\n" + "\n".join(
            f"• {b['waktu']} {b['judul']}" + (f": {b['ringkas']}" if b.get("ringkas") else "") for b in bab))
    if transkrip:
        bagian.append("*Transkrip*\n" + transkrip.strip())
    return "\n\n".join(b for b in bagian if b).strip() + "\n"
