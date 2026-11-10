"""Bandingkan kecepatan AI di laptop: Ollama biasa (CPU) dan Ollama sementara dengan GPU terpadu.

Server sementara dijalankan terpisah di port lain dengan OLLAMA_IGPU_ENABLE=1, tanpa mengubah
pengaturan Windows. Teks yang diringkas adalah contoh buatan, bukan rapat sungguhan.

    .venv\\Scripts\\python.exe uji\\uji_gpu_ollama.py [model] [alamat-cpu] [alamat-gpu]
"""

import json
import sys
import time
import urllib.request

MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen3.5:4b"
ALAMAT = {
    "CPU (Ollama biasa)": sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:11434",
    "GPU (Ollama sementara)": sys.argv[3] if len(sys.argv) > 3 else "http://127.0.0.1:11435",
}
CONTOH = """[00:01] Pengguna 1: Selamat siang, hari ini kita cek persiapan acara PRK bulan depan.
[00:11] Hendro: Undangan untuk gereja dan mitra sudah dikirim minggu lalu, sudah ada 30 konfirmasi.
[00:20] Pengguna 1: Untuk materi presentasi Dana Sentosa, siapa yang menyiapkan?
[00:28] Hendro: Saya yang siapkan, tetapi saya butuh data terbaru dari bagian keuangan.
[00:34] Pengguna 1: Baik, nanti saya minta Dania mengirim datanya paling lambat hari Jumat.
[00:42] Hendro: Apakah konsumsi sudah dipesan?
[00:47] Pengguna 1: Belum, itu kita bahas di rapat berikutnya saja.""" * 3


def kirim(alamat, jalur, data=None, batas=600):
    req = urllib.request.Request(alamat + jalur, data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=batas) as r:
        return json.load(r)


def uji(nama, alamat):
    # Pemanasan: muat model dulu supaya waktu muat tidak ikut dihitung
    kirim(alamat, "/api/generate", {"model": MODEL, "prompt": "Halo", "stream": False, "think": False,
                                    "options": {"num_predict": 1, "num_ctx": 4096}})
    proses = kirim(alamat, "/api/ps")["models"]
    di_gpu = proses[0].get("size_vram", 0) if proses else 0
    mulai = time.time()
    h = kirim(alamat, "/api/generate", {
        "model": MODEL, "stream": False, "think": False,
        "prompt": "Ringkas rapat berikut dalam 5 butir, sertakan siapa mengerjakan apa:\n\n" + CONTOH,
        "options": {"num_predict": 200, "num_ctx": 4096, "temperature": 0}})
    total = time.time() - mulai
    baca = h["prompt_eval_count"] / (h["prompt_eval_duration"] / 1e9)
    tulis = h["eval_count"] / (h["eval_duration"] / 1e9)
    # Lepaskan model supaya memori kembali untuk pengujian berikutnya
    kirim(alamat, "/api/generate", {"model": MODEL, "keep_alive": 0})
    print(f"{nama:24} memori GPU {di_gpu / 2**30:4.1f} GB | baca {baca:6.1f} token/detik | "
          f"tulis {tulis:5.1f} token/detik | total {total:5.1f} detik")
    return tulis


def main():
    print(f"Model: {MODEL}")
    hasil = {nama: uji(nama, alamat) for nama, alamat in ALAMAT.items()}
    cpu, gpu = hasil.values()
    print(f"GPU {'lebih cepat' if gpu > cpu else 'tidak lebih cepat'}: {gpu / cpu:.2f} kali kecepatan menulis CPU")


if __name__ == "__main__":
    main()
