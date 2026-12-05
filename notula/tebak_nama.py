"""Menebak nama pembicara dari isi transkrip, tanpa AI dan tanpa internet.

Petunjuknya hal yang biasa terjadi di rapat:
- Seseorang dipersilakan bicara dengan menyebut namanya ("Silakan Pak Rangga", "Bagaimana menurut Bu Dania?").
  Yang berbicara sesudahnya adalah orang itu.
- Sesudah seseorang selesai bicara, orang berikutnya berterima kasih menyebut namanya ("Terima kasih Pak Rangga").
- Seseorang memperkenalkan diri ("Perkenalkan, nama saya Dania").

Prinsipnya hati-hati: nama salah lebih merugikan daripada tidak menebak. Kata ajakan harus menempel pada nama
(bukan sekadar ada di kalimat yang sama), nama orang yang hanya dibicarakan tidak dihitung, jabatan dan singkatan
bukan nama, dan dua nama yang bersaing membatalkan tebakan. Hasilnya hanya tebakan: tidak pernah dipasang sendiri,
selalu disertai kutipan buktinya, dan hanya untuk label umum (Pembicara N, Peserta online) yang belum bernama.
Semuanya dihitung di laptop, jadi aman untuk rapat Rahasia.
"""

import re
from dataclasses import dataclass

# Jeda terjauh antara kalimat yang menyebut nama dan kalimat orang yang dimaksud (detik)
JEDA_MAKS = 20.0
TUMPANG_MAKS = 3.0  # dua jalur (mikrofon dan sistem) boleh bertumpuk sedikit
AMBANG_YAKIN = 0.5  # di bawah ini tebakan tidak ditampilkan
SELISIH_MIN = 0.15  # dua nama bersaing terlalu dekat: tidak menebak
YAKIN_MAKS = 0.95
BOBOT = {"perkenalan": 0.85, "panggil": 0.55, "panggil_dikenal": 0.5, "terima_kasih": 0.45}
SUMBER_DASAR = {"panggil_dikenal": "panggil"}  # nama sumber yang tampil di layar

GENERIK = re.compile(r"^(Pembicara|Peserta)\b")

_SAPAAN = (r"(?i:Pak|Bapak|Bu|Ibu|Mas|Mbak|Kak|Kakak|Dik|Adik|Bang|Abang|Om|Tante|Saudara|Saudari|Sdr\.?|Sdri\.?|"
           r"Prof\.?|Dr\.?|Ir\.?|Pdt\.?|Romo|Pastor|Suster|Bro|Sis|Ustaz|Ustadz|Haji)")
_GELAR = r"(?i:Dr|Ir|Prof|Drs|Dra|Hj|H|Ns|Haji|Hajjah)\.?"
_NAMA = r"[A-Z][A-Za-z'’\-]+"

# Jabatan, kata umum, dan frasa baku yang bukan nama orang
BUKAN_NAMA = {k.lower() for k in (
    "Ketua", "Moderator", "Direktur", "Manajer", "Manager", "Kepala", "Kabag", "Kasi", "Kadiv", "Kabid", "Sekretaris",
    "Bendahara", "Wakil", "Pembicara", "Peserta", "Presiden", "Menteri", "Gubernur", "Bupati", "Walikota", "Camat",
    "Lurah", "Rektor", "Dekan", "Guru", "Dosen", "Dokter", "Pendeta", "Staf", "Staff", "Tim", "Divisi", "Bagian",
    "Anggota", "Koordinator", "Panitia", "Pelaksana", "Pengurus", "Pengawas", "Pegawai", "Pelayan", "Relawan",
    "Alumni", "Orang", "Yayasan", "Lembaga", "Universitas", "Dinas", "Badan", "Bapak", "Ibu", "Pak", "Bu", "Kota",
    "Negara", "Pertiwi", "Rumah", "Tangga", "Silakan", "Terima", "Baik", "Selamat", "Yang", "Dan", "Dari", "Untuk",
    "Dengan", "Saya", "Kita", "Kami", "Anda", "Hadirin", "Semua", "Teman", "Rekan", "Sahabat", "Jemaat", "Warga",
)}
# Kata yang sering jadi awal kalimat atau nama biasa: tidak boleh jadi nama dari ajakan tanpa sapaan
KATA_UMUM = {k.lower() for k in (
    "Apakah", "Bagaimana", "Mau", "Setuju", "Kalau", "Jadi", "Nah", "Ya", "Oke", "Ada", "Apa", "Bisa", "Boleh", "Tolong",
    "Mohon", "Karena", "Supaya", "Agar", "Sudah", "Belum", "Akan", "Sedang", "Masih", "Tadi", "Nanti", "Atau", "Tapi",
    "Namun", "Lalu", "Kemudian", "Sekarang", "Bagus", "Untung", "Sabar", "Mulia", "Adil", "Harapan", "Bakti", "Hari",
    "Rapat", "Anggaran", "Laporan", "Data", "Program", "Kegiatan",
)}

_PANGGILAN = re.compile(rf"\b(?P<sapaan>{_SAPAAN})(?P<gelar>(?:\s+{_GELAR})*)\s+(?P<nama>{_NAMA})")
_PERKENALAN = re.compile(
    rf"(?i:nama\s+saya(?:\s+adalah)?|saya\s+bernama|perkenalkan,?\s+(?:nama\s+)?saya|"
    rf"izin\s+(?:memperkenalkan\s+diri|perkenalkan),?\s+(?:nama\s+)?saya)[,\s]+(?:(?P<sapaan>{_SAPAAN})\s+)?"
    rf"(?P<nama>{_NAMA}(?:\s+{_NAMA})?)")
# Kata ajakan yang menempel TEPAT sebelum nama ("Silakan Pak Rangga", "Bagaimana menurut Bu Dania")
_AJAKAN_DEPAN = re.compile(
    r"(?:silakan|silahkan|dipersilakan|dipersilahkan|persilakan|persilahkan|mempersilakan|giliran|selanjutnya|"
    r"berikutnya|kita\s+dengar(?:kan)?(?:\s+dari)?|lanjut(?:kan)?(?:\s+ke)?|"
    r"bagaimana\s+(?:menurut|pendapat|tanggapan|masukan)(?:\s+dari)?|apa\s+(?:tanggapan|pendapat|masukan)(?:\s+dari)?|"
    r"(?:kami|saya|kita)\s+serahkan(?:\s+kepada)?|waktu(?:nya)?\s+(?:untuk|kepada))[\s,]*(?:kepada\s+)?$", re.IGNORECASE)
# Nama di awal kalimat lalu ajakan: "Pak Rangga, bagaimana tanggapannya?"
_AJAKAN_BELAKANG = re.compile(
    r"^[,\s]*(?:silakan|silahkan|bagaimana|tolong|bisa|boleh|coba|mohon|lanjut|ada\s+tambahan|apa\s+(?:tanggapan|pendapat))",
    re.IGNORECASE)
_PEMBUKA_KALIMAT = re.compile(r"^(?:\s*(?:baik|ya|oke|nah|jadi|selanjutnya|kemudian|lalu|sekarang)[,\s]*)*$", re.IGNORECASE)
_SESUDAH_TERIMA_KASIH = re.compile(r"\bterima\s+kasih(?:\s+banyak)?(?:\s+atas\s+\w+)?[,\s]*(?:ya[,\s]+)?$", re.IGNORECASE)
_BUKAN_PAPARAN = re.compile(r"^[,\s]*(?:sudah|telah|atas)\s+(?:hadir|kehadiran|bergabung|datang|join)", re.IGNORECASE)
_KALIMAT = re.compile(r"(?<=[.!?])\s+")
_AWAL_SAPAAN = re.compile(rf"^(?:{_SAPAAN}|{_GELAR})(?:\s+(?:{_SAPAAN}|{_GELAR}))*\s+")


@dataclass
class Tebakan:
    label: str
    nama: str
    sumber: str  # perkenalan, panggil, terima_kasih
    bukti: str
    waktu: float
    yakin: float


def _kata_nama_sah(kata, longgar=False):
    """Satu kata layak jadi nama orang: berhuruf besar di depan, bukan singkatan, jabatan, atau kata umum."""
    k = kata.lower()
    if len(kata) < 2 or (kata.isupper() and len(kata) >= 2) or k in BUKAN_NAMA:
        return False
    return longgar or k not in KATA_UMUM


def _inti(nama):
    """Nama tanpa sapaan dan gelar, huruf kecil ('Pak Dr. Rangga' menjadi 'rangga')."""
    return _AWAL_SAPAAN.sub("", nama).lower()


def _susun_nama(sapaan, gelar, kata):
    """Nama utuh dengan sapaan ('Pak Dr. Rangga'). None bila bukan nama orang."""
    kata = [k for k in kata if k]
    if not kata or not _kata_nama_sah(kata[0], longgar=bool(sapaan)):
        return None
    if len(kata) > 1 and not _kata_nama_sah(kata[1]):
        kata = kata[:1]
    bagian = ([sapaan.strip().rstrip(".").capitalize()] if sapaan else []) + (gelar or "").split() + kata
    return " ".join(bagian)


def _kalimat_berisi(teks, awal):
    """Kalimat yang memuat posisi `awal`, dipotong untuk kutipan bukti."""
    pos = 0
    for k in _KALIMAT.split(teks):
        akhir = pos + len(k)
        if pos <= awal <= akhir:
            return " ".join(k.split())[:160]
        pos = akhir + 1
    return " ".join(teks.split())[:160]


def _sebutan(teks, dikenal):
    """Nama yang disebut di `teks`: [(nama, kalimat_asal, jenis)], jenis 'panggil', 'panggil_dikenal', atau 'terima_kasih'."""
    sebutan = []
    for m in _PANGGILAN.finditer(teks):
        nama = _susun_nama(m.group("sapaan"), m.group("gelar"), [m.group("nama")])
        if nama:
            sebutan.append((nama, m.start(), m.end(), True))
    # Nama yang sudah dikenal dari rapat lain, disebut tanpa sapaan: "Silakan Rangga"
    for n in dikenal:
        for m in re.finditer(rf"\b{re.escape(n)}\b", teks):
            if not any(a <= m.start() < b for _, a, b, _ in sebutan):
                sebutan.append((n, m.start(), m.end(), False))
    hasil = []
    for nama, awal, akhir, bersapaan in sebutan:
        sebelum = re.split(r"[.!?]\s*", teks[:awal])[-1]
        sesudah = teks[akhir:akhir + 40]
        kalimat = _kalimat_berisi(teks, awal)
        if _SESUDAH_TERIMA_KASIH.search(teks[max(0, awal - 30):awal]):
            if not _BUKAN_PAPARAN.match(sesudah):  # "Terima kasih Bu Dania sudah hadir" bukan soal paparan
                hasil.append((nama, kalimat, "terima_kasih"))
        elif _AJAKAN_DEPAN.search(sebelum[-60:]):
            hasil.append((nama, kalimat, "panggil" if bersapaan else "panggil_dikenal"))
        elif bersapaan and _PEMBUKA_KALIMAT.match(sebelum) and _AJAKAN_BELAKANG.match(sesudah):
            hasil.append((nama, kalimat, "panggil"))
    return hasil


def _pakai_nama_dikenal(nama, dikenal):
    """'Pak Rangga' menjadi 'Rangga' bila itu nama yang memang sudah dipakai di rapat lain."""
    pakai = nama.lower()
    inti = _inti(nama)
    for n in dikenal:
        if n.lower() == pakai or (inti != pakai and n.lower() == inti):
            return n
    return nama


def _dikenal_sah(nama):
    kata = nama.split()
    return len(nama) >= 3 and nama[0].isupper() and all(_kata_nama_sah(k) for k in kata[:1])


def _penerima(segmen, i, arah):
    """Segmen orang lain yang dimaksud kalimat ke-i: berikutnya (arah +1) atau sebelumnya (arah -1)."""
    s = segmen[i]
    jangkauan = range(i + 1, min(len(segmen), i + 4)) if arah > 0 else range(i - 1, max(-1, i - 4), -1)
    for j in jangkauan:
        n = segmen[j]
        if n.pembicara == s.pembicara or n.selesai - n.mulai < 1.5:
            continue  # kalimat orang yang sama atau sekadar "ya": dilewati
        jeda = (n.mulai - s.selesai) if arah > 0 else (s.mulai - n.selesai)
        return n if -TUMPANG_MAKS <= jeda <= JEDA_MAKS else None
    return None


def tebak(segmen, sudah_nama=None, dikenal=()):
    """Tebakan nama untuk label umum yang belum bernama. `segmen` berurutan menurut waktu mulai."""
    sudah_nama = sudah_nama or {}
    dikenal = sorted({n for n in dikenal if _dikenal_sah(n)}, key=len, reverse=True)
    sasaran = {s.pembicara for s in segmen if GENERIK.match(s.pembicara) and s.pembicara not in sudah_nama}
    if not sasaran:
        return []
    suara = {}  # (label, inti nama) -> {"tak": peluang semua petunjuk salah, "terbaik": ..., "bentuk": {nama: bobot}}

    def beri(label, nama, jenis, kalimat, waktu):
        if label not in sasaran:
            return
        nama = _pakai_nama_dikenal(nama, dikenal)
        d = suara.setdefault((label, _inti(nama)), {"tak": 1.0, "terbaik": None, "bentuk": {}})
        bobot = BOBOT[jenis]
        d["tak"] *= 1 - bobot
        d["bentuk"][nama] = d["bentuk"].get(nama, 0) + bobot
        if d["terbaik"] is None or bobot > d["terbaik"][0]:
            d["terbaik"] = (bobot, SUMBER_DASAR.get(jenis, jenis), waktu, kalimat)

    for i, s in enumerate(segmen):
        # 1. Memperkenalkan diri: pembicara kalimat ini adalah orang yang disebut
        for m in _PERKENALAN.finditer(s.teks):
            nama = _susun_nama(m.group("sapaan"), "", [m.group("nama").split()[0]] + m.group("nama").split()[1:2])
            if nama:
                beri(s.pembicara, nama, "perkenalan", _kalimat_berisi(s.teks, m.start()), s.mulai)
        # 2. Menyebut nama orang lain: ajakan bicara (orang berikutnya) atau terima kasih (orang sebelumnya)
        for nama, kalimat, jenis in _sebutan(s.teks, dikenal):
            inti = _inti(nama).split()[0]
            penerima = _penerima(segmen, i, -1 if jenis == "terima_kasih" else 1)
            if penerima is None or re.search(rf"\b{re.escape(inti)}\b", penerima.teks, re.IGNORECASE):
                continue  # tidak ada orang lain di dekatnya, atau orang itu cuma dibicarakan, bukan yang bicara
            beri(penerima.pembicara, nama, jenis, kalimat, s.mulai)

    per_label = {}
    for (label, _), d in suara.items():
        bobot, sumber, waktu, kalimat = d["terbaik"]
        bentuk = max(d["bentuk"], key=lambda n: (d["bentuk"][n], len(n)))
        per_label.setdefault(label, []).append(Tebakan(label, bentuk, sumber, kalimat, waktu, min(YAKIN_MAKS, round(1 - d["tak"], 2))))
    hasil = []
    for label, daftar in per_label.items():
        daftar.sort(key=lambda t: -t.yakin)
        if daftar[0].yakin < AMBANG_YAKIN:
            continue
        if len(daftar) > 1 and daftar[0].yakin - daftar[1].yakin < SELISIH_MIN:
            continue  # dua nama bersaing: lebih baik tidak menebak
        hasil.append(daftar[0])
    return sorted(hasil, key=lambda t: t.waktu)
