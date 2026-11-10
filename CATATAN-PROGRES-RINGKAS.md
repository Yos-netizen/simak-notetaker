# Catatan Progres (ringkas)

## Status
Simak versi 0.8.x: aplikasi desktop Windows untuk merekam rapat tanpa bot, membuat transkrip,
memisahkan pembicara, dan meringkas. Semua bisa berjalan di laptop; layanan awan bersifat pilihan.
Fitur: rekam dua jalur (mikrofon dan suara sistem), impor rekaman, transkrip (Whisper lokal atau
awan), pemisahan pembicara, ringkasan bertahap untuk rapat panjang, bab rapat, kamus istilah,
salin dan ekspor notulen lengkap dengan pemeriksaan nama, cadangan data, tema dan pengaturan tampilan.

## Keputusan desain
- Tampilan: pywebview + WebView2, tanpa kerangka kerja; satu berkas JS, satu CSS, token warna.
- Transkrip: faster-whisper large-v3-turbo int8 di CPU, 8 thread; Mode cepat (beam 1) opsional.
- Pemisah pembicara: sherpa-onnx (CAM++); sidik suara disimpan untuk saran nama (hanya saran).
- Ringkasan: Ollama (lokal) atau layanan awan (Gemini, OpenAI, DeepSeek, Qwen, OpenRouter, Groq,
  Mistral, Claude, alamat sendiri); awan gagal berarti pindah ke lokal, tidak sebaliknya.
- Privasi: rapat bertanda Rahasia tidak pernah ke awan; kunci layanan di Windows Credential Manager;
  persetujuan privasi per layanan, terpisah untuk suara; alamat layanan dikunci di kode.
- Data: SQLite dengan migrasi berversi (versi 5) dan cadangan otomatis sebelum migrasi.
- Pemasangan: PyInstaller + Inno Setup, per pengguna, tanpa tanda tangan digital.
- Perangkat: Pengaturan > Perangkat membaca RAM, CPU, GPU, disk, dan kecepatan nyata AI laptop, lalu memberi saran.
  Hanya membaca; saran baru berlaku bila tombolnya ditekan. Ambang saran adalah aturan praktis, belum diuji di banyak laptop.
- Pemakaian AI: tabel `pemakaian` (hanya angka dan nama model) dicatat tiap panggilan AI, laptop atau awan.
- Model usang: tabel `MODEL_USANG` di layanan.py memunculkan spanduk Ganti atau Biarkan; tidak pernah mengganti sendiri.
- Tipe notulen: 10 tipe berupa berkas Markdown dengan kategori dan 'cocok untuk'; katalog di halaman rapat.
  Hasil AI untuk 5 tipe baru belum diuji dengan model sungguhan (Ollama tidak ada di sesi cloud).
  Uji di laptop: `uji\\uji_tipe_notulen.py` memakai skenario fiktif `uji\\skenario_fiktif.py` (tanpa rekaman, tanpa awan).
- Kualitas: tes otomatis (sekitar 382, dihitung dari 341 + 41 tes baru), mutasi untuk logika keamanan, pemeriksaan kontras warna.

## Daftar tugas
Selesai: tahap 1 sampai 5 (rekam, transkrip, pisah, ringkas, antarmuka), layanan awan, cadangan,
 saran nama, salin notulen lengkap, gaya tampilan.
Belum: uji dengan kunci layanan sungguhan, transkripsi bertahap saat merekam, cek pembaruan
 (butuh alamat hosting), uji di laptop lain, tanda tangan digital pemasang.
