# Simak

Pencatat rapat untuk Windows: merekam, mentranskrip, memisahkan pembicara, dan meringkas.
Berjalan di laptop; layanan awan bersifat pilihan.

## Menjalankan
Python 3.11, lalu:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python jalankan_simak.py
```

Tes: `.venv\Scripts\python -m pytest`.
Model suara (Whisper, pemisah pembicara) diunduh lewat tombol di Simak setelah persetujuan.

## Layanan awan dan kunci
Pilihan, bawaan mati. Yang butuh kunci milik Anda: Gemini, OpenAI, DeepSeek, Qwen, OpenRouter,
Groq, Mistral, Claude (Anthropic), dan layanan lain kompatibel OpenAI. Kunci dimasukkan di
Pengaturan dan disimpan di Windows Credential Manager. Tidak ada berkas `.env`, dan kunci tidak
pernah ditulis ke berkas atau repo ini.

## Privasi
Rapat bertanda Rahasia tidak pernah dikirim ke layanan awan. Data pengguna (rekaman,
database, kamus pribadi) ada di `%LOCALAPPDATA%\Simak` dan tidak ada di repo ini.
Salin `konfigurasi\glosarium.contoh.txt` menjadi `glosarium.txt` untuk kamus sendiri.

## Membangun pemasang
`pemasang\bangun.ps1` (PyInstaller dan Inno Setup).
