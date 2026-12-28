"""Pengaturan pengguna, disimpan di data/pengaturan.json (tidak masuk git)."""

import json

from notula import lokasi

FILE_PENGATURAN = lokasi.DATA / "pengaturan.json"
BAWAAN = {
    "nama_pemilik": "Pengguna 1",  # label jalur mikrofon: suara pemilik laptop, bisa diubah sendiri
    "model_ai": "qwen3.5:4b",  # dipilih dari uji 24-10-2026 (paling lengkap dan paling baik mengusulkan istilah)
    "template_bawaan": "ringkasan-umum",
    "model_whisper": "large-v3-turbo-int8",  # uji WER 24-10-2026, lihat transkripsi.MODEL_BAWAAN
    "proses_otomatis": True,  # setelah Stop, rekaman langsung masuk antrean kerja
    "ukuran_huruf": "normal",  # teks bacaan: kecil, normal, besar
    "kepadatan": "nyaman",  # nyaman atau ringkas
    "warna_aksen": "biru",  # biru (bawaan), teal, indigo, hitam (grafit), amber, oranye; hijau hanya pilihan lama
    "lebar_transkrip": "normal",  # normal atau lebar
    "gaya": "bersih",  # bersih (datar) atau gradien (satu warna aksen, gelap ke terang)
    "kurangi_efek": False,  # tanpa kabur, bayangan kartu, dan gerak
    "mode_cepat": False,  # transkrip sekitar 30% lebih cepat, sekitar 1 kata salah lebih banyak per 100 (uji 29-10-2026)
    "jendela_mini": True,  # tombol jendela kecil yang selalu di atas saat merekam
    "sambutan_selesai": False,  # sambutan pertama kali hanya tampil sekali
    "skala_tampilan": 1.0,  # Ctrl + dan Ctrl - di Simak; 0,75 sampai 1,5
    "penyedia": "lokal",  # lokal (Ollama) atau gemini (awan, dengan cadangan Ollama); lihat penyedia.py
    "model_gemini": "gemini-3.6-flash",
    "transkrip_awan": "",  # kode layanan untuk transkrip suara lewat awan (groq, openai, deepgram), kosong = di laptop
    "awan_suara_setuju": [],  # layanan yang sudah disetujui menerima rekaman suara
    "model_suara": {},  # nama model transkrip per layanan
    "bahasa_deepgram": "id",  # bahasa transkrip Deepgram: id, atau multi untuk rapat bercampur bahasa
    "awan_setuju": [],  # kode layanan awan yang sudah disetujui peringatan privasinya
    "model_layanan": {},  # nama model per layanan awan selain Gemini
    "alamat_lainnya": "",  # alamat https untuk layanan lain yang kompatibel OpenAI
    "model_usang_diabaikan": [],  # 'kode:model' yang pemakainya memilih Biarkan di spanduk model usang
    "awan_dikonfirmasi": False,  # sudah menyetujui peringatan bahwa isi rapat dikirim ke Google
    "folder_obsidian": "",  # folder vault untuk catatan Markdown; kosong berarti belum dipilih
    "notion_halaman": "",  # id halaman induk di Notion (tokennya di Credential Manager)
    "notion_judul": "",
    "tema": "ikut",  # terang, gelap, atau ikut (mengikuti mode Windows)
}


def baca(path=None):
    path = path or FILE_PENGATURAN
    hasil = dict(BAWAAN)
    if path.exists():
        try:
            hasil.update(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            pass  # file rusak: pakai bawaan, jangan sampai aplikasi gagal dibuka
    return hasil


def simpan(perubahan, path=None):
    path = path or FILE_PENGATURAN
    path.parent.mkdir(parents=True, exist_ok=True)
    hasil = baca(path)
    hasil.update(perubahan)
    path.write_text(json.dumps(hasil, ensure_ascii=False, indent=2), encoding="utf-8")
    return hasil


def nama_pemilik():
    return baca()["nama_pemilik"]
