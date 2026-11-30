# Arah desain Simak

Simak adalah alat kerja untuk merekam dan meringkas rapat, dipakai berulang oleh orang yang bukan programmer. Desainnya tenang dan mudah dibaca, bukan etalase.

Dial: ENERGY 1 / RHYTHM 1 / MOTION 1. Alasannya: dipakai harian untuk membaca ringkasan, jadi keseragaman membantu mata dan gerak seperlunya (kartu muncul halus, bar kemajuan). Semua gerak mati bila Windows diatur "kurangi gerak".

## Identitas

- **Dasar putih dan hitam**, abu lembut (`--kertas`) untuk latar, dan **satu aksen oranye** (`--nila` untuk isian dan tombol, `--aksen-teks` untuk teks dan tautan). Nama token `--nila` dan `--kunyit` dipertahankan karena perannya sama; nilainya kini oranye.
- Tombol utama berlatar oranye dengan **tulisan hitam** (kontras 6,5 banding 1; tulisan putih di oranye ini hanya 3 banding 1 dan tidak lolos). Oranye sebagai teks memakai versi lebih gelap (`--aksen-teks`, kontras 5,4).
- Merah (`--rekam`) hanya untuk merekam dan bahaya, hijau hanya untuk "siap" dan "baru selesai". Warna status bukan bagian palet inti.
- Kartu putih bergaris tipis dengan bayangan lembut. Bayangan lebih tegas untuk yang melayang (menu, panel, kotak dialog).
- Kabur ringan (blur) hanya di dua lapisan yang melayang: latar kotak dialog (4 px) dan menu (14 px, latar setengah tembus). Mati otomatis bila Windows mematikan efek transparansi.
- Mode terang dan gelap dua-duanya lengkap (gelap: hitam dalam #060607, kartu #0E0E10, aksen #FF8A3D), dengan pilihan "Ikuti Windows".
- Aksen oranye dipakai hemat: tombol utama, pilihan yang sedang aktif, rujukan waktu, dan sorotan. Catatan biasa (informasi, saran) memakai permukaan netral dengan garis tipis. Latar peach hanya untuk yang butuh tindakan segera (`.peringatan.penting`).
- Tanda Simak: huruf S tulisan tangan putih di kotak teal (#0F4C5C), tanpa cincin atau hiasan lain supaya terbaca sampai 16 px. Bentuk S berasal dari huruf Permanent Marker (Apache-2.0) yang digambar menjadi path; tidak ada berkas font yang dibundel. Sumbernya `notula/tampilan/simak-tanda.svg`; `simak.ico`, ikon tab, dan logo di aplikasi semuanya diturunkan darinya (`pemasang/buat_ikon.py`). Merah tidak dipakai di logo karena berarti merekam.
- Motif khas: sorotan lembut (`--stabilo`) pada kata dan kalimat yang dirujuk.

## Huruf

- **Lora** (serif, SIL OFL, dibundel di folder huruf) hanya untuk judul halaman: ukurannya besar (32 px) sehingga mudah dibaca, dan memberi nuansa buku catatan. Bobot 600, bukan 700.
- **Inter** untuk semua teks lainnya. Alasan: terbaca jelas di ukuran kecil untuk teks Indonesia dan sudah dibundel di laptop, jadi tampil sama tanpa internet.
- **JetBrains Mono** hanya untuk angka waktu dan kode. Alasan: lebar angka sama, jadi daftar waktu rapi sejajar.

## Bentuk

- Tingkat sudut: `--sudut-kartu` 8 px, `--sudut-sedang` 8 px, `--sudut-tombol` 6 px, `--sudut-chip` 4 px, dan `--sudut-pil`. Sudut dibuat tegas supaya terkesan rapi seperti dokumen. Pil hanya untuk label dan chip, tidak untuk kartu atau tombol. Semua sudut memakai token, tidak ada angka tertulis langsung.
- Jarak memakai kelipatan 4 px. Halaman diberi ruang lega: tepi halaman 40 px, jarak antarbagian 24 px.
- Label kecil memakai huruf biasa (bukan kapital berjarak lebar), dan tidak ada tulisan tipis yang sulit terbaca.
- Ikon digambar sendiri dan secukupnya. Tanpa ikon berkilau, robot, atau set ikon bawaan.
- Tanpa gradien, glow, dan latar berpola. Kaca buram tidak dipakai di kartu, bilah, atau panel.

## Aturan pakai

- Satu aksi utama per halaman, sisanya masuk menu Lainnya.
- Teks sederhana dalam Bahasa Indonesia, tanpa tanda pisah panjang, tanpa kata promosi.
- Judul halaman menyebut isinya ("Rapat", "Belum ada rapat"), bukan sapaan.
- Dalam satu daftar kartu, hanya satu tombol yang berwarna aksen; pilihan lain memakai tombol bergaris.
- Setiap kontrol bisa dipakai dengan keyboard dan punya fokus yang jelas.
- Contoh di isian memakai kata umum, bukan nama orang.

## Catatan asal gaya (sejak 11-2026)

Ide susunan judul serif besar, ruang lega, garis tipis pemisah, dan sudut tegas berasal dari sebuah template halaman promosi berlisensi. Semuanya ditulis ulang dari nol: tidak ada kode, gambar, atau font template yang disalin, dan huruf Lora berlisensi terbuka. Ciri template yang sengaja tidak dipakai: label kapital dengan jarak lebar, latar hitam tunggal tanpa mode terang, dan teks tipis berkontras rendah. Alasannya ada di bagian Huruf dan Bentuk di atas.

Token warna dan sudut di `gaya.css` disalin dari Design System Simak. Perubahan di atas perlu dicerminkan di sana (tokens.json) agar keduanya tidak berbeda.
