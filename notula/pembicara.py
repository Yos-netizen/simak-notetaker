"""Pemisahan pembicara lokal: satu kalimat transkrip, satu sidik suara, lalu dikelompokkan.

Uji 1c (23-10-2026) menunjukkan pengelompokan bawaan sherpa-onnx gagal pada rekaman
dua orang, sedangkan sidik suara per kalimat Whisper memisahkan dengan benar 100%.
Kalimat yang terlalu pendek sidik suaranya kurang stabil, jadi tidak ikut membentuk
kelompok; kalimat itu ditempelkan ke kelompok yang paling mirip setelahnya.
"""

from dataclasses import replace
from pathlib import Path

import numpy as np

from notula import lokasi
from notula.perekam import NAMA_MIKROFON, NAMA_SISTEM, berkas_audio
from notula.transkripsi import LABEL_SISTEM, label_mikrofon
from notula.unduh import PESAN_BELUM_ADA, ModelBelumAda

MODEL_SIDIK_SUARA = lokasi.MODEL / "diarization" / "3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx"
LAJU = 16000
DURASI_MINIMAL = 1.0  # detik; kalimat lebih pendek tidak ikut membentuk kelompok
AMBANG_BAWAAN = 0.6  # kemiripan rata-rata minimal untuk digabung bila jumlah pembicara tidak diketahui

JENIS_ONLINE = "online"
JENIS_TATAP_MUKA = "tatap_muka"
JENIS_CAMPURAN = "campuran"


PORSI_MINIMAL = 0.03  # kelompok dengan lama bicara di bawah 3% dianggap sisa, bukan orang
SILUET_MINIMAL = 0.05  # di bawah ini pemisahan dianggap tidak meyakinkan
JUMLAH_MAKSIMAL_TEBAK = 8


def riwayat_gabung(sidik):
    """Penggabungan rata-rata bertahap, dihitung sekali.

    Mengembalikan {jumlah kelompok: daftar kelompok}, sehingga hasil untuk jumlah
    berapa pun bisa diambil tanpa menghitung ulang.
    """
    n = len(sidik)
    M = np.array(sidik) @ np.array(sidik).T
    np.fill_diagonal(M, -np.inf)
    ukuran = np.ones(n)
    aktif = np.ones(n, dtype=bool)
    anggota = {i: [i] for i in range(n)}
    riwayat = {n: [list(g) for g in anggota.values()]}
    for sisa in range(n - 1, 0, -1):
        X = np.where(aktif[:, None] & aktif[None, :], M, -np.inf)
        a, b = sorted(np.unravel_index(np.argmax(X), X.shape))
        baru = (ukuran[a] * M[a] + ukuran[b] * M[b]) / (ukuran[a] + ukuran[b])
        M[a, :] = baru
        M[:, a] = baru
        M[a, a] = -np.inf
        ukuran[a] += ukuran[b]
        aktif[b] = False
        anggota[a] += anggota.pop(b)
        riwayat[sisa] = [list(g) for g in anggota.values()]
    return riwayat


def _pusatkan(sidik):
    """Kurangi ciri yang sama di semua kalimat rekaman, misalnya warna kompresi Zoom."""
    v = np.array(sidik) - np.mean(sidik, axis=0)
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def _kelompok_bermakna(S, durasi, k, riwayat):
    """Ambil pemotongan yang menyisakan k kelompok bermakna; kelompok sisa (di bawah
    PORSI_MINIMAL lama bicara) diserap ke kelompok bermakna yang paling mirip."""
    n = len(durasi)
    batas = PORSI_MINIMAL * sum(durasi)
    for jumlah_potong in range(k, n + 1):
        kelompok = riwayat[jumlah_potong]
        besar = [g for g in kelompok if sum(durasi[i] for i in g) >= batas]
        if len(besar) >= k:
            break
    kecil = [g for g in kelompok if sum(durasi[i] for i in g) < batas]
    besar = [list(g) for g in besar]
    if not besar:
        return [sum(kelompok, [])]
    for g in kecil:
        tujuan = max(range(len(besar)), key=lambda j: float(S[np.ix_(g, besar[j])].mean()))
        besar[tujuan] += g
    while len(besar) > k:
        _, a, b = max((float(S[np.ix_(besar[a], besar[b])].mean()), a, b)
                      for a in range(len(besar)) for b in range(a + 1, len(besar)))
        besar[a] += besar.pop(b)
    return besar


def _siluet(S, nomor):
    """Seberapa rapi pemisahan: tinggi bila kalimat dekat dengan kelompoknya sendiri dan jauh dari yang lain."""
    D = 1 - S
    nomor = np.array(nomor)
    if len(set(nomor.tolist())) < 2:
        # Kelompok kecil bisa melebur semua (rapat panjang 77 menit, 25-10-2026): bukan pemisahan, nilai terendah
        return -1.0
    nilai = []
    for i in range(len(nomor)):
        sama = nomor == nomor[i]
        sama[i] = False
        if not sama.any():
            nilai.append(0.0)
            continue
        a = D[i, sama].mean()
        b = min(D[i, nomor == c].mean() for c in set(nomor.tolist()) if c != nomor[i])
        nilai.append((b - a) / max(a, b))
    return float(np.mean(nilai))


def _ke_nomor(kelompok, n):
    nomor = [0] * n
    for urutan, anggota in enumerate(sorted(kelompok, key=min)):
        for i in anggota:
            nomor[i] = urutan
    return nomor


def kelompokkan(sidik, jumlah=-1, ambang=AMBANG_BAWAAN, durasi=None):
    """Kelompokkan sidik suara menjadi pembicara. Nomor diurutkan menurut kemunculan pertama.

    Dua langkah (uji 24-10-2026 pada rekaman satu orang, PRK dua orang, dan Zoom empat orang):
    1. Bila jumlah tidak diketahui: cek dulu satu orang atau lebih tanpa dipusatkan. Bila
       dua kelompok terbaik masih mirip di atas `ambang`, dianggap satu orang. Langkah ini
       perlu karena pemusatan pada rekaman satu orang membesar-besarkan variasi kecil.
    2. Sidik dipusatkan, lalu dipilih pemotongan dengan kelompok bermakna; bila jumlah
       tidak diketahui, jumlah dipilih dengan nilai siluet tertinggi.
    """
    n = len(sidik)
    if n == 0:
        return []
    if n == 1 or jumlah == 1:
        return [0] * n
    durasi = list(durasi) if durasi is not None else [1.0] * n

    if jumlah <= 0:
        mentah = np.array(sidik) @ np.array(sidik).T
        a, b = riwayat_gabung(sidik)[2]
        if float(mentah[np.ix_(a, b)].mean()) >= ambang:
            return [0] * n

    pusat = _pusatkan(sidik)
    S = pusat @ pusat.T
    riwayat = riwayat_gabung(pusat)
    if jumlah > 0:
        return _ke_nomor(_kelompok_bermakna(S, durasi, min(jumlah, n), riwayat), n)

    calon = {k: _ke_nomor(_kelompok_bermakna(S, durasi, k, riwayat), n)
             for k in range(2, min(JUMLAH_MAKSIMAL_TEBAK, n - 1) + 1)}
    if not calon:
        return _ke_nomor(riwayat[2], n)
    skor = {k: _siluet(S, nomor) for k, nomor in calon.items()}
    terbaik = max(skor, key=skor.get)
    return calon[terbaik] if skor[terbaik] > SILUET_MINIMAL else [0] * n


class PemisahPembicara:
    def __init__(self, model=MODEL_SIDIK_SUARA):
        self.model = model
        self._ekstraktor = None
        self.sidik_label = {}  # {label: sidik rata-rata}, diisi label_jalur untuk disimpan pisahkan_rapat

    @property
    def ekstraktor(self):
        if self._ekstraktor is None:
            if not Path(self.model).exists():
                raise ModelBelumAda(PESAN_BELUM_ADA)
            import sherpa_onnx

            self._ekstraktor = sherpa_onnx.SpeakerEmbeddingExtractor(
                sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(self.model))
            )
        return self._ekstraktor

    def sidik_suara(self, sampel, mulai, selesai):
        potongan = sampel[int(mulai * LAJU):int(selesai * LAJU)]
        if len(potongan) < LAJU // 4:
            return None
        stream = self.ekstraktor.create_stream()
        stream.accept_waveform(LAJU, potongan)
        stream.input_finished()
        e = np.array(self.ekstraktor.compute(stream))
        return e / np.linalg.norm(e)

    def label_jalur(self, path_audio, segmen, jumlah=-1, nomor_awal=1):
        """Beri label 'Pembicara N' untuk setiap segmen satu jalur audio."""
        from faster_whisper import decode_audio

        if not segmen:
            return []
        sampel = decode_audio(str(path_audio), sampling_rate=LAJU)
        sidik = [self.sidik_suara(sampel, s.mulai, s.selesai) for s in segmen]
        inti = [i for i, s in enumerate(segmen) if sidik[i] is not None and s.selesai - s.mulai >= DURASI_MINIMAL]
        if not inti:  # semua kalimat pendek: pakai yang ada saja
            inti = [i for i in range(len(segmen)) if sidik[i] is not None]
        if not inti:
            return [f"Pembicara {nomor_awal}"] * len(segmen)

        nomor_inti = kelompokkan([sidik[i] for i in inti], jumlah,
                                 durasi=[segmen[i].selesai - segmen[i].mulai for i in inti])
        nomor = [None] * len(segmen)
        for i, n in zip(inti, nomor_inti):
            nomor[i] = n

        # Kalimat pendek: kelompok dengan rata-rata kemiripan tertinggi, atau ikut kalimat sebelumnya
        pusat = {}
        for i, n in zip(inti, nomor_inti):
            pusat.setdefault(n, []).append(sidik[i])
        pusat = {n: np.mean(v, axis=0) for n, v in pusat.items()}
        for i in range(len(segmen)):
            if nomor[i] is None:
                if sidik[i] is not None:
                    nomor[i] = max(pusat, key=lambda n: float(sidik[i] @ pusat[n]))
                else:
                    nomor[i] = nomor[i - 1] if i > 0 and nomor[i - 1] is not None else 0
        for n, v in pusat.items():
            norma = np.linalg.norm(v)
            if norma > 0:
                self.sidik_label[f"Pembicara {n + nomor_awal}"] = v / norma
        return [f"Pembicara {n + nomor_awal}" for n in nomor]

    def pisahkan_rapat(self, penyimpanan, rapat_id, jenis, jumlah=-1):
        """Beri label ulang segmen rapat sesuai jenis rapat, lalu simpan.

        online      jalur sistem dipisah, jalur mikrofon tetap berlabel pemilik laptop
        tatap_muka  jalur mikrofon dipisah, jalur sistem tidak diubah
        campuran    kedua jalur dipisah, penomoran berlanjut dari mikrofon ke sistem
        `jumlah` berlaku untuk jalur yang dipisah (online/tatap muka); pada campuran diabaikan.
        """
        rapat = penyimpanan.ambil_rapat(rapat_id)
        segmen = penyimpanan.ambil_segmen(rapat_id)
        jalur = {
            JENIS_ONLINE: ["sistem"],
            JENIS_TATAP_MUKA: ["mikrofon"],
            JENIS_CAMPURAN: ["mikrofon", "sistem"],
        }[jenis]
        file = {"mikrofon": berkas_audio(rapat.folder, NAMA_MIKROFON), "sistem": berkas_audio(rapat.folder, NAMA_SISTEM)}
        jumlah_jalur = jumlah if jenis != JENIS_CAMPURAN else -1

        label_baru = {}
        nomor_awal = 1
        self.sidik_label = {}
        for sumber in jalur:
            indeks = [i for i, s in enumerate(segmen) if s.sumber == sumber]
            if not indeks or not file[sumber].exists():
                continue
            label = self.label_jalur(file[sumber], [segmen[i] for i in indeks], jumlah_jalur, nomor_awal)
            label_baru.update(zip(indeks, label))
            nomor_awal += len(set(label))

        hasil = []
        for i, s in enumerate(segmen):
            if i in label_baru:
                hasil.append(replace(s, pembicara=label_baru[i]))
            else:  # jalur yang tidak dipisah kembali ke label bawaannya
                hasil.append(replace(s, pembicara=label_mikrofon() if s.sumber == "mikrofon" else LABEL_SISTEM))
        penyimpanan.simpan_segmen(rapat_id, hasil)
        penyimpanan.simpan_sidik(rapat_id, self.sidik_label)
        return hasil
