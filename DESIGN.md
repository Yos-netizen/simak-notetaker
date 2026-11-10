# Arah desain Simak

Simak adalah alat kerja untuk merekam dan meringkas rapat, dipakai berulang oleh orang yang bukan programmer. Desainnya tenang dan mudah dibaca, bukan etalase.

Dial: ENERGY 1 / RHYTHM 1 / MOTION 1. Alasannya: dipakai harian untuk membaca ringkasan, jadi keseragaman membantu mata dan gerak seperlunya (kartu muncul halus, bar kemajuan). Semua gerak mati bila Windows diatur "kurangi gerak".

## Identitas

- **Dasar putih dan hitam**, abu lembut (`--kertas`) untuk latar, dan **satu aksen oranye** (`--nila` untuk isian dan tombol, `--aksen-teks` untuk teks dan tautan). Nama token `--nila` dan `--kunyit` dipertahankan karena perannya sama; nilainya kini oranye.
- Tombol utama berlatar oranye dengan **tulisan hitam** (kontras 6,5 banding 1; tulisan putih di oranye ini hanya 3 banding 1 dan tidak lolos). Oranye sebagai teks memakai versi lebih gelap (`--aksen-teks`, kontras 5,4).
- Merah (`--rekam`) hanya untuk merekam dan bahaya, hijau hanya untuk "siap" dan "baru selesai". Warna status bukan bagian palet inti.
- Kartu putih bergaris tipis dengan bayangan lembut. Bayangan lebih tegas untuk yang melayang (menu, panel, kotak dialog).
- Kabur ringan (blur) hanya di dua lapisan yang melayang: latar kotak dialog (4 px) dan menu (14 px, latar setengah tembus). Mati otomatis bila Windows mematikan efek transparansi.
- Mode terang dan gelap dua-duanya lengkap (gelap: hitam #0B0B0C, aksen #FF8A3D), dengan pilihan "Ikuti Windows".
- Tanda Simak: kotak hitam, kurung putih, gelombang suara oranye. Motif khas: sorotan oranye lembut (`--stabilo`) pada kata dan kalimat yang dirujuk.

## Huruf

- **Inter** untuk semua teks. Alasan: terbaca jelas di ukuran kecil untuk teks Indonesia dan sudah dibundel di laptop, jadi tampil sama tanpa internet.
- **JetBrains Mono** hanya untuk angka waktu dan kode. Alasan: lebar angka sama, jadi daftar waktu rapi sejajar.

## Bentuk

- Tiga tingkat sudut: `--sudut-kartu`, `--sudut-tombol`, `--sudut-pil`. Pil hanya untuk label dan chip, tidak untuk kartu atau tombol.
- Ikon digambar sendiri dan secukupnya. Tanpa ikon berkilau, robot, atau set ikon bawaan.
- Tanpa gradien, glow, dan latar berpola. Kaca buram tidak dipakai di kartu, bilah, atau panel.

## Aturan pakai

- Satu aksi utama per halaman, sisanya masuk menu Lainnya.
- Teks sederhana dalam Bahasa Indonesia, tanpa tanda pisah panjang, tanpa kata promosi.
- Setiap kontrol bisa dipakai dengan keyboard dan punya fokus yang jelas.
- Contoh di isian memakai kata umum, bukan nama orang.
