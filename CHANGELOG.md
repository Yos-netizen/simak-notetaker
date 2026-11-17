# Catatan perubahan Simak

Setiap versi ditulis dengan bahasa sehari-hari dulu, lalu rincian teknis di bagian "Teknis".

## 0.10.1 (17-11-2026)

### Yang diperbaiki, dengan bahasa awam

- **Kunci API tidak lagi hilang saat ditempel.** Selama model mesin cepat atau Uji kecepatan berjalan, halaman Pengaturan digambar ulang tiap detik dan itu menghapus apa yang sedang diketik atau ditempel di kolom lain, misalnya kunci Groq. Sekarang hanya blok Mesin transkrip yang diperbarui, jadi kolom lain tidak tersentuh.

### Teknis

- Blok mesin diberi `id="blokMesin"`; pemantauan unduhan dan uji memperbarui hanya blok itu (`outerHTML`), tidak memanggil `gambarUtama()`.

## 0.10.0 (12-11-2026)

### Yang baru, dengan bahasa awam

- **Rekaman tidak lagi berupa WAV yang besar.** Suara langsung disimpan dalam format Opus yang ringan: sekitar 14 MB per jam per jalur, dibanding sekitar 690 MB per jam untuk WAV mikrofon stereo. Hasil transkrip, pemutaran, dan pemisahan pembicara tetap sama karena semuanya sudah bisa membaca Opus. Tombol Padatkan hanya dibutuhkan untuk rapat lama yang masih berupa WAV.
- **Perkiraan jam rekaman di halaman Pengaturan menyesuaikan** dengan ukuran Opus. Peringatan ruang disk tetap muncul bila sisa kurang dari 1 GB.
- **Rekaman yang terputus tetap bisa diselamatkan.** Bila Simak atau laptop mati mendadak, bagian yang sudah tersimpan terbaca sampai sekitar satu detik terakhir.
- **Pilihan mesin transkrip di Pengaturan > AI dan transkrip.** Standar (CPU, seperti sekarang), Otomatis, atau Cepat (GPU Intel). Pada uji di rapat nyata, mode Cepat sekitar 4,5 kali lebih cepat dengan ketepatan setara. Bawaan tetap Standar, dan bila mesin cepat tidak siap atau gagal, Simak otomatis kembali ke Standar.
- **Unduh model mesin cepat dari dalam Simak** (sekitar 828 MB, dari huggingface.co), hanya setelah Anda menekan Unduh, dan bisa dilanjutkan bila terputus.
- Mesin cepat hanya muncul sebagai pilihan yang bisa dipakai di laptop dengan GPU Intel. Di laptop lain Simak tetap memakai Standar.
- **Tombol Uji kecepatan.** Membandingkan Standar dan Cepat di laptop Anda memakai potongan ucapan dari rekaman terbaru. Hanya angka yang ditampilkan (waktu, kelipatan kecepatan, dan seberapa banyak kata yang berbeda); tidak ada yang dikirim keluar.
- **Pilihan saat memasang.** Pemasang menawarkan Standar (lebih ringan) atau Lengkap (menambah sekitar 260 MB untuk mesin cepat). Model mesin cepat tidak ikut di pemasang: diunduh nanti dari dalam Simak, hanya bila Anda mau.

### Teknis

- `PenulisOpus` (perekam.py) menulis Ogg/Opus mono 48 kHz, 32 kbps lewat PyAV di utas terpisah; callback audio hanya mengantre data. `PenulisJalur` memilih Opus bila path berakhiran `.ogg`.
- Bawaan Opus; pengaturan tersembunyi `rekam_wav: true` mengembalikan WAV mentah. Bila pemadat Opus tidak bisa dibuka, perekam otomatis memakai WAV.
- Pemulihan rekaman terputus membaca `.ogg` (`perbaiki_opus`) selain memperbaiki kepala `.wav`. `hapus_rapat_kosong` ikut membuang `.ogg` yang hanya berisi kepala file.
- Nama logis `mikrofon.wav` dan `sistem.wav` tidak berubah; `berkas_audio` memilih `.ogg` bila WAV tidak ada.
- `Simak.spec` membungkus OpenVINO bila ada di lingkungan pembangun (`SIMAK_TANPA_OPENVINO=1` membangun edisi ringkas). `Simak.iss` memisahkan folder `_internal\openvino*` sebagai komponen pilihan, ditemukan saat kompilasi; tanpa OpenVINO di hasil bungkus, pilihan komponen tidak muncul. `ISCC /DUJI` membuat pemasang uji dengan identitas dan folder sendiri.
- `mesin_openvino.paket_terpasang` benar-benar mencoba memuat paketnya (termasuk menangkap `SystemExit` dari paket OpenVINO tanpa pustaka), karena di edisi Standar kode Python paketnya tetap ikut terbungkus.
- `--cek-paket` ikut memeriksa OpenVINO (perangkat, memuat model, memuat di GPU) bila komponennya terpasang.
- `notula/banding_mesin.py`: potongan ucapan 45 detik dari rekaman terbaru, diukur di Standar dan Cepat, dilaporkan sebagai angka saja.
- `notula/mesin_openvino.py`: OpenVINO GenAI (Whisper large-v3-turbo int8, MIT, versi dikunci) dengan VAD Silero dari faster-whisper; potongan ucapan paling lama 28 detik, hanya beam 1 di GPU.
- `Transkriptor._mesin_cepat` memilih mesin lewat pengaturan `mesin_transkrip` (`cpu`, `otomatis`, `openvino-gpu`).
- `Jembatan.info_mesin`, `pilih_mesin`, `mulai_unduh_mesin`, `status_unduh_mesin`, `batal_unduh_mesin`; `unduh.Pengunduh` menerima fungsi `daftar` sendiri.

## 0.9.0 (10-11-2026)

### Yang baru, dengan bahasa awam

- **Pilihan tipe notulen jadi 10**, masing-masing dengan penjelasan "biasanya untuk apa". Di halaman rapat ada tombol "Semua tipe notulen" yang menampilkan daftar lengkapnya. Lima tipe baru: rapat pengambilan keputusan, evaluasi dan retrospektif, curah gagasan, pertemuan dengan mitra atau donatur, dan seminar atau pelatihan.
- **Halaman baru Pengaturan > Perangkat.** Simak membaca RAM, prosesor, kartu grafis, dan sisa disk laptop Anda, lalu memberi saran. Saran tidak mengubah apa pun sebelum Anda menekan tombolnya.
- **Catatan pemakaian AI per bulan.** Simak mencatat berapa banyak dan seberapa cepat AI bekerja, baik di laptop maupun di layanan awan. Yang dicatat hanya angka, tidak ada isi rapat. Dari sini Simak bisa menunjukkan kecepatan AI yang sebenarnya di laptop Anda.
- **Peringatan model Gemini lama.** Kalau Anda masih memakai model Gemini yang sudah dihentikan Google, muncul kotak dengan tombol Ganti atau Biarkan. Simak tidak pernah menggantinya sendiri.
- **Nama model bawaan layanan awan diperbarui** (Gemini, OpenAI, DeepSeek) sesuai dokumentasi resmi masing-masing.
- **Tipe notulen donatur lebih teliti.** Dalam uji dengan AI sungguhan, angka bantuan donatur sempat hilang dan ditulis "tidak disebut". Sekarang janji yang masih bersyarat tetap dicatat, dengan label seberapa pasti.

### Sebelum memasang, perhatikan

- **Susunan data Anda berubah (database versi 5).** Salinan cadangan dibuat otomatis lebih dulu. Setelah itu, Simak versi lama tidak bisa membuka data ini. Kalau ingin bisa kembali ke versi lama, buat cadangan sendiri dulu: Pengaturan > Penyimpanan > Buat cadangan.
- Pemasang belum bertanda tangan digital, jadi Windows menampilkan peringatan SmartScreen. Tekan "More info", lalu "Run anyway".
- Data rapat Anda ada di `%LOCALAPPDATA%\Simak` dan tidak dihapus oleh pemasang.

### Teknis

- Database naik ke versi 5: tabel `pemakaian` (rapat yang dihapus tidak menghapus catatan pemakaian). Cadangan otomatis dibuat sebelum migrasi.
- Modul baru: `notula/perangkat.py` (RAM, CPU, GPU, disk, dan saran) dan `notula/pemakaian.py` (pembungkus yang mencatat token dan detik tiap panggilan AI).
- `MODEL_USANG` di `notula/layanan.py` memuat hanya model yang terbukti usang dari dokumentasi resmi (saat ini `gemini-2.5-flash`).
- Tipe notulen berupa berkas Markdown di `konfigurasi/template/` dengan kunci keterangan baru `kategori` dan `cocok_untuk`.
- Uji tipe notulen dengan AI sungguhan: `uji/uji_tipe_notulen.py` memakai skenario fiktif `uji/skenario_fiktif.py`.
- Nomor versi dijaga sama di `notula/jembatan.py`, `pemasang/Simak.iss`, dan `notula/tampilan/pratinjau.js` oleh `tests/test_versi.py`.
- Pemasang dibangun otomatis di GitHub (`.github/workflows/bangun-exe.yml`), tanpa tanda tangan digital.
