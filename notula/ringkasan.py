"""Ringkasan rapat dengan AI lokal: saran template, ringkasan, perbaikan ejaan, pemeriksaan,
dan usulan istilah baru untuk kamus.
"""

import difflib
import json
import re
from dataclasses import dataclass, field

from notula.glosarium import baca_glosarium, betulkan_ejaan, teks_untuk_perintah
from notula.notulen import data_rapat
from notula.periksa import periksa
from notula.template import KODE_BAWAAN, daftar_template
from notula.transkripsi import jam

BATAS_USULAN_ISTILAH = 30

PERINTAH_SARAN_TEMPLATE = """Baca transkrip rapat, lalu pilih SATU template ringkasan yang paling cocok dari daftar ini:
{daftar}

Jawab HANYA dengan JSON satu baris: {{"kode": "kode template", "alasan": "satu kalimat"}}"""

PERINTAH_ISTILAH = """Baca transkrip rapat. Daftarkan istilah khusus yang perlu dieja dengan benar: singkatan, nama orang,
nama program atau acara, nama lembaga, istilah teknis. Jangan masukkan kata umum. Tulis setiap istilah persis
seperti di transkrip. Jawab HANYA dengan JSON: {"istilah": ["...", "..."]}"""


@dataclass
class HasilRingkasan:
    template: str
    teks: str
    perbaikan_ejaan: int
    masalah: list[str] = field(default_factory=list)
    detik: float = 0.0
    model: str = ""


def _transkrip(segmen):
    return "\n".join(f"[{jam(s.mulai)}] {s.pembicara}: {s.teks}" for s in segmen)


# AI di laptop membaca paling banyak 8.192 token sekaligus, termasuk perintah dan jawaban (sekitar 4 huruf per token).
# Transkrip rapat 77 menit (41.600 huruf) melebihi itu, jadi diringkas bertahap.
BATAS_HURUF_SEKALI = 18000
BATAS_HURUF_BAGIAN = 14000
POTONGAN_PER_JAWABAN = 700  # perkiraan potongan teks satu jawaban AI, untuk bilah kemajuan

PERINTAH_CATATAN_BAGIAN = """Kamu mencatat rapat panjang yang dibagi menjadi beberapa bagian. Ini bagian {ke} dari {dari}
({mulai} sampai {akhir}). Buat catatan rinci dalam Bahasa Indonesia untuk bagian ini saja:
- topik yang dibahas, keputusan, tindak lanjut (siapa, apa, kapan), angka, nama, dan pertanyaan yang belum terjawab;
- setiap butir diakhiri rujukan waktu [mm:ss] yang persis ada di transkrip;
- eja istilah sesuai KAMUS; jangan mengarang isi yang tidak ada di transkrip;
- bila ada tanggal, angka, atau keputusan yang dikoreksi atau diperluas dalam bagian ini, catat versi terakhirnya dan sebut bahwa itu koreksi;
- rentang tanggal atau waktu ditulis lengkap (awal sampai akhir) bila disebut di bagian ini.
Tulis sebagai daftar berbutir, paling banyak 25 butir, tanpa pembuka atau penutup."""


def bagi_segmen(segmen, batas=BATAS_HURUF_BAGIAN):
    """Pecah transkrip menjadi bagian berurutan yang masing-masing muat dibaca AI. Kalimat tidak pernah dipotong."""
    bagian, kini, panjang = [], [], 0
    for s in segmen:
        p = len(s.teks) + len(s.pembicara) + 10
        if kini and panjang + p > batas:
            bagian.append(kini)
            kini, panjang = [], 0
        kini.append(s)
        panjang += p
    if kini:
        bagian.append(kini)
    return bagian


def perlu_bertahap(segmen):
    return len(_transkrip(segmen)) > BATAS_HURUF_SEKALI


def _kemajuan_tahap(kemajuan, ke, dari):
    """Kemajuan satu jawaban AI diubah menjadi kemajuan seluruh tahap, dalam satuan potongan."""
    if kemajuan is None:
        return None
    return lambda n: kemajuan(int((ke + min(n / POTONGAN_PER_JAWABAN, 1.0)) / dari * POTONGAN_PER_JAWABAN))


def catatan_bertahap(ai, bagian, istilah, kemajuan=None, batal=None, aliran=None, dari=None):
    """Catatan berbutir per bagian rapat, digabung berurutan. Teks yang ditulis AI ikut dialirkan ke tampilan."""
    dari = dari or len(bagian) + 1
    hasil = []
    for ke, seg in enumerate(bagian):
        tambahan = {}
        if aliran is not None:
            aliran(None)
            aliran(f"Membaca bagian {ke + 1} dari {len(bagian)} rapat...\n\n")
            tambahan["aliran"] = aliran
        sistem = PERINTAH_CATATAN_BAGIAN.format(ke=ke + 1, dari=len(bagian), mulai=jam(seg[0].mulai), akhir=jam(seg[-1].mulai))
        isi = f"KAMUS (GLOSARIUM)\n{teks_untuk_perintah(istilah)}\n\nTRANSKRIP BAGIAN {ke + 1}\n{_transkrip(seg)}"
        teks = ai.tanya(sistem, isi, kemajuan=_kemajuan_tahap(kemajuan, ke, dari), batal=batal, **tambahan)
        hasil.append(f"### Bagian {ke + 1} ({jam(seg[0].mulai)} sampai {jam(seg[-1].mulai)})\n{teks.strip()}")
    return "\n\n".join(hasil)


PERINTAH_PERBAIKI = """Jawabanmu di bawah ini belum memenuhi format. Masalah yang ditemukan pemeriksa otomatis:
{masalah}

Tulis ulang SELURUH jawaban dengan masalah itu sudah diperbaiki, tetap mengikuti format dan aturan di atas.
Jangan menambah isi yang tidak ada di transkrip.

JAWABAN SEBELUMNYA
{jawaban}"""


def buat_ringkasan(ai, rapat, segmen, template, istilah=None, kemajuan=None, batal=None, perbaiki=True,
                   momen=None, aliran=None):
    """Ringkas rapat dengan satu template. Ejaan kamus dibetulkan, lalu hasilnya diperiksa.

    Bila pemeriksa menemukan masalah, AI diminta memperbaiki sekali (uji 24-10-2026: Qwen
    melewatkan bagian Catatan Kerahasiaan pada template Notulen YKN). Hasil yang dipakai
    adalah yang masalahnya lebih sedikit.

    `momen`: tanda dan catatan saat merekam, dikirim ke AI sebagai petunjuk bagian penting.
    `aliran(potongan)`: menerima teks jawaban AI sedikit demi sedikit untuk ditampilkan langsung;
    dipanggil dengan None setiap kali AI mulai menulis jawaban baru.
    """
    istilah = baca_glosarium() if istilah is None else istilah
    waktu = {jam(s.mulai) for s in segmen}
    catatan, kemajuan_akhir = None, kemajuan
    if perlu_bertahap(segmen):
        # Rapat panjang: catat per bagian dulu, lalu ringkasan dibuat dari gabungan catatan
        bagian = bagi_segmen(segmen)
        catatan = catatan_bertahap(ai, bagian, istilah, kemajuan, batal, aliran)
        kemajuan_akhir = _kemajuan_tahap(kemajuan, len(bagian), len(bagian) + 1)
    isi = data_rapat(rapat, segmen, istilah, momen, catatan=catatan)
    detik = 0.0

    def coba(sistem, pesan):
        nonlocal detik
        tambahan = {}
        if aliran is not None:
            aliran(None)
            tambahan["aliran"] = aliran
        mentah = ai.tanya(sistem, pesan, kemajuan=kemajuan_akhir, batal=batal, **tambahan)
        detik += ai.statistik.get("detik", 0.0)
        teks, perbaikan = betulkan_ejaan(mentah, istilah)
        return teks, perbaikan, periksa(teks, waktu, istilah, template.bagian)

    teks, perbaikan, masalah = coba(template.perintah(), isi)
    if masalah and perbaiki:
        ulang = PERINTAH_PERBAIKI.format(masalah="\n".join(f"- {m}" for m in masalah), jawaban=teks)
        teks2, perbaikan2, masalah2 = coba(template.perintah(), f"{isi}\n\n{ulang}")
        if len(masalah2) < len(masalah):
            teks, perbaikan, masalah = teks2, perbaikan2, masalah2
    return HasilRingkasan(template.kode, teks, perbaikan, masalah, detik, ai.model)


PERINTAH_KOREKSI = """Kamu menyunting ringkasan rapat berdasarkan koreksi dari pemilik rapat.

KOREKSI DARI PEMILIK (ini benar dan harus dipakai):
{instruksi}

ATURAN
1. Ubah HANYA bagian ringkasan yang berkaitan dengan koreksi itu. Salin semua bagian lain persis apa adanya, kata demi kata.
2. Pertahankan format Markdown, judul bagian (baris yang diawali ##), urutan, dan rujukan waktu [mm:ss] yang sudah ada.
3. Pakai KUTIPAN TRANSKRIP hanya untuk memeriksa konteks dan ejaan. Jangan menambah hal baru yang tidak diminta dan tidak ada di transkrip.
4. Jangan memakai karakter em dash.
5. Jawab dengan SELURUH ringkasan yang sudah diperbaiki, tanpa pembuka, penutup, atau penjelasan."""

BATAS_KUTIPAN = 40  # kalimat transkrip yang dikirim sebagai konteks koreksi


def kutipan_relevan(segmen, instruksi, maks=BATAS_KUTIPAN, konteks=1):
    """Kalimat transkrip yang paling berkaitan dengan koreksi (kata atau angka yang sama), beserta tetangganya, berurutan waktu.

    Koreksi biasanya menyebut kata kunci (tanggal, nama, angka); itu yang dicari. Bila tidak ada yang cocok, dikirim awal dan akhir
    rapat, karena koreksi di dalam rapat paling sering muncul di dekat akhir.
    """
    kata = {k for k in re.findall(r"\w+", instruksi.lower()) if (len(k) > 3 and k not in KATA_UMUM) or k.isdigit()}
    skor = []
    for i, s in enumerate(segmen):
        sama = len(kata & set(re.findall(r"\w+", s.teks.lower())))
        if sama:
            skor.append((sama, i))
    if skor:
        dipilih = set()
        for _, i in sorted(skor, key=lambda x: (-x[0], x[1]))[: max(1, maks // (2 * konteks + 1))]:
            dipilih.update(range(max(0, i - konteks), min(len(segmen), i + konteks + 1)))
        indeks = sorted(dipilih)[:maks]
    else:
        setengah = maks // 2
        indeks = sorted(set(range(min(setengah, len(segmen)))) | set(range(max(0, len(segmen) - setengah), len(segmen))))
    return _transkrip([segmen[i] for i in indeks])


def ringkas_perubahan(lama, baru):
    """Perubahan per baris untuk ditampilkan sebelum disimpan: daftar {jenis: ubah|tambah|hapus, sebelum, sesudah}."""
    a, b = lama.splitlines(), baru.splitlines()
    jenis = {"replace": "ubah", "delete": "hapus", "insert": "tambah"}
    return [{"jenis": jenis[tag], "sebelum": "\n".join(a[i1:i2]), "sesudah": "\n".join(b[j1:j2])}
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if tag != "equal"]


def _buang_pagar_kode(teks):
    """AI kadang membungkus jawaban dalam pagar kode Markdown; pagar itu bukan bagian ringkasan."""
    baris = teks.strip().splitlines()
    if len(baris) >= 2 and baris[0].startswith("```") and baris[-1].strip() == "```":
        baris = baris[1:-1]
    return "\n".join(baris).strip()


def koreksi_ringkasan(ai, lama, instruksi, segmen, template, istilah=None, batal=None, aliran=None):
    """Perbaiki ringkasan sesuai koreksi pemilik. Mengembalikan (teks baru, masalah, perubahan, masalah baru).

    `masalah baru` adalah masalah pemeriksa yang muncul GARA-GARA koreksi (tidak ada di ringkasan lama).
    """
    istilah = baca_glosarium() if istilah is None else istilah
    waktu = {jam(s.mulai) for s in segmen}
    isi = (f"RINGKASAN SAAT INI\n{lama}\n\nKUTIPAN TRANSKRIP YANG BERKAITAN\n{kutipan_relevan(segmen, instruksi)}"
           f"\n\nKAMUS (GLOSARIUM)\n{teks_untuk_perintah(istilah)}")
    tambahan = {}
    if aliran is not None:
        aliran(None)
        tambahan["aliran"] = aliran
    mentah = ai.tanya(PERINTAH_KOREKSI.format(instruksi=instruksi.strip()), isi, batal=batal, **tambahan)
    teks, _ = betulkan_ejaan(_buang_pagar_kode(mentah), istilah)
    bagian = template.bagian if template else ()
    masalah = periksa(teks, waktu, istilah, bagian) if bagian else []
    masalah_lama = periksa(lama, waktu, istilah, bagian) if bagian else []
    return teks, masalah, ringkas_perubahan(lama, teks), [m for m in masalah if m not in masalah_lama]


def _json(teks):
    try:
        hasil = json.loads(teks)
        return hasil if isinstance(hasil, dict) else {}
    except json.JSONDecodeError:
        return {}


def sarankan_template(ai, segmen, templates=None):
    """Kode template yang paling cocok menurut AI; bila jawabannya tidak dikenal, pakai bawaan."""
    templates = templates or daftar_template()
    daftar = "\n".join(f"- {t.kode}: {t.nama}. {t.deskripsi}" for t in templates)
    awal = bagi_segmen(segmen)[0] if segmen else segmen  # rapat panjang: bagian pertama sudah cukup untuk memilih
    jawab = _json(ai.tanya(PERINTAH_SARAN_TEMPLATE.format(daftar=daftar), _transkrip(awal), json_saja=True))
    kode = str(jawab.get("kode", "")).strip()
    return kode if kode in {t.kode for t in templates} else KODE_BAWAAN


# Kata umum yang tidak perlu masuk kamus walau diusulkan AI (temuan: "rapat zoom" sempat masuk kamus)
KATA_UMUM = {
    "rapat", "meeting", "zoom", "meet", "teams", "online", "offline", "presentasi", "materi", "data", "acara",
    "undangan", "konsumsi", "laporan", "program", "tim", "bagian", "kantor", "minggu", "bulan", "tahun", "hari",
    "jumat", "senin", "selasa", "rabu", "kamis", "sabtu", "minggu", "pagi", "siang", "sore", "malam", "video",
    "rekaman", "scene", "skip", "record", "real", "time", "ok", "oke", "halo", "terima", "kasih",
}


def istilah_layak(usul):
    """Istilah khusus biasanya nama atau singkatan: ada huruf kapital atau angka, dan tidak semuanya kata umum."""
    kata = usul.split()
    if not kata or len(usul) > 60:
        return False
    if not any(c.isupper() or c.isdigit() for c in usul):
        return False
    return not all(k.lower().strip(".,-") in KATA_UMUM for k in kata)


def usulkan_istilah(ai, segmen, istilah=None):
    """Istilah baru yang diusulkan AI: hanya yang benar-benar ada di transkrip, belum ada di kamus,
    dan tampak seperti istilah khusus (lihat istilah_layak)."""
    istilah = baca_glosarium() if istilah is None else istilah
    transkrip = _transkrip(segmen)
    jawab = []
    for seg in bagi_segmen(segmen):  # rapat panjang: ditanyakan per bagian
        j = _json(ai.tanya(PERINTAH_ISTILAH, _transkrip(seg), json_saja=True)).get("istilah", [])
        jawab += j if isinstance(j, list) else []
    sudah = {k.lower() for i in istilah for k in [i.benar, *i.salah]}
    hasil = []
    for usul in jawab:
        usul = " ".join(str(usul).split())
        if (usul and istilah_layak(usul) and usul.lower() not in sudah and usul.lower() in transkrip.lower()
                and usul.lower() not in {h.lower() for h in hasil}):
            hasil.append(usul)
    return hasil[:BATAS_USULAN_ISTILAH]


PERINTAH_BAB = """Bagi rapat ini menjadi bab sesuai topik yang dibahas, berurutan dari awal sampai akhir.
Untuk rapat pendek cukup 2 sampai 4 bab; paling banyak 10 bab. Waktu setiap bab HARUS persis salah satu
waktu [mm:ss] yang ada di transkrip, yaitu kalimat pertama topik itu. Judul paling banyak 6 kata.
Ringkas satu kalimat. Jangan mengarang isi yang tidak ada di transkrip.
Jawab HANYA dengan JSON: {"bab": [{"waktu": "mm:ss", "judul": "...", "ringkas": "..."}]}"""
BATAS_BAB = 10


def buat_bab(ai, segmen, batal=None):
    """Bab rapat dari AI. Bab dengan waktu yang tidak ada di transkrip ditolak (AI kadang mengarang waktu)."""
    from notula.penyimpanan import Bab

    if not segmen:
        return []
    detik_dari_waktu = {}
    for s in segmen:
        detik_dari_waktu.setdefault(jam(s.mulai), s.mulai)
    bagian = bagi_segmen(segmen)
    # Rapat panjang: bab dicari per bagian; jatah bab dibagi rata supaya akhir rapat tetap punya bab
    jatah = max(2, BATAS_BAB // len(bagian))
    hasil, sudah = [], set()
    for seg in bagian:
        jawab = _json(ai.tanya(PERINTAH_BAB, _transkrip(seg), json_saja=True, batal=batal)).get("bab", [])
        dari_bagian = 0
        for b in jawab if isinstance(jawab, list) else []:
            if not isinstance(b, dict) or dari_bagian >= jatah:
                continue
            waktu = str(b.get("waktu", "")).strip().strip("[]")
            judul = " ".join(str(b.get("judul", "")).split())
            if waktu not in detik_dari_waktu or not judul or waktu in sudah:
                continue
            sudah.add(waktu)
            dari_bagian += 1
            hasil.append(Bab(detik_dari_waktu[waktu], judul[:80], " ".join(str(b.get("ringkas", "")).split())[:300]))
    return sorted(hasil, key=lambda b: b.mulai)[:BATAS_BAB]
