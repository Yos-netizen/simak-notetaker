# Rencana Layanan Awan (10-11-2026)

Status (10-11-2026): **B1 dan B5 sudah dikerjakan**, ditambah halaman Perangkat (baca laptop dan beri saran). Bagian A (Qwen) ditunda karena pemilik belum memakai Qwen. Sisanya masih usulan.

Tanda keyakinan: [Certain] terbukti dari kode atau dokumentasi resmi, [Likely] kesimpulan kuat, [Guessing] tebakan karena belum ada data pemakaian.

## Bagian A. Solusi alamat Qwen per workspace

### Masalah
- Alibaba Cloud mengganti alamat lama `dashscope-intl.aliyuncs.com` dengan alamat per workspace: `https://{ID-WORKSPACE}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1`. [Certain, dokumentasi resmi, dicek 10-11-2026]
- Kunci API terikat ke wilayah. Kunci Singapura hanya jalan di alamat Singapura. [Certain]
- Aturan Simak: satu alamat terkunci di kode per layanan (`layanan.py`). Alamat per pemakai tidak muat di aturan itu. [Certain]
- Jalan pintas "Layanan lain" memang bisa menampung alamat ini, tetapi kehilangan nama Qwen, model bawaan, dan catatan privasi. [Certain]

### Solusi: alamat dirakit di kode dari ID, bukan diketik pemakai
Pemakai hanya mengisi **ID workspace** (huruf kecil, angka, tanda hubung). Kode merakit alamat dari pola yang terkunci. Dengan begitu kunci tidak pernah bisa dikirim ke host lain lewat isian ID.

Perubahan:
1. `layanan.py`, entri `qwen`: tambah `alamat_pola` (pola di atas) dan `alamat_cadangan` (alamat lama, dipakai hanya bila ID kosong).
2. `layanan.py`: fungsi baru `id_ruang_kerja_valid(teks)` dengan pola `[a-z0-9][a-z0-9\-]{3,39}`. Titik, garis miring, titik dua, dan `@` ditolak, jadi tidak bisa menyuntikkan host lain.
3. `alamat_layanan(kode, atur)`: bila layanan punya `alamat_pola`, rakit dari `atur["id_ruang_kerja"][kode]`; bila kosong, pakai `alamat_cadangan`.
4. `pengaturan.py`: kunci baru `id_ruang_kerja: {}`.
5. `jembatan.py`: `atur_id_ruang_kerja(kode, id)`, meniru `atur_alamat_lainnya`. Mengganti ID **membatalkan persetujuan lama** dan memindahkan penyedia ke lokal bila sedang dipakai, karena data pindah tujuan.
6. `aplikasi.js` dan `pratinjau.js`: satu kolom "ID workspace" di kartu Qwen dengan petunjuk "Ada di Model Studio, wilayah Singapura. Kunci dan ID harus dari wilayah yang sama."
7. Pesan galat 401 dan 404 untuk Qwen menambah kalimat: "Periksa apakah kunci dan ID workspace dari wilayah yang sama."

Tes yang harus ada (fiktif, tanpa data asli):
- ID `abc-123` lolos; `evil.com/x`, `a.b`, `ab`, `A B`, `x@y` ditolak.
- Alamat hasil rakitan selalu berakhiran `.ap-southeast-1.maas.aliyuncs.com`.
- Ganti ID membatalkan persetujuan dan menjatuhkan penyedia ke lokal.
- Rapat Rahasia tetap tidak ke awan (aturan yang sudah ada, jangan dilemahkan).
- Mutasi pada pemeriksa ID, sesuai praktik proyek untuk logika keamanan.

Risiko dan batas:
- [Likely] Alamat lama berhenti bekerja pada waktu yang belum diumumkan di halaman yang saya baca. Karena itu alamat lama tetap sebagai cadangan, bukan dihapus.
- [Guessing] Wilayah lain (Beijing, Frankfurt, dan seterusnya) punya pola host berbeda. Rencana ini hanya Singapura. Wilayah lain lewat "Layanan lain".
- Biaya: kecil, sekitar 1 sampai 2 jam kerja plus tes. Hanya berguna bila Qwen benar dipakai. [Guessing] Saya tidak punya data siapa memakai apa.

## Bagian B. Kemungkinan update untuk mengoptimalkan pemakaian

Ukuran: **dampak** untuk pemakai, **biaya** pengerjaan. Semuanya mengikuti aturan proyek: tanpa kunci atau isi rapat di log, rapat Rahasia tidak ke awan, tidak mengubah pengaturan pemakai tanpa persetujuan.

### B1. Peringatan model usang, dengan pilihan ganti (SELESAI)
Masalah nyata hari ini: pemakai yang sudah menyimpan `gemini-2.5-flash` tetap memakainya, dan Google mengalihkannya diam-diam pada 1 Des 2026. [Certain]
- Tabel `MODEL_USANG` di kode: `{"gemini-2.5-flash": "gemini-3.6-flash", ...}`.
- Di Pengaturan, bila model tersimpan ada di tabel, tampil spanduk "Model ini sudah usang. Ganti ke X?" dengan tombol Ganti dan Biarkan.
- Tidak ada penggantian otomatis. Pilihan "Biarkan" diingat.
- Tes: spanduk muncul, ganti hanya setelah klik, "Biarkan" tidak muncul lagi.

### B2. Daftar model langsung dari layanan (dampak tinggi, biaya sedang)
Sekarang pemakai harus menyalin nama model dari situs. Nama model cepat berubah (tiga layanan berubah dalam satu pengecekan hari ini).
- Tombol "Lihat model tersedia" memanggil endpoint daftar model (`GET /models` untuk layanan berbentuk OpenAI, `/v1/models` untuk Claude, daftar model Gemini).
- Hanya mengirim kunci, tanpa isi rapat, hanya saat tombol ditekan (sama seperti tombol Uji).
- Hasil jadi pilihan di Pengaturan; nama yang tidak ada di daftar diberi tanda.
- [Likely] Semua layanan di daftar mendukung endpoint daftar model, tetapi saya belum memeriksa tiap layanan. Layanan yang tidak mendukung jatuh ke isian manual seperti sekarang.

### B3. Model bawaan dipisah ke berkas data (dampak sedang, biaya kecil)
- Pindahkan nama model bawaan dari `layanan.py` ke `notula/data/model-bawaan.json` dengan tanggal "dicek".
- Alamat dan aturan keamanan **tetap di kode**, tidak boleh pindah ke berkas yang bisa diubah dari luar.
- Manfaat: pembaruan nama model tidak menyentuh logika, diff lebih kecil, dan mudah diaudit.
- Ditunda sampai ada hosting: pembaruan otomatis dari internet. Itu sudah tercatat "Belum" di catatan progres.

### B4. Dua tingkat model: ringan dan utama (dampak sedang, biaya sedang)
- Tugas pendek (bab rapat, usulan istilah, pemeriksa) memakai model ringan; ringkasan utama memakai model utama.
- Contoh: OpenAI `gpt-6-luna` untuk ringan, `gpt-6.1-terra` untuk utama.
- [Guessing] Penghematan nyata tergantung porsi token tiap tugas. Ukur dulu dari `statistik` token yang sudah dicatat, jangan menebak.

### B5. Catatan pemakaian token per layanan (SELESAI, tanpa kolom harga)
- `statistik` sudah memuat `token_masuk` dan `token_keluar` per panggilan. Simpan per rapat dan tampilkan total per bulan per layanan.
- Tanpa harga bawaan di kode (harga berubah). Harga per juta token diisi pemakai bila mau melihat perkiraan biaya.
- Isi: hanya angka, tidak ada teks rapat. Perlu migrasi database (versi 5) dengan cadangan otomatis seperti yang sudah ada.

### B6. Pemeriksa kesehatan layanan (dampak sedang, biaya kecil)
- Perluas pemeriksa kesehatan (tahap 5f): kunci ada, alamat valid, model tidak ada di `MODEL_USANG`, sisa kuota Gemini (data `awan_istirahat` sudah ada).
- Tanpa permintaan jaringan kecuali pemakai menekan Uji.

### B7. Transkrip awan baru untuk OpenAI (dampak belum jelas, biaya sedang)
- Dokumen OpenAI kini menyebut `gpt-transcribe`, bukan `whisper-1`. [Certain] Bentuk permintaannya belum saya verifikasi. [Guessing] kemungkinan mirip.
- Jangan diubah sebelum diuji dengan kunci sungguhan. Ini suara rapat, jadi salah kirim lebih mahal dari salah ringkas.

### B8. Transkripsi bertahap saat merekam (dampak tinggi, biaya besar)
- Sudah ada di daftar "Belum". Inilah yang paling memangkas waktu tunggu setelah Stop untuk rapat panjang.
- Bukan bagian layanan awan, tetapi bila tujuannya mengoptimalkan pemakaian, ini kandidat terbesar. Perlu rencana tersendiri.

## Urutan yang disarankan

1. **B1** dahulu. Ada tenggat nyata (1 Des 2026) dan risikonya paling jelas.
2. **B2** setelah B1, supaya masalah nama model berhenti berulang.
3. **A (Qwen)** hanya bila Qwen benar dipakai. Kalau tidak, tunda sampai alamat lama dilaporkan gagal.
4. **B5** lalu **B4**: ukur dulu, baru optimalkan. Mengoptimalkan tanpa angka adalah tebakan.
5. **B3** dan **B6** kapan saja, kecil dan aman.
6. **B7** dan **B8** hanya setelah ada kunci sungguhan dan rencana terpisah.

## Yang perlu keputusan pemilik
- Apakah Qwen dipakai? Menentukan apakah Bagian A dikerjakan sekarang.
- Setuju B1 mengganti nama model hanya setelah klik pemakai (bukan otomatis)?
- Setuju migrasi database versi 5 untuk B5?
