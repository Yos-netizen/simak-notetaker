# Spesifikasi Simak dan Dasar Perhitungan Biaya

Dokumen ini merangkum apa yang dibuat, dengan apa dibuat, dan berapa biaya menjalankannya. Bisa diberikan kepada orang lain (atau AI lain) untuk menghitung biaya operasional. Dibuat 25-10-2026, untuk Simak versi 0.5f.

## 1. Ringkasan satu paragraf

Simak adalah aplikasi Windows pribadi untuk merekam rapat (suara mikrofon dan suara peserta Zoom, Meet, atau Teams, tanpa bot), membuat transkrip, memisahkan pembicara, lalu meringkasnya menjadi notulen. Semua proses berjalan di laptop pemakai. Tidak ada server, tidak ada akun, dan tidak ada langganan. Satu-satunya biaya yang mungkin timbul adalah AI awan, dan itu pilihan tambahan (Versi 2).

## 2. Istilah yang dicari

| Istilah | Artinya untuk Simak |
|---|---|
| **Repositori (repo)** | Folder kode dengan riwayat perubahannya. Simak sudah punya satu repo yang dikelola dengan git. Repo menjawab "apa kodenya", bukan "berapa biayanya". |
| **Spesifikasi** | Dokumen ini: apa yang dibuat dan kebutuhannya. |
| **Daftar komponen (BOM, bill of materials)** | Daftar semua bagian yang dipakai beserta lisensinya (bagian 4). Dipakai untuk menghitung biaya dan memeriksa hukum. |
| **TCO (total cost of ownership)** | Total biaya memiliki dan menjalankan aplikasi (bagian 6). |
| **Arsitektur** | Gambaran bagian-bagian dan hubungannya (bagian 3). |

Dokumen lain yang sudah ada di repo: `CATATAN-PROGRES.md` (riwayat kerja), `RENCANA-VERSI-1-24-10-2026.md` (rencana), `KAMUS-ISTILAH.md`, dan `Panduan-Pakai-Simak-25-10-2026.md`.

## 3. Arsitektur

```
Mikrofon + suara sistem  ->  Perekam (WAV)  ->  Antrean kerja (satu rapat sekaligus)
                                                  1. Transkrip   : faster-whisper, CPU
                                                  2. Pisah suara : sherpa-onnx, CPU
                                                  3. Ringkasan   : Ollama + Qwen 3.5 4B (GPU Intel Arc)
Tampilan: jendela pywebview (HTML, CSS, JavaScript) <-> jembatan Python <-> database SQLite
```

- Bahasa: Python 3.11 (3.260 baris kode aplikasi, 2.355 baris tes, 225 tes otomatis).
- Penyimpanan: satu file SQLite dan satu folder audio per rapat, semuanya di folder `data`.
- Jaringan: tidak dipakai saat berjalan. Alamat AI dikunci ke `localhost`.

## 4. Daftar komponen dan lisensi

Lisensi di bawah dari pengetahuan umum, bukan hasil pemeriksaan resmi. Periksa ulang sebelum Simak dibagikan ke orang lain.

| Komponen | Fungsi | Lisensi (perlu dicek) | Biaya |
|---|---|---|---|
| Python 3.11 | bahasa | PSF | gratis |
| pywebview 6.2.1 (memakai WebView2 bawaan Windows) | jendela | BSD-3 | gratis |
| faster-whisper 1.2.1, ctranslate2 4.8.3 | transkrip | MIT | gratis |
| Model Whisper large-v3-turbo (int8, 780 MB) | transkrip | MIT | gratis |
| sherpa-onnx 1.13.8, onnxruntime 1.31.0 (model suara 27 MB) | pisah pembicara | Apache-2.0 / MIT | gratis |
| Ollama 0.40 dan model Qwen 3.5 4B (sekitar 3,3 GB) | ringkasan | MIT dan Apache-2.0 | gratis |
| av (PyAV) 18.1.0 | impor dan padatkan audio | BSD, membawa FFmpeg (LGPL) | gratis |
| PyAudioWPatch 0.2.12.9 | rekam suara sistem | MIT | gratis |
| python-docx 1.2.0 | ekspor Word | MIT | gratis |
| numpy 2.4.6, pythonnet 3.2.1, PyYAML, tokenizers, huggingface_hub | pendukung | BSD / MIT / Apache-2.0 | gratis |
| Huruf Inter dan JetBrains Mono (disimpan di laptop) | tampilan | SIL OFL 1.1 | gratis |

Semua komponen gratis dan boleh dipakai untuk keperluan kerja. Tidak ada komponen berbayar.

## 5. Kebutuhan perangkat dan ukuran

| Hal | Angka |
|---|---|
| Sistem operasi | Windows 10 versi 1809 ke atas atau Windows 11, 64 bit |
| Ruang disk terpasang | sekitar 8,5 GB (Python 374 MB, model Whisper 0,8 GB, Ollama 3,1 GB, Qwen 3,3 GB) |
| Ruang disk per rapat 1 jam | 1,4 GB (WAV) atau sekitar 28 MB bila dipadatkan ke Opus |
| Memori (RAM) | cukup 16 GB; model AI memakai sekitar 3 GB saat meringkas |
| Prosesor | transkrip memakai CPU. Rapat 1 jam kira-kira 20 menit |
| Kartu grafis | tidak wajib. Intel Arc mempercepat ringkasan (sekitar 16 token per detik) |
| Internet | tidak diperlukan untuk memakai. Hanya untuk unduhan awal model |

## 6. Biaya operasional

### 6.1 Sekarang (semua di laptop)

| Pos | Biaya |
|---|---|
| Lisensi perangkat lunak | Rp 0 |
| Langganan atau akun | Rp 0 |
| Server atau hosting | Rp 0 |
| Listrik tambahan | kecil: beberapa puluh menit pemakaian CPU per rapat |
| Penyimpanan | gratis selama disk cukup. Padatkan audio lama untuk menghemat |

### 6.2 Bila memakai AI awan (pilihan; Gemini sudah tersedia sebagai penyedia, lihat `notula/penyedia.py`)

Perkiraan per rapat 1 jam: 40 ribu token masuk dan 6 ribu token keluar. Harga dari DeepSeek per 25-10-2026, kurs asumsi Rp 16.500 per dolar. Harga dan kurs berubah, jadi periksa lagi sebelum menghitung.

| Model | Harga per 1 juta token (masuk / keluar) | Per rapat | 20 rapat per bulan |
|---|---|---|---|
| DeepSeek V4 Flash | sekitar $0,14 / $0,28 | sekitar Rp 120 | sekitar Rp 2.500 |
| DeepSeek V4 Pro | $0,435 sampai $1,74 / $0,87 sampai $3,48 | Rp 380 sampai Rp 1.500 | Rp 7.600 sampai Rp 30.000 |

Rumus untuk memperkirakan sendiri:

```
biaya per rapat = (token masuk x harga masuk + token keluar x harga keluar) / 1.000.000
token masuk  = sekitar 650 per menit rapat (transkrip + perintah, beberapa kali panggil)
token keluar = sekitar 100 per menit rapat
```

### 6.3 Biaya yang belum dihitung (Versi 2 dan seterusnya)

- Tanda tangan digital pemasang (supaya Windows tidak memberi peringatan): sekitar ratusan dolar per tahun, tergantung penyedia.
- Waktu pengembangan dan pemeliharaan.
- Dukungan bila dipakai banyak orang.

## 7. Risiko dan batasan

- **Privasi:** mode lokal tidak mengirim apa pun keluar. AI awan mengirim transkrip ke penyedia, jadi rapat rahasia harus tetap lokal.
- **Mutu:** model 4B di laptop lebih lemah daripada model awan. Hasil selalu diperiksa otomatis dan perlu dibaca manusia.
- **Rapat panjang:** diringkas bertahap, jadi lebih lama (rapat 77 menit sekitar 15 menit).
- **Lisensi:** periksa ulang bagian 4 sebelum dibagikan atau dijual.

## 8. Cara memakai dokumen ini

Berikan dokumen ini beserta `requirements.txt` kepada orang atau AI yang menghitung. Pertanyaan yang bisa dijawab: berapa biaya per pengguna per bulan (6.2), berapa laptop yang dibutuhkan (5), dan apa saja yang perlu dilisensikan (4).
