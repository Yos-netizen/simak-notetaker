# Kamus Istilah Notula

Terakhir diperbarui: 24-10-2026

| Istilah | Arti singkat |
|---|---|
| AVX2 | Fitur prosesor untuk menghitung banyak angka sekaligus. Dibutuhkan agar transkripsi di CPU cukup cepat. |
| Bluetooth Hands-Free | Mode earbuds saat mikrofonnya dipakai. Kualitas suara turun drastis supaya bisa dua arah. |
| API | "Pintu" bagi program untuk memakai layanan lain lewat internet secara otomatis, biasanya dibayar per pemakaian. |
| Clipboard | Tempat simpan sementara di Windows untuk hasil Copy, yang keluar lagi saat Paste (Ctrl+V). |
| Clustering (pengelompokan) | Menggabungkan potongan suara yang sidik suaranya mirip ke satu kelompok, satu kelompok untuk satu pembicara. |
| Commit | Titik simpan di git, seperti menandai halaman yang sudah final. Bisa kembali ke titik ini kapan saja. |
| Database (SQLite) | Lemari arsip berupa satu file (`notula.db`) yang menyimpan daftar rapat dan transkripnya secara rapi, sehingga bisa dicari dan tidak hilang saat aplikasi ditutup. |
| Diarization | Memisahkan rekaman per pembicara, seperti notulis yang menandai siapa yang sedang bicara. |
| Fork | Menyalin proyek orang lain lalu mengubahnya sendiri. |
| git | Pencatat riwayat perubahan file, seperti "track changes" untuk seluruh folder. |
| .gitignore | Daftar file yang sengaja tidak dicatat git, misalnya rekaman rapat dan model AI. |
| Jalur (track) | Satu aliran rekaman dari satu sumber suara, misalnya jalur mikrofon dan jalur audio sistem. |
| Halusinasi (AI) | Model menulis kalimat yang tidak pernah diucapkan, biasanya saat audio hening atau tidak jelas. |
| int8 | Cara memampatkan model supaya lebih ringan dan cepat di CPU, dengan sedikit pengorbanan ketelitian. |
| Level suara | Seberapa keras sinyal yang masuk, dari 0% (hening) sampai 100% (paling keras sebelum pecah). |
| Mute perangkat keras | Mikrofon dimatikan langsung oleh tombol di laptop, sehingga Windows tidak selalu tahu. |
| Modul | Satu file kode yang mengurus satu pekerjaan, misalnya `perekam.py` hanya mengurus perekaman. |
| Pemeriksa notulen | Program yang mengecek notulen secara otomatis: rujukan waktu ada di transkrip, PIC dan tenggat terisi, ejaan istilah benar, tanpa em dash. |
| Perintah (prompt) | Instruksi tertulis yang diberikan ke AI, berisi aturan dan format jawaban yang diminta. |
| pytest (tes otomatis) | Program yang menjalankan daftar pemeriksaan terhadap kode secara otomatis, seperti daftar cek sebelum pesawat terbang. |
| RAM | Meja kerja komputer. Makin luas, makin banyak pekerjaan yang bisa dibuka bersamaan. |
| Segmentasi | Memotong rekaman di titik-titik pergantian suara. |
| Sidik suara (speaker embedding) | "Sidik jari" berupa angka yang mewakili ciri khas suara seseorang, untuk membedakan satu orang dari yang lain. |
| Virtual environment (.venv) | Laci khusus berisi paket Python milik satu proyek, supaya tidak bercampur dengan proyek lain. |
| VAD (Voice Activity Detection) | Penyaring yang membuang bagian hening sebelum ditranskrip, seperti notulis yang hanya mencatat saat ada orang bicara. |
| WASAPI loopback | Cara Windows mengizinkan aplikasi merekam suara yang keluar dari speaker, misalnya suara peserta Zoom. |
| WER (Word Error Rate) | Persentase kata yang salah dibanding teks kunci. Makin kecil makin baik. |
| pywebview dan WebView2 | Bingkai jendela Windows yang menampilkan halaman web (HTML) sebagai aplikasi. WebView2 adalah mesin Microsoft Edge yang sudah ada di Windows 11. |
| Jembatan (bridge) | Penghubung antara tampilan (JavaScript) dan kode Python. Tombol di tampilan "menelepon" fungsi Python lewat jembatan ini, seperti resepsionis yang meneruskan permintaan ke bagian yang tepat. |
| Mode pratinjau | Tampilan Simak yang dibuka di browser dengan data contoh, tanpa database asli. Dipakai untuk menguji tampilan dengan cepat dan aman. |
| Antrean kerja | Daftar rapat yang menunggu diproses (transkrip, pisah pembicara, ringkasan), dikerjakan satu per satu seperti loket bank. Nomor antrean tersimpan di database, jadi tidak hilang saat aplikasi ditutup. |
| Petugas latar belakang (thread) | Bagian aplikasi yang bekerja diam-diam di belakang layar, sehingga tampilan tetap bisa dipakai selama proses berjalan. |
| Tertahan | Status proses yang berhenti sementara karena AI di laptop belum siap. Transkrip tetap tersimpan, dan ringkasan bisa dicoba lagi nanti. |
| Kata petunjuk (hotwords) | Daftar istilah dari kamus yang diberikan ke Whisper supaya kata khusus seperti "Bapa" atau "lembu tambun" ditulis benar. |
| Migrasi database | Memindahkan susunan database ke versi baru (menambah laci dan kolom) tanpa mengubah isi lama, seperti menambah laci di lemari arsip tanpa memindahkan map di dalamnya. |
| Versi database | Nomor yang tersimpan di dalam file database, supaya Simak tahu susunan mana yang sedang dipakai dan langkah apa yang masih perlu dijalankan. |
| Cadangan (backup) | Salinan utuh database yang dibuat otomatis sebelum migrasi, di `data/cadangan/`. Untuk kembali: tutup Simak, salin file cadangan menjadi `data/notula.db`. |
| Transaksi | Sekumpulan perubahan yang dijalankan sebagai satu paket: semuanya berhasil, atau semuanya dibatalkan. Tidak pernah setengah jadi. |
| Uji mutasi | Sengaja merusak kode sebentar untuk membuktikan bahwa tesnya benar-benar bisa GAGAL, lalu kode dipulihkan. |
| Bab rapat | Daftar bagian rapat yang dibuat AI, masing-masing dengan waktu mulai dan judul singkat. Diklik untuk melompat ke bagian itu di transkrip. |
| Token | Satuan teks yang dibaca AI, kira-kira 4 huruf. AI di laptop membaca paling banyak 8.192 token sekaligus. |
| Ringkasan bertahap | Cara meringkas rapat panjang: transkrip dibagi per bagian, tiap bagian dicatat, lalu catatannya digabung jadi satu notulen. |
| Pintasan (shortcut) | Ikon di Desktop atau menu Start untuk membuka aplikasi dengan klik dua kali. |
| Teks mengalir (streaming) | Jawaban AI tampil sedikit demi sedikit saat sedang ditulis, bukan menunggu semuanya selesai. |
| Memanaskan model | Memuat model AI ke memori lebih dulu sebelum dipakai, supaya jawaban pertama tidak menunggu lama. |
| Skala layar (DPI) | Pengaturan Windows yang memperbesar semua tulisan, misalnya 125%. Jendela 1280 titik di layar 125% hanya muat sekitar 1011 titik isi halaman. |
