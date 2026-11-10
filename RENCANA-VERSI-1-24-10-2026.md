# Rencana Versi 1 Notula (24-10-2026)

Tujuan: aplikasi pribadi yang dipakai pemilik sehari-hari, dengan tampilan baru sesuai mockup v9, berjalan penuh di laptop (tanpa AI awan).

Status: **menunggu persetujuan pemilik**. Belum ada kode yang ditulis.

## Prinsip

- Tampilan baru dibuat dengan HTML, CSS, dan JavaScript biasa, tanpa alat build dan tanpa internet (semua file ada di laptop).
- Jendela memakai pywebview + WebView2 (WebView2 versi 155 sudah terpasang di Windows).
- Kode Python yang sudah lulus (rekam, transkrip, pembicara, ringkasan, pemeriksa) dipakai ulang, tidak ditulis ulang.
- Tampilan lama (PySide6) tetap ada sampai tampilan baru lulus uji. Menghapusnya nanti minta izin dulu.
- Setiap tahap: tes pytest, uji di layar, ringkasan LULUS atau GAGAL, commit.

## Cara saya menguji tampilan

Tampilan bisa dibuka dalam **mode pratinjau** di browser bawaan aplikasi Claude (alamat localhost), dengan jembatan palsu berisi data contoh. Dengan begitu saya bisa mengklik dan memotret layar sendiri, tanpa akun. Setelah itu baru diuji di jendela aplikasi sungguhan dengan data asli.

## Tahapan

### Tahap 5a: Kerangka tampilan web (fondasi)
- Jendela pywebview tanpa bingkai Windows, dengan bilah judul sendiri dan tombol bulat ala Apple di kanan
- Panel kiri (bisa dikecilkan), daftar rapat dari database, Pengaturan di bawah
- Halaman rapat hanya baca: ringkasan, transkrip (buka-tutup dengan klik), pembicara
- Jembatan Python dan JavaScript (`notula/jembatan.py`)
- Uji: pytest jembatan, pratinjau di browser bawaan, buka rapat lama dari database asli

### Tahap 5b: Database versi baru
- Nomor versi database dan migrasi otomatis (cadangan file database dibuat dulu sebelum diubah)
- Tabel baru: momen ditandai, bab rapat, status centang tindak lanjut, tanda rapat rahasia
- Uji: pytest migrasi dari database lama ke baru, data lama tidak hilang

### Tahap 5c: Antrean kerja dan proses otomatis
- Setelah Stop: transkrip, lalu pisah pembicara, lalu ringkasan, berjalan sendiri berurutan
- Kemajuan tampil di layar proses dan titik status di panel kiri
- Bila aplikasi ditutup di tengah proses, dilanjutkan saat dibuka lagi
- Uji: pytest antrean (berurutan, lanjut setelah mati, batal), rapat contoh diproses penuh

### Tahap 5d: Merekam dari tampilan baru
- Pengingat persetujuan, timer, dua meter suara, peringatan mikrofon tanpa ucapan
- Tandai momen dan catatan cepat (tersimpan dengan waktunya)
- Jendela mini yang selalu di atas Zoom
- Uji: rekam 1 menit dengan tanda, cek waktu tanda cocok dengan rekaman

### Tahap 5e: Ringkasan lengkap
- Pilihan template dengan "disarankan", bab rapat dari AI dengan waktu, centang tindak lanjut
- Teks ringkasan muncul langsung saat AI menulis
- Momen ditandai ikut dikirim ke AI sebagai petunjuk penting
- Usulan istilah, salin untuk AI lain, pemeriksa notulen
- Uji: pytest bab dan momen, ringkasan rapat contoh, pemeriksa tetap bisa GAGAL

### Tahap 5f: Pemeriksa kesehatan, pesan gagal, sambutan pertama kali
- Cek: Ollama hidup, model ada, mikrofon ada, sisa disk, internet
- Pesan gagal sesuai mockup, proses tertahan di langkah ringkasan tanpa kehilangan transkrip
- Sambutan 4 langkah: nama, coba mikrofon, unduh model lewat Ollama, privasi
- Uji: matikan Ollama, cabut mikrofon, isi nama baru; semua pesan muncul dengan benar

### Tahap 5g: Impor dan ekspor
- Impor mp3, m4a, wav, mp4 (dibuka dengan paket `av` yang sudah terpasang, tanpa unduhan tambahan)
- Ekspor DOCX dan Markdown dengan nama `Notulen-Judul-DD-MM-YYYY`
- Kelola rapat: ganti judul, hapus rapat, hapus audio saja
- Uji: impor rekaman Fathom, ekspor lalu buka di Word

### Tahap 5h: Pengaturan lengkap dan pencarian
- Bagian Umum, Rekaman, Transkripsi, AI (hanya AI di laptop), Kamus dan template, Privasi
- Kelola kamus di dalam aplikasi, hapus audio otomatis
- Cari rapat berdasarkan judul, nama, atau isi transkrip
- Uji: setiap pengaturan tersimpan dan berpengaruh

### Tahap 5i: Uji besar dan serah terima
- Uji Zoom ujung ke ujung 5 menit
- Uji ketahanan rekaman 60 menit (memori, ukuran file, tidak terputus)
- Ringkasan rapat panjang (4e) diuji pada rapat Fathom 77 menit
- Ikon pintasan di desktop, PANDUAN-PAKAI.md
- Tampilan lama dihapus (dengan izin)

## Yang tidak masuk Versi 1 (Versi 2)

AI awan (Claude, OpenAI, Gemini, OpenRouter) dan kunci di Credential Manager, pemasang dan pembaruan, mode gelap, tanda tangan digital, cek nama dan aspek hukum untuk umum, Android.

## File baru (perkiraan, dirinci lagi di awal setiap tahap)

- `notula/jembatan.py`, `notula/antrean.py`, `notula/kesehatan.py`, `notula/impor.py`, `notula/ekspor.py`
- `notula/tampilan/index.html`, `gaya.css`, `aplikasi.js`, `pratinjau.js` (jembatan palsu)
- `jalankan_notula_web.py`
- Tes: `tests/test_jembatan.py`, `test_antrean.py`, `test_kesehatan.py`, `test_impor.py`, `test_ekspor.py`, `test_migrasi.py`

## Akses jaringan yang dibutuhkan (minta izin terpisah)

1. Tahap 5a: `pip install pywebview` dari pypi.org (beserta paket pendukungnya untuk Windows). Ukuran pastinya saya sebutkan sebelum memasang.
2. Opsional: huruf Plus Jakarta Sans (lisensi OFL, gratis) disimpan di laptop supaya tampilan tidak butuh internet.
3. Tahap 5i: model Whisper large-v3 (sekitar 3 GB) untuk uji WER medium dibanding large-v3.
