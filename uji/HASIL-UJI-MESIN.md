# Hasil uji banding mesin transkrip

Catatan kerja di cabang `uji-mesin`. Hanya angka; teks transkrip tidak disimpan di sini.
Skrip: `uji/uji_mesin.py`. Laptop uji: Intel Core Ultra 7 155H (16 inti, 22 thread), GPU Intel Arc terpadu, NPU, RAM 15,5 GB.
Audio uji: bacaan Lukas 15, 209 detik, kunci 422 kata. Tiap mesin diukur dua kali di proses terpisah.
Penilaian WER: huruf besar, tanda baca, dan penanda waktu diabaikan; "Bapa" dan "Bapak" dianggap sama
(keputusan pemilik 11-11-2026: di rapat dipakai "Bapak", "Bapa" hanya saat membaca ayat).

## Tabel final (12-11-2026)

| Mesin | Waktu | Kecepatan | Muat model | WER | RAM puncak |
|---|---|---|---|---|---|
| faster-whisper CPU int8, beam 5, VAD (Simak sekarang) | 65,9 dtk | 3,2x | 1,2 dtk | **6,9%** | 1.263 MB |
| faster-whisper CPU int8, beam 1 (Mode cepat Simak) | 53,9 dtk | 3,9x | 2,0 dtk | 7,8% | 1.261 MB |
| whisper.cpp Vulkan (GPU Arc), q5_0, tanpa konteks + VAD | 35,8 dtk | 5,8x | sekitar 0 | 8,8% | 1.092 MB |
| OpenVINO CPU int8, beam 1 | 35,5 dtk | 5,9x | 2,1 dtk | 9,7% | 2.120 MB |
| OpenVINO CPU int8, beam 5 | 55,9 dtk | 3,7x | 1,8 dtk | 9,2% | 2.165 MB |
| **OpenVINO GPU (Arc) int8, beam 1** | **15,1 dtk** | **13,8x** | 8,1 dtk | 9,5% | 2.099 MB |
| OpenVINO NPU int8, beam 1, audio dipotong 25 dtk | 27,6 dtk | 7,6x | **173,7 dtk** (kompilasi pertama) | 10,7% | 4.312 MB |

Catatan:
- Kecepatan faster-whisper CPU berubah antar waktu (61 sampai 83 dtk di hari yang berbeda); kondisi daya dan suhu laptop berpengaruh. Angka tabel diukur dalam satu sesi yang sama.
- Waktu whisper.cpp memuat model termasuk di dalam waktu total (sekitar 1 sampai 2 dtk).
- OpenVINO GPU tidak mendukung beam 5 (galat "Not Implemented"). Hanya beam 1.
- OpenVINO tidak punya penyaring hening: Simak harus memotong bagian ucapan (VAD) sendiri.

## Hening diabaikan (rumus efisiensi)

Audio yang sama dengan 20 dtk hening disisipkan di 11 tempat (429 dtk, 51% hening):

| Mesin | Waktu | WER |
|---|---|---|
| faster-whisper dengan VAD | 70 dtk | 10,4% (sebelum penyetaraan Bapa/Bapak) |
| faster-whisper tanpa VAD | 149 dtk | 14,0% |
| whisper.cpp Vulkan q8_0 dengan VAD | 39 dtk | 13,5% (sebelum penyetaraan) |

Waktu transkrip mengikuti lama ucapan, bukan lama rekaman: waktu sekitar durasi ucapan dibagi kecepatan mesin.

## Pelajaran

- GPU Arc paling cepat lewat OpenVINO (4,4x dari Simak sekarang) dengan WER sekitar 2,6 poin lebih tinggi (sekitar 11 kata dari 422).
- whisper.cpp: wajib tanpa `-nt` (mode tanpa penanda waktu merusak transkrip), wajib `-mc 0` dan `--vad`, jangan `-bs 1`. q5_0 lebih baik dari q8_0 di sini. Tidak ada build Windows resmi; dibangun di GitHub Actions dari tag `v1.9.5` dengan `GGML_NATIVE=OFF`.
- OpenVINO 2026.4 butuh model bentuk stateful: pakai `OpenVINO/whisper-large-v3-turbo-int8-ov` (790 MB, MIT). Model komunitas bentuk lama gagal di GPU, CPU, dan NPU.
- GPU dan CPU berjalan bersamaan tidak layak: GPU melambat 40% (27 ke 38 dtk) karena berbagi memori dan prosesor.
- Opus 32 kbps tidak menaikkan WER (10,4% berbanding 10,7% untuk WAV asli, sebelum penyetaraan); Opus 64 kbps 11,4%. Selisih masih dalam batas noise.
- Sepertiga "kesalahan" awal (15 dari 45 kata) hanya beda ejaan Bapa/Bapak. Sisanya salah dengar sungguhan (frasa jarang, kata pendek yang hilang).

## Rapat nyata (rekaman FATHOM 10 menit, 12-11-2026; izin pemilik, hanya angka)

Audio 600 dtk: **62% ucapan (373 dtk), 38% hening (227 dtk)**, 30 potongan ucapan. Tidak ada teks kunci, jadi yang diukur
adalah kemiripan terhadap faster-whisper beam 5 (bukan WER asli). Teks tidak ditampilkan dan tidak disimpan.

| Mesin | Waktu | Kecepatan (terhadap 600 dtk) | Beda dari acuan |
|---|---|---|---|
| faster-whisper CPU beam 5 (Simak sekarang) | 133,0 dtk | 4,5x | acuan |
| faster-whisper CPU beam 1 | 114,3 dtk | 5,3x | 17,9% |
| whisper.cpp Vulkan q5_0 + VAD | 55,4 dtk | 10,8x | 15,5% |
| OpenVINO GPU beam 1, audio utuh (tanpa VAD) | 32,8 dtk | 18,3x | 20,4% |
| **OpenVINO GPU beam 1, hanya potongan ucapan (VAD oleh Simak)** | **23,5 dtk** | **25,5x** | **13,3%** |

- Pada percakapan, dua pengaturan dari model yang sama (beam 5 dan beam 1) sudah berbeda 17,9%. Jadi selisih 13 sampai 20% antar mesin termasuk wajar, dan angka ini tidak bisa menentukan mana yang paling tepat tanpa kunci.
- OpenVINO GPU wajib diberi hanya bagian ucapan: tanpa itu beda dari acuan naik (20,4%) dan hening ikut dikerjakan.
- Kolom "kata" untuk whisper.cpp tidak dipakai: keluarannya memuat penanda waktu yang ikut terhitung.

## WER sungguhan di rapat nyata (potongan 152 dtk, 99% ucapan, kunci 311 kata dikoreksi pemilik, 12-11-2026)

Draf kunci berasal dari faster-whisper beam 5 lalu dikoreksi manusia sambil mendengarkan. Hasilnya hanya angka.

| Mesin | WER | Ganti | Hilang | Tambah | Waktu | Kecepatan |
|---|---|---|---|---|---|---|
| faster-whisper CPU beam 1 (Mode cepat) | 5,5% | 14 | 2 | 1 | 44,6 dtk | 3,4x |
| OpenVINO CPU beam 1 | 6,1% | 13 | 2 | 4 | 26,9 dtk | 5,7x |
| faster-whisper CPU beam 5 (Simak sekarang) | 6,4% | 14 | 2 | 4 | 46,3 dtk | 3,3x |
| **OpenVINO GPU (Arc) beam 1** | **6,4%** | 14 | 2 | 4 | **10,3 dtk** | **14,7x** |
| whisper.cpp Vulkan q5_0 + VAD | 7,7% | 19 | 3 | 2 | 25,0 dtk | 6,1x |

- Semua mesin berada di 5,5 sampai 7,7%; selisih di bawah sekitar 2 poin (6 kata dari 311) belum bisa dibedakan dari kebetulan.
- OpenVINO GPU sama tepatnya dengan Simak sekarang pada potongan ini, dengan waktu 4,5 kali lebih singkat.
- Mode cepat (beam 1) faster-whisper tidak lebih buruk dari beam 5 di sini.
- Batasan: satu potongan, 311 kata. Draf kunci dari faster-whisper bisa menguntungkan mesin yang memakai model sama (OpenVINO turbo dan faster-whisper); whisper.cpp memakai model terkuantisasi q5_0 dan sedikit di belakang.

## Belum diuji

- Potongan rapat kedua dengan pembicara dan kondisi suara berbeda (untuk memastikan hasil di atas bukan kebetulan).
- Pass kedua selektif: GPU mentranskrip semua ucapan, lalu hanya bagian yang meragukan diulang di CPU beam 5.
- Cache kompilasi OpenVINO untuk NPU dan GPU (muat model pertama kali lama).
- Mesin selain Intel (AMD dan NVIDIA): hanya whisper.cpp Vulkan yang lintas vendor.
