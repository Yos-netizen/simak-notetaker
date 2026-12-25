# Paket Simak (`.simak`), versi 1

Dipakai untuk memindahkan satu rapat dari Simak Android ke Simak Windows lewat menu Bagikan, tanpa server.
Penulis: `android/.../data/PaketSimak.kt`. Pembaca: `notula/paket_hp.py`. Contoh bersama: `kontrak/contoh/rapat.json`.
Kedua sisi diuji terhadap contoh yang sama (`tests/test_paket_hp.py` dan `PaketSimakTest.kt`).

## Isi

Berkas zip dengan dua isi:

| Berkas | Isi |
|---|---|
| `rapat.json` | Data rapat, lihat di bawah |
| `audio.<akhiran>` | Satu berkas suara. Namanya tertulis di `audio.berkas`. Akhiran yang didukung: `.mp3 .m4a .wav .mp4 .aac .ogg .webm` |

## `rapat.json`

| Kolom | Jenis | Aturan |
|---|---|---|
| `format` | teks | Selalu `simak-paket` |
| `versi` | bilangan bulat | 1. Pembaca menolak versi yang lebih tinggi dari yang dikenalnya |
| `uid` | teks | Id unik rapat, 8 sampai 64 huruf, angka, atau tanda hubung. Boleh kosong |
| `judul` | teks | Karakter kontrol dibuang, spasi dirapikan, dipotong 120 huruf. Kosong menjadi "Rekaman dari HP" |
| `mulai` | teks | Waktu ISO 8601. Bila berzona, diubah ke waktu lokal komputer. Tahun harus 1990 sampai 2100 |
| `durasi_detik` | angka atau null | 0 sampai 172800 |
| `jenis` | teks | `""`, `online`, `tatap_muka`, atau `campuran`. Satu jalur suara: `online` disimpan sebagai jalur sistem, selain itu sebagai jalur mikrofon rapat tatap muka |
| `rahasia` | benar atau salah | Hanya `true` yang dianggap Rahasia |
| `perangkat` | teks | Bebas, dipotong 60 huruf. Android menulis `Android`, bukan nama tipe HP |
| `momen` | daftar | Paling banyak 2000 |
| `momen[].detik` | angka | 0 sampai 172800 |
| `momen[].jenis` | teks | `tanda` atau `catatan` |
| `momen[].teks` | teks | Hanya untuk `catatan`. Dirapikan dengan cara yang sama dan dipotong 500 huruf. Catatan kosong dilewati |
| `audio.berkas` | teks | Nama berkas di dalam zip. Huruf, angka, titik, garis bawah, atau tanda hubung. Tanpa folder |
| `audio.tipe` | teks | Contoh `audio/ogg`. Informasi saja |

Kolom lain diabaikan pembaca, supaya versi 1 bisa ditambah tanpa memutus pembaca lama.

## Keamanan

Isi paket tidak dipercaya. Pembaca membaca zip tanpa mengekstrak, memeriksa nama berkas, membatasi ukuran (suara paling banyak 2 GB, `rapat.json` paling banyak 4 MB), dan tidak pernah menjalankan isi paket.

## Catatan ketik bebas

Catatan yang diketik di HP saat merekam disimpan sebagai momen berjenis `catatan` pada detik rekaman saat catatan ditulis. Windows sudah mengirim momen itu ke AI sebagai petunjuk bagian penting.
