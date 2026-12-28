# Catatan perubahan Simak

Setiap versi ditulis dengan bahasa sehari-hari dulu, lalu rincian teknis di bagian "Teknis".

## 0.17.0 (28-12-2026)

### Yang berubah, dengan bahasa awam

- **Tab Tanya.** Ajukan pertanyaan tentang satu rapat atau semua rapat. Jawabannya hanya diambil dari isi rapat, dan setiap jawaban punya tombol waktu yang membuka kalimat aslinya. Jawaban tanpa sumber diberi peringatan. Rapat Rahasia dijawab AI di laptop saja, dan dilewati saat mencari di semua rapat dengan AI awan.
- **Pencarian lebih pintar.** Mencari "anggaran konsumsi" kini menemukan rapat yang memuat kedua kata itu walau terpisah, termasuk di ringkasan. Pakai tanda kutip untuk frasa persis.
- **Simpan ke Obsidian.** Dari tombol Ekspor, catatan rapat ditulis ke folder vault: properti, tugas bercentang, dan transkrip yang bisa dilipat. Catatan yang sudah ada tidak ditimpa tanpa persetujuan.
- **Kirim ke Notion.** Membuat halaman baru di bawah halaman pilihan Anda, dengan tugas bercentang dan transkrip terlipat. Rapat Rahasia ditolak. Suara tidak pernah dikirim.
- **Perbaikan privasi:** teks rapat yang dihapus dulu masih tertinggal di dalam berkas database. Mulai versi ini isinya ikut dihapus. Rapat yang dihapus sebelum versi ini, dan cadangan database lama, tidak ikut dibersihkan.
- **Simak iOS (versi awal, belum dirilis)** di folder `ios/`: merekam, mengetik catatan, dan membagikan paket `.simak` ke Simak Windows.

### Teknis

- `Penyimpanan.cari` mencocokkan semua kata di judul, transkrip, dan ringkasan dalam satu lintasan `LIKE`. FTS5 dan embedding tidak dipakai: 350.000 kalimat tersaring dalam sekitar 0,2 detik di mesin uji, dan database tidak perlu migrasi.
- `notula/tanya.py`: potongan sekitar 700 huruf, BM25, paling banyak 8 sumber, rujukan `[S1]` yang tidak ada dibuang. Tanpa potongan yang cocok, AI tidak dipanggil.
- `notula/notion.py`: `Notion-Version` 2022-06-28, 100 blok per permintaan, 2000 huruf per teks, `Retry-After` untuk 429. Galat 5xx tidak diulang supaya isi tidak ganda. Token hanya di Credential Manager.
- `notula/catatan_md.py` untuk Obsidian; `notula/jembatan_integrasi.py` berisi API tampilannya. `PRAGMA secure_delete = ON`.
- Belum diuji dengan akun Notion, vault Obsidian, dan model AI sungguhan.

## 0.16.0 (13-12-2026)

### Yang berubah, dengan bahasa awam

- **Impor rekaman kini bisa membuka paket dari Simak Android.** Di HP kamu merekam rapat tatap muka dan mengetik catatan, lalu membagikan paket `.simak` lewat menu Bagikan (Quick Share, kabel USB, atau aplikasi lain). Di Simak Windows, pilih Impor rekaman lalu berkas `.simak` itu. Simak membuat rapat baru lengkap dengan catatan dan tanda momen yang kamu buat di HP, lalu memprosesnya seperti rekaman lain. Tidak ada server: paket hanya berpindah kalau kamu membagikannya.
- Tanda Rahasia dari HP ikut. Rapat yang ditandai Rahasia di HP tetap Rahasia di Simak Windows.
- Rekaman berformat OGG (Opus) juga bisa dipilih di Impor rekaman.
- Paket yang rusak, terlalu besar, atau dibuat oleh Simak yang lebih baru ditolak dengan pesan yang jelas. Paket yang sama tidak diimpor dua kali.
- **Aplikasi Android (versi awal, belum dirilis).** Folder `android/` berisi Simak Android 0.1.0: merekam dengan jeda, catatan ketik dan tanda momen, impor berkas suara, pemulihan rekaman yang terputus saat aplikasi dibuka lagi, tema dan warna aksen yang sama dengan Simak Windows, dan Bagikan paket. Aplikasi ini sengaja tidak punya izin internet. APK uji dibangun otomatis di GitHub.

### Teknis

- Modul baru `notula/paket_hp.py` (`baca_paket`, `salin_audio`) dan `Jembatan.impor_paket`. `impor_file` meneruskan berkas `.simak` ke sana. Paket dibaca tanpa diekstrak: nama berkas suara harus aman dan berakhiran yang didukung, ukuran suara paling banyak 2 GB, `rapat.json` paling banyak 4 MB, momen paling banyak 2000, catatan 500 huruf.
- Jenis `online` disimpan sebagai jalur `sistem.wav`; selain itu (termasuk kosong dan `campuran`, karena HP hanya punya satu jalur) sebagai `mikrofon.wav` dengan jenis `tatap_muka`. Catatan diketik menjadi momen `catatan` (sudah dikirim ke AI sebagai petunjuk bagian penting).
- Hasil uji coba merusak (`verify`): emoji terpotong (surrogat tunggal) di judul atau catatan dulu membuat impor gagal dengan galat dan meninggalkan rapat setengah jadi; JSON bersarang sangat dalam dulu menimbulkan `RecursionError`; tanggal ekstrem dulu menimbulkan `OverflowError`; dua rekaman berbeda dengan judul dan menit sama ditolak sebagai duplikat; batas `rapat.json` lebih kecil daripada paket sah terbesar. Semuanya diperbaiki dan diuji. Impor yang gagal di tengah jalan membuang rapat setengah jadi yang dibuatnya sendiri, dan paketnya tidak diubah.
- Android: pemotongan teks tidak lagi memecah emoji dan karakter kontrol dibuang (`Gudang.rapatkan`); pengujian serentak dan berkas sementara tertinggal ditambahkan (22 tes JVM).
- Format paket: `kontrak/paket-simak.md` dan contoh `kontrak/contoh/rapat.json`, diuji di `tests/test_paket_hp.py` dan `PaketSimakTest.kt`.
- Warna Android dibuat dari `gaya.css` oleh `pemasang/buat_token_android.py` (`TokenSimak.kt`); `tests/test_token_android.py` memastikan keduanya sama, urutan aksen sama dengan Windows, dan kontras tombol dan teks aksen tetap di atas 4,5 banding 1.
- Alur baru `.github/workflows/bangun-android.yml`: tes Python, tes JVM (`testDebugUnitTest`), APK debug, dan pemeriksaan bahwa APK tidak meminta izin internet.

## 0.15.2 (13-12-2026)

### Yang berubah, dengan bahasa awam

- **Ikon Simak di taskbar kini sama dengan ikon barunya.** Simak memasang ikon logo baru langsung ke jendelanya (jendela utama dan jendela mini), jadi tombol di taskbar, Alt+Tab, dan pojok jendela tidak lagi bergantung pada ikon lama yang tersimpan Windows.
- Pemasang meminta Windows memuat ulang ikon saat Simak dipasang, supaya pintasan di Desktop dan Start Menu ikut berganti.
- **Bila ikon lama masih tersisa:** ikon yang disematkan (pin) di taskbar menyimpan ikon lamanya. Lepas sematan (klik kanan, Lepas dari taskbar), buka Simak lagi, lalu sematkan ulang. Bila masih lama, jalankan `ie4uinit.exe -show` di jendela Perintah, lalu buka ulang Simak.

### Teknis

- `identitas.pasang_ikon_jendela(judul)`: mencari jendela berjudul itu, memuat `simak.ico` dengan ukuran besar dan kecil sesuai `GetSystemMetrics`, lalu mengirim `WM_SETICON`. Dipanggil dari `jalankan_simak.pasang_ikon` pada peristiwa `shown` dan `loaded` jendela utama dan mini. Tidak pernah melempar galat dan bernilai False di luar Windows.
- Alasan: `webview.start` tidak memberi ikon pada jendela WinForms, sehingga ikon jendela mengikuti ikon `Simak.exe` (atau Python bila dijalankan dari kode). Ikon sebuah exe juga di-cache Windows per berkas.
- `Simak.iss`: `ChangesAssociations=yes` agar pemasang memanggil `SHChangeNotify(SHCNE_ASSOCCHANGED)`. Tidak ada asosiasi berkas yang didaftarkan.
- Tes baru di `tests/test_identitas.py` (pemanggilan `WM_SETICON` dengan `user32` palsu, pemuatan dari jalankan_simak, direktif pemasang).

## 0.15.1 (06-12-2026)

### Yang berubah, dengan bahasa awam

- **Tombol rekam dekat judul.** Jeda, Stop dan simpan, dan tombol jendela mini kini satu baris dengan judul rapat di bagian atas layar rekam, dan tetap terlihat saat halaman digulir.
- **Jendela mini yang diciutkan jadi kotak kecil berisi logo Simak.** Titik di sudutnya merah saat merekam dan abu-abu saat dijeda. Waktu rekaman ada di tooltip.

### Teknis

- Kelas body `pil` diganti `mode-kotak` karena bentrok dengan kelas `.pil` untuk lencana. `UKURAN_PIL` menjadi 48 x 48.

## 0.15.0 (05-12-2026)

### Yang berubah, dengan bahasa awam

- **Keterangan mesin transkrip dan lamanya.** Di samping keterangan ringkasan kini tertulis transkrip dikerjakan oleh Deepgram (awan) atau Whisper (laptop), berapa lama, dan bila Deepgram gagal lalu dialihkan ke laptop. Sebelumnya hasil Deepgram salah ditulis sebagai Whisper.
- **Simak menebak nama pembicara.** Dari isi percakapan: orang dipersilakan bicara dengan menyebut namanya, terima kasih sesudah bicara, atau memperkenalkan diri. Tebakan muncul beserta kutipan buktinya, tidak pernah dipasang sendiri; Yos memilih Pakai atau Abaikan, atau minta Simak menebak ulang. Dihitung di laptop tanpa AI, aman untuk rapat Rahasia.
- **Peta pikiran pembicaraan.** Tab baru "Peta pikiran" menyusun topik rapat, siapa yang bicara, keputusan, dan tindak lanjut. Bisa disimpan sebagai gambar PNG atau teks Markdown. Tanpa AI tambahan.

### Teknis

- Database versi 7: tabel `tebakan_nama`. Cadangan otomatis sebelum migrasi.
- Modul baru `notula/tebak_nama.py` dan `notula/mindmap.py`; antrean mencatat `mesin_transkrip` dan `detik_transkrip`.
- Tes baru: `test_label_mesin`, `test_tebak_nama`, `test_tebakan_simpan`, `test_mindmap`.

## 0.14.0 (05-12-2026)

### Yang berubah, dengan bahasa awam

- **Transkrip lewat Deepgram** sebagai pilihan baru di Pengaturan > AI dan transkrip, bagian Transkrip suara. Deepgram hanya membuat transkrip; ringkasan tetap lewat penyedia ringkasan Simak. Kuncinya dimasukkan langsung di bagian itu, dan ada pilihan bahasa rapat (Indonesia atau Campur bahasa). Simak meminta Deepgram tidak menyimpan suara dan tidak memakainya melatih model. Rapat Rahasia tidak pernah dikirim, dan bila layanan gagal transkrip dikerjakan di laptop. Whisper di laptop tetap bawaan.
- **Perbaikan:** dua kolom kunci di Pengaturan tidak lagi bisa tertukar.
- **Keamanan:** bila layanan transkrip mengalihkan permintaan ke alamat lain, kunci tidak ikut terkirim (berlaku juga untuk Groq dan OpenAI).

### Teknis

- `TranskriptorDeepgram` di `notula/transkrip_awan.py` (Nova-3, `/v1/listen`, `smart_format`, `utterances`, `keyterm` dari glosarium, `mip_opt_out=true` selalu). `_PEMBUKA` dengan `_TanpaPengalihan` menolak redirect. `LAYANAN_SUARA` di `layanan.py`, pengaturan `bahasa_deepgram`.
- Tes baru `tests/test_deepgram.py` (server tiruan).

## 0.13.0 (01-12-2026)

### Yang berubah, dengan bahasa awam

- **Notifikasi kini datang atas nama Simak**, lengkap dengan ikon Simak. Sebelumnya notifikasi selesai tampil sebagai "Windows PowerShell". Pemasang 0.13.0 mendaftarkan identitas Simak untuk pintasan di Start dan Desktop. Aplikasi juga mendaftarkannya sendiri saat dibuka, jadi pemakai yang menjalankan Simak tanpa pemasang tetap mendapat nama dan ikon yang benar.
- **Judul rapat Rahasia tidak lagi muncul di notifikasi.** Notifikasi hanya berbunyi "Rapat bertanda Rahasia. Buka Simak untuk melihatnya." Notifikasi bisa tampil di layar yang dilihat orang lain, jadi judulnya disembunyikan.
- **Tombol "Uji notifikasi"** di Pengaturan > Umum, untuk memeriksa apakah Windows menampilkan notifikasi Simak (misalnya saat mode Jangan ganggu menyala).
- **Perbaikan:** judul rapat yang berisi tanda kutip atau karakter khusus tidak lagi memotong atau merusak teks notifikasi.

### Teknis

- Berkas baru `notula/identitas.py`: AUMID `YSB.OAA.Simak`, pendaftaran `HKCU\Software\Classes\AppUserModelId\<aumid>` (`DisplayName`, `IconUri`, `IconBackgroundColor`), dan `SetCurrentProcessExplicitAppUserModelID`. Semua fungsi tidak melempar galat dan bernilai False di luar Windows. Dipanggil dari `jalankan_simak.py` setelah `--cek-paket`.
- `Simak.iss`: `#define Aumid`, parameter `AppUserModelID` pada kedua pintasan, dan seksi `[Registry]` dengan `uninsdeletekey` agar pencopotan membersihkan registri.
- `beri_tahu_windows` tidak lagi menyisipkan judul ke baris perintah. Judul, isi, dan AUMID dikirim lewat variabel lingkungan `SIMAK_*`, skripnya lewat `-EncodedCommand`. Ini menutup celah injeksi PowerShell lewat judul rapat.
- `pemasang/buat_ikon.py` kini juga menghasilkan `notula/tampilan/simak-notifikasi.png` (256 px).
- Tes baru `tests/test_identitas.py`; tes registri dan shell32 sungguhan hanya berjalan di Windows dan memakai AUMID uji terpisah.
- Belum ada: notifikasi yang dikirim dari dalam proses Simak dan klik notifikasi yang membuka rapat (rencana tahap berikutnya).

## 0.12.0 (01-12-2026)

### Yang berubah, dengan bahasa awam

- **Tampilan lebih rapi dan lega.** Judul halaman memakai huruf serif (Lora) yang lebih besar, sudut kartu dan tombol lebih tegas, dan ruang antarbagian lebih lapang. Catatan biasa kini berlatar netral, dan aksen warna dipakai hemat: hanya untuk tombol utama, pilihan aktif, dan hal yang butuh tindakan.
- **Daftar tipe notulen lebih tenang.** Sembilan tombol oranye "Pilih tipe ini" menjadi tombol bergaris, dan label kategori memakai huruf biasa.
- **Judul halaman tidak lagi berupa sapaan.** Beranda menampilkan "Rapat", dan beranda kosong menampilkan "Belum ada rapat".
- **Perbaikan kalimat:** tanda titik dua yang nyasar di kotak penjelasan tipe, kalimat yang tersambung tanpa titik di Pengaturan, dan titik ganda pada catatan "Gemini gagal (...)." tidak muncul lagi.
- **Warna aksen bawaan kini biru**, tidak lagi oranye. Pilihan di Pengaturan > Tampilan: Biru, Teal, Indigo, Grafit, Amber, dan Oranye. Latar mode gelap kini grafit kebiruan, bukan hitam pekat. **Pilihanmu tidak diganti diam-diam:** Simak menyimpan pengaturan begitu ada yang pernah disimpan, jadi bila kamu sudah memakai oranye, warnanya tetap oranye sampai kamu memilih Biru sendiri. Yang pernah memilih Hijau tetap hijau (pilihan itu tidak ditawarkan lagi).
- Peringatan yang butuh tindakan (galat, mikrofon, disk hampir penuh) kini berlatar kuning, tidak lagi mengikuti warna aksen.
- Saran di halaman Perangkat ditandai titik kecil, bukan awalan "Saran:" atau "Info:".
- **Logo baru:** huruf S tulisan tangan putih di kotak teal. Berlaku untuk ikon aplikasi (`.exe`, pemasang, pintasan), ikon tab, dan logo di sisi samping. Ikon lama yang masih tampil di taskbar atau pintasan bisa tertahan beberapa saat oleh cache Windows; memulai ulang Explorer atau memasang ulang membereskannya.

### Teknis

- Huruf Lora (SIL OFL 1.1) dibundel di `notula/tampilan/huruf/`, dipakai lewat `--font-judul` hanya untuk `h1`.
- Token sudut: kartu 8, sedang 8, tombol 6, chip 4 px. Semua `border-radius` tertulis langsung diganti token. Padding dirapikan ke kelipatan 4. Bobot 800 dihapus, sebagian judul 700 menjadi 600, dan label kapital berjarak lebar dihapus.
- `.peringatan` kini netral; `.peringatan.penting` dipakai untuk galat, mikrofon, dan disk hampir penuh. `.pil` netral.
- Tema gelap: `--kertas` #080A0F, `--kartu` #10131A, `--isian` #161A23 (grafit kebiruan). Kontras dihitung dan diuji otomatis: semua pasangan teks lolos 4,5 banding 1 dan batas komponen lolos 3 banding 1.
- `AIGabungan._jatuh` membuang titik akhir alasan sebelum dibungkus tanda kurung (tes baru di `tests/test_penyedia.py`).
- Tes baru `tests/test_tampilan_huruf.py`: berkas huruf yang dirujuk CSS harus ada dan berlisensi, dan sudut harus memakai token.
- Logo: `simak-tanda.svg` jadi satu sumber. `pemasang/buat_ikon.py` kini menggambar SVG itu (kotak, lingkaran, dan path M/L/Q/Z) dengan numpy lalu menyusun `simak.ico` berukuran 16, 20, 24, 32, 40, 48, 64, 128, 256 (sebelumnya 16, 24, 32, 48, 64, 128, 256). Hasilnya diuji terhadap render Chromium (selisih rata-rata kurang dari 2,5 dari 255). Logo di aplikasi memuat `simak-tanda.svg` lewat `<img>`, tidak lagi gambar tertanam. `simak-tanda-garis.svg` kini versi satu warna tanpa kotak.
- `uji/pasang_pintasan.py` tidak lagi menggambar ikon sendiri dan tidak menimpa `simak.ico`.
- Aksen: bawaan di `:root` dan dasar gelap kini biru; `[data-aksen=...]` untuk teal, indigo, hitam (label Grafit), amber, oranye, dan hijau (hanya nilai lama). Token baru `--waspada` dan `--waspada-garis`. `DAFTAR_AKSEN` di `aplikasi.js` memuat enam pilihan; `jembatan.PILIHAN_TAMPILAN` tetap menerima `hijau` agar pengaturan lama tidak rusak. Cincin fokus yang tertulis oranye (sudah tertimpa `color-mix`) dihapus.
- Tes baru `tests/test_aksen.py` (19): kontras setiap aksen di mode terang dan gelap, kuning waspada tidak ikut aksen, dasar gelap terbaca, dan daftar pilihan di JavaScript, Python, dan CSS sama.
- Token ini perlu dicerminkan di Design System Simak.

## 0.11.0 (17-11-2026)

### Yang baru, dengan bahasa awam

- **Ringkasan bisa dikoreksi.** Bila ringkasan keliru, misalnya kegiatan 29 November sampai 20 Desember tetapi yang tercatat hanya 6 Desember, Anda tidak perlu membuatnya ulang dari awal. Ada dua cara:
  - **Sunting:** ubah teks ringkasan sendiri, langsung di layar.
  - **Koreksi dengan AI:** tulis apa yang salah dengan bahasa biasa. AI hanya memperbaiki bagian yang berkaitan, lalu Simak menampilkan perbandingan Sebelum dan Sesudah. Ringkasan baru disimpan hanya bila Anda menekan Terapkan.
- **Riwayat ringkasan.** Setiap kali ringkasan disunting, dikoreksi, atau dibuat ulang, versi sebelumnya disimpan (sampai 10 versi) dan bisa dikembalikan lewat tombol Riwayat. Suntingan Anda tidak hilang walau ringkasan dibuat ulang.
- **Rapat Rahasia tetap aman.** Koreksi dengan AI pada rapat Rahasia hanya memakai AI di laptop, tidak pernah AI awan.
- **Ringkasan lebih setia pada koreksi di tengah rapat.** Bila di tengah atau akhir rapat ada yang diralat (tanggal, angka, nama, keputusan), ringkasan sekarang memakai versi terakhir. Tanggal yang berupa rentang ditulis lengkap dari awal sampai akhir.

### Teknis

- Migrasi database v6: tabel `ringkasan_riwayat` (versi lama per rapat dan template, dibatasi 10, ikut terhapus bersama rapat) dan kolom `ringkasan.diubah`.
- `Penyimpanan`: `ubah_ringkasan`, `daftar_riwayat_ringkasan`, `ambil_riwayat_ringkasan`, `pulihkan_ringkasan`; `simpan_ringkasan` menyimpan versi lama ke riwayat dan mengosongkan `diubah`.
- `ringkasan.koreksi_ringkasan` mengirim ke AI hanya ringkasan saat ini ditambah kutipan transkrip yang relevan (`kutipan_relevan`, maksimal 40 kalimat), dan menghitung perubahan per baris (`ringkas_perubahan`). Hasil yang terlalu pendek (di bawah 50 persen panjang lama) atau tanpa perubahan ditolak.
- `Jembatan`: `sunting_ringkasan`, `riwayat_ringkasan`, `kembalikan_ringkasan`, `mulai_koreksi_ringkasan`, `status_koreksi_ringkasan`, `batalkan_koreksi_ringkasan`, `terapkan_koreksi_ringkasan`. Usulan koreksi dipegang di Python; yang disimpan saat Terapkan adalah usulan itu, bukan teks kiriman tampilan. Pemeriksa otomatis dijalankan lagi pada teks baru.
- `ATURAN_UMUM` (semua template) dan catatan per bagian (rapat panjang) mendapat aturan versi terakhir dan rentang tanggal lengkap.
- Tampilan: kotak koreksi (`#blokKoreksi`) digambar sendiri tanpa memanggil `gambarUtama()`, jadi isian lain tidak terhapus.
- Tes baru: `tests/test_koreksi_ringkasan.py` (24 tes).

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
