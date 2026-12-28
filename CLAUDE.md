# CLAUDE.md

## Tentang proyek
Simak: aplikasi pencatat rapat berbahasa Indonesia untuk Windows. Merekam (mikrofon dan suara
sistem), mentranskrip, memisahkan pembicara, dan meringkas. Semua bisa berjalan lokal di laptop;
layanan awan bersifat pilihan. Tampilan: pywebview + WebView2 (HTML, JS, CSS tanpa kerangka kerja).

## Menjalankan
Python 3.11:  python -m venv .venv ; .venv\Scripts\pip install -r requirements.txt
Aplikasi:     .venv\Scripts\python jalankan_simak.py
Tes:          .venv\Scripts\python -m pytest   (sekitar 340 tes, 2 menit)
Tes memakai kamus dan pengaturan fiktif sendiri (tests/conftest.py). Jangan membuat tes yang
membaca data pengguna.
Pratinjau tampilan: .venv\Scripts\python uji\pratinjau_tampilan.py, lalu buka
http://127.0.0.1:8765/index.html?pratinjau

## Struktur
notula/            kode aplikasi: jembatan.py (API untuk tampilan), antrean.py (kerja latar),
                   penyimpanan.py + migrasi.py (SQLite berversi), transkripsi.py, pembicara.py,
                   ringkasan.py, penyedia.py, layanan.py, transkrip_awan.py (mesin),
                   notulen_lengkap.py, data_pindah.py
notula/tampilan/   aplikasi.js, gaya.css, pratinjau.js (API tiruan), index.html, font
notula/data/       nama-indonesia.txt (daftar nama umum)
konfigurasi/       template ringkasan; glosarium.contoh.txt (kamus pribadi tidak ikut repo)
tests/  uji/ (skrip uji manual)  pemasang/ (PyInstaller dan Inno Setup)
android/          Simak Android (Kotlin, Jetpack Compose); kontrak/ format paket .simak yang dibagi dengan Windows
ios/              Simak iOS (SwiftUI); ios/SimakInti berisi logika yang bisa diuji di Linux: swift test --package-path ios/SimakInti
Data pengguna (rekaman, database, kamus, pengaturan) ada di %LOCALAPPDATA%\Simak, di luar repo.
Android: .venv\Scripts\python pemasang\buat_token_android.py lalu di folder android: ./gradlew testDebugUnitTest assembleDebug

## Aturan untuk sesi cloud dan kontributor
- Jangan menambahkan nama orang, nama lembaga atau program asli, judul atau isi rapat, kutipan
  transkrip, atau kunci dan token ke repo (kode, tes, dokumen, contoh, pesan commit).
- Contoh dan data uji harus fiktif (misalnya Rangga, Dania, Yayasan Karya Nusantara).
- Jangan commit: data/, rekaman/, models/, *.db, audio, *.exe, glosarium.txt, berkas .env.
- Kunci layanan hanya di Windows Credential Manager; jangan pernah menulisnya ke berkas.
- Android: jangan commit kunci penandatanganan (*.jks, *.keystore) atau local.properties. Simak Android tidak boleh punya izin internet sampai ada keputusan tertulis (CI memeriksanya). Warna Android dibuat dari gaya.css lewat skrip, jangan diedit tangan di TokenSimak.kt atau TokenSimak.swift.
- iOS: proyek Xcode dibuat xcodegen dari ios/project.yml dan tidak ikut repo. Jangan commit *.p12 atau *.mobileprovision.
- Rapat bertanda Rahasia tidak boleh dikirim ke layanan awan; jangan melemahkan aturan ini.
- Kerja di cabang terpisah, jangan push langsung ke main.
- Tambahkan berkas dengan git add <path>, bukan git add . atau git add -A. Jangan force push.
- Sesi cloud berjalan di Linux. Tes yang butuh Windows (Credential Manager, WebView2, audio)
  bisa gagal atau dilewati di sana. Jangan menghapus atau melemahkan tes itu supaya lulus.
  Tes lengkap dijalankan di laptop pemilik.
- Teks yang dilihat pemakai: Bahasa Indonesia sederhana.
- Alias kode template lama "notulen-lai" di migrasi.py dan template.py sengaja dipertahankan
  (database pengguna menyimpannya).
