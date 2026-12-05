# Panduan Pakai Simak

Simak merekam rapat tanpa bot, membuat transkrip, lalu meringkasnya. Semua berjalan di laptop ini: rekaman, transkrip, dan ringkasan tidak dikirim ke internet.

## Memasang Simak di laptop lain

1. Jalankan `Simak-Setup-0.5.exe`. Windows menampilkan layar biru SmartScreen karena pemasang belum bertanda tangan digital: tekan **More info**, lalu **Run anyway**.
2. Simak dipasang untuk pengguna itu saja (tanpa administrator) dan membuat pintasan di menu Start. Pintasan Desktop bisa dicentang saat memasang.
3. Saat pertama dibuka, tekan **Unduh sekarang** di Beranda untuk mengunduh model suara (sekitar 845 MB, sekali saja). Tidak ada yang diunduh sebelum tombol itu ditekan.
4. Untuk ringkasan: pasang Ollama dari ollama.com, atau masukkan kunci Gemini milik sendiri di Pengaturan.
5. Menghapus Simak lewat Settings, Apps tidak menghapus rekaman, transkrip, dan model di `%LOCALAPPDATA%\Simak`.

## Membuka Simak

Klik dua kali ikon **Simak** di Desktop, atau cari "Simak" di menu Start.

Saat pertama kali dibuka, Simak menampilkan sambutan dua langkah:
1. Isi nama Anda. Nama ini menjadi label suara Anda di transkrip.
2. Coba mikrofon. Bicaralah sebentar sampai muncul "Mikrofon siap".

## Ukuran tampilan dan Beranda

- **Ctrl +** dan **Ctrl −** memperbesar atau memperkecil seluruh tampilan (75% sampai 150%); **Ctrl 0** kembali ke 100%. Bisa juga Ctrl sambil memutar roda mouse, atau tombol − 100% + di kanan atas dekat tombol jendela. Ukuran yang dipilih diingat.
- **Mode terang atau gelap**: tombol bulan atau matahari di kanan atas, atau Pengaturan, Tampilan (Terang, Gelap, Ikuti Windows).
- Klik **ikon Simak** di kiri atas untuk membuka **Beranda**: **Perlu perhatian** (rapat tertahan, gagal, atau baru selesai dan belum dibuka) dan **Terbaru** (rapat terakhir dengan satu kalimat isinya). Di halaman Pengaturan, panel kiri berisi bagian-bagian pengaturan; klik **Simak** untuk kembali.
- **Klik kanan** rapat di daftar kiri untuk Buka, Ganti judul, Ekspor, Buka folder audio, atau Hapus.

## Merekam rapat

1. Tekan **Rekam rapat**.
2. Isi judul, pilih mikrofon dan jenis rapat (online, tatap muka, atau campuran).
3. Pastikan peserta sudah diberi tahu bahwa rapat direkam, lalu tekan **Sudah, mulai rekam**.
4. Selama rapat:
   - **Tandai momen** untuk bagian penting. AI akan memperhatikan bagian itu.
   - Tulis **catatan cepat** lalu tekan Enter.
   - Tombol kecilkan membuka **jendela mini** yang selalu di atas Zoom. Jendela mini bisa diciutkan menjadi pil REC.
5. Tekan **Stop**. Simak langsung membuat transkrip, memisahkan pembicara, lalu membuat ringkasan di latar belakang.

Rapat 1 jam butuh sekitar 20 menit untuk transkrip dan 5 sampai 10 menit untuk ringkasan. Selama itu laptop tetap bisa dipakai.

## Membaca hasil

- **Ringkasan**: pilih template di atas ringkasan (misalnya Ringkasan umum atau Notulen). Tekan **Buat ulang** untuk membuat ringkasan baru.
- **Rujukan waktu** seperti [12:34]: klik untuk melompat ke kalimat itu di transkrip.
- **Bab rapat**: daftar topik dengan waktunya. Klik untuk melompat.
- **Tindak lanjut** bisa dicentang bila sudah selesai.
- **Transkrip**: tombol **Buka transkrip** di kanan atas. **Klik waktu** untuk mendengarkan rekaman dari detik itu (pemutar muncul di kanan bawah). Transkrip panjang tampil 200 kalimat dulu; tekan **Tampilkan lagi** untuk sisanya. **Klik kalimat** untuk membetulkan kata yang salah dengar; Enter menyimpan. Bila yang dibetulkan sebuah nama atau istilah, Simak menawarkan memasukkannya ke kamus.
- **Salin ringkasan**: teks rapi tanpa tanda Markdown, siap ditempel di WhatsApp atau email.
- Saat rapat diproses, kartu proses menampilkan **perkiraan sisa waktu**. Setelah selesai, muncul **pemberitahuan Windows** di pojok kanan bawah.
- Daftar rapat dikelompokkan per waktu (Hari ini, Kemarin, dan seterusnya). Pilih **Belum diringkas** untuk melihat rapat yang belum punya ringkasan.
- Setelah **Hapus rapat**, ada tombol **Urungkan** selama 7 detik.
- **Pembicara**: di tab Pembicara, ganti "Pembicara 1" dengan nama orangnya.

## Impor dan ekspor

- **Impor rekaman**: MP3, M4A, WAV, atau MP4, misalnya rekaman Zoom atau Fathom. Rekaman langsung diproses seperti rapat yang direkam.
- Di kanan atas halaman rapat ada **Ekspor** (aksi utama) dan **Lainnya**. Menu Lainnya berisi Salin untuk AI lain, Buka folder audio, dan Kelola rapat. Menu bisa dipakai dengan panah atas dan bawah, dan Escape menutupnya.
- **Ekspor**: simpan ringkasan dan transkrip sebagai **Word (.docx)** atau **Markdown (.md)**. Nama file otomatis `Notulen-Judul-DD-MM-YYYY`.
- **Salin untuk AI lain**: menyalin transkrip beserta perintah template, untuk ditempel ke Claude atau ChatGPT bila Anda ingin.

## Kelola rapat

Tombol **Kelola rapat** di kanan atas halaman rapat:
- **Ganti judul**.
- **Padatkan audio**: WAV diubah menjadi Opus, sekitar 9 kali lebih kecil (rapat 78 menit: 149 MB menjadi 17 MB, kurang dari 1 menit). Suara tetap jelas untuk didengar ulang dan proses ulang tetap bisa. WAV aslinya ke Recycle Bin.
- **Hapus audio saja**: transkrip dan ringkasan tetap ada, file suara pindah ke Recycle Bin.
- **Hapus rapat**: klik dua kali untuk memastikan. Folder audionya pindah ke Recycle Bin.

## Mencari

Ketik di kotak **Cari rapat**. Simak mencari di judul dan di isi semua transkrip. Klik hasilnya untuk membuka transkrip tepat di kalimat yang cocok.

## Pengaturan dan kamus istilah

Tombol **Pengaturan** di kiri bawah:
- Nama Anda, proses otomatis setelah Stop, jendela mini.
- Template ringkasan bawaan, model AI, model transkrip.
- **Penyimpanan**: sisa disk dan rincian pemakaian. **Bersihkan** membuang file sementara dan cadangan database lama (tiga terbaru selalu disimpan). **Hapus audio rapat lama** (lebih dari 30, 90, atau 180 hari) hanya untuk rapat yang transkripnya sudah jadi. Semua masuk Recycle Bin.
- **Lepaskan AI dari memori**, di AI dan transkrip: membuang model AI dari RAM dan GPU sekarang juga bila laptop perlu dilegakan. Model dimuat lagi sendiri saat dibutuhkan. Ditolak selama ada rapat yang sedang diproses.
- **Layanan AI awan**, di AI dan transkrip, bagian Penyedia ringkasan: pilih layanan (Gemini, OpenAI, DeepSeek, Qwen, OpenRouter, Groq, Mistral, atau Layanan lain yang kompatibel OpenAI). Tiga langkah: tekan **Buka situs** dan buat kunci (API key), tempel kunci lalu **Simpan**, tekan **Pakai**. **Uji koneksi** memeriksa kunci dengan satu permintaan kecil berisi teks tetap, bukan isi rapat. Tiap layanan meminta persetujuan privasi sekali. Kunci disimpan terenkripsi di Windows dan tidak bisa dilihat lagi. Rapat bertanda **Rahasia** tidak pernah dikirim, dan bila layanan gagal Simak memakai AI di laptop. Nama model bisa diganti bila layanan memperbarui namanya. Sebelum mengirim rapat sensitif, baca syarat dan kebijakan privasi layanan yang dipilih.
- **Transkrip suara lewat awan** (Groq, OpenAI, atau Deepgram), di AI dan transkrip, bagian Transkrip suara: jauh lebih cepat daripada di laptop, tetapi **rekaman suara rapat dikirim** ke layanan itu, jadi persetujuannya terpisah dari ringkasan. Untuk Groq dan OpenAI, simpan kunci di Penyedia ringkasan dulu. **Deepgram** hanya untuk transkrip (bukan ringkasan), jadi kuncinya dimasukkan langsung di bagian Transkrip suara, dan ada pilihan bahasa rapat (Indonesia, atau Campur bahasa bila banyak kalimat Inggris). Simak meminta Deepgram tidak menyimpan suara dan tidak memakainya melatih model, tetapi Deepgram tetap mencatat pemakaian sekitar 90 hari dan berbayar per menit rekaman. Setelah kunci tersimpan, tekan **Pakai**. Bagian hening tidak dikirim, pemisahan pembicara tetap di laptop, rapat **Rahasia** tidak pernah dikirim, dan bila layanan gagal transkrip dikerjakan di laptop. DeepSeek dan Qwen belum menyediakan transkripsi suara (keduanya tetap bisa untuk ringkasan).
- **Kamus istilah**: nama dan istilah yang sering salah dengar, misalnya "notulensi" atau sebuah singkatan. Isi juga ejaan salahnya, misalnya "notulasi". Kamus membantu transkrip dan memperbaiki ejaan di ringkasan. Usulan istilah dari AI bisa ditambahkan langsung dari halaman rapat.

## Bila ada masalah

| Yang terlihat | Yang perlu dilakukan |
|---|---|
| "Ringkasan tertahan: AI di laptop belum siap" | Tekan **Jalankan Ollama**. Rapat yang tertahan dilanjutkan sendiri. Transkripnya tidak hilang. |
| "Model AI belum diunduh" | Buka Terminal, jalankan `ollama pull qwen3.5:4b` (sekitar 3,4 GB), lalu tekan **Coba lagi**. |
| "Mikrofon tidak ditemukan" | Periksa tombol mute di keyboard, sambungan headset, atau izin mikrofon di Pengaturan Windows. |
| Meter mikrofon diam saat merekam | Simak memperingatkan bila 20 detik tidak ada suara. Periksa mute. |
| "Ruang disk tinggal ..." | Hapus audio rapat lama lewat **Kelola rapat**. |
| "Proses gagal di langkah ..." | Tekan **Coba lagi dari langkah ini**. Bila tetap gagal, catat pesannya. |
| Simak ditutup saat merekam atau laptop mati | Rekaman yang sudah terekam diselamatkan saat Simak dibuka lagi. |

## Letak data

- Rekaman dan database: `%LOCALAPPDATA%\Simak\data`
- Kamus istilah: `%LOCALAPPDATA%\Simak\konfigurasi\glosarium.txt`
- Cadangan database otomatis sebelum pembaruan: `%LOCALAPPDATA%\Simak\data\cadangan`
