"""Adu kecepatan dan ketepatan mesin transkrip pada rekaman bacaan Lukas 15 (uji, bukan rapat pemakai).

Tiap mesin dijalankan di proses terpisah supaya pemakaian memori terukur bersih. Layar dan berkas hasil
hanya memuat angka: waktu, kelipatan kecepatan (RTF terbalik), WER, dan memori puncak. Teks transkrip tidak ditampilkan.

    .venv\\Scripts\\python.exe uji\\uji_mesin.py faster-cpu
    .venv\\Scripts\\python.exe uji\\uji_mesin.py faster-cpu cpp-cpu cpp-vulkan --cpp-folder C:\\jalur\\whisper-cpp --cpp-model C:\\jalur\\ggml-large-v3-turbo-q5_0.bin

Mesin: faster-cpu (yang dipakai Simak sekarang), cpp-cpu, cpp-vulkan (whisper.cpp), ov-cpu, ov-gpu, ov-npu (OpenVINO GenAI).
"""

import argparse
import json
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))
sys.path.insert(0, str(AKAR / "uji"))

AUDIO = AKAR / "rekaman" / "uji" / "Uji-Mikrofon-24-10-2026_213738.wav"
KUNCI = AKAR / "uji" / "kunci" / "alkitab-kunci.txt"
PETUNJUK = ("Bapa, bapaku, bapanya, Yesus, lembu tambun, bersukacita, seruling, berdosa, sorga, upahan, "
            "hamba-hambanya, menyembelih, kepunyaanku, anak bungsu, anak sulung")
BERKAS_HASIL = AKAR / "uji" / "hasil-uji-mesin.json"  # diabaikan git lewat .gitignore? tidak: hanya angka, aman


def ke_wav_16k(sumber, tujuan):
    """Mono 16 kHz 16-bit: bentuk yang dimengerti semua mesin. Waktu pengubahan tidak dihitung."""
    import av

    with av.open(str(sumber)) as masuk, av.open(str(tujuan), "w", format="wav") as keluar:
        st = keluar.add_stream("pcm_s16le", rate=16000)
        st.layout = "mono"
        pengubah = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for frame in masuk.decode(audio=0):
            for f in pengubah.resample(frame):
                for paket in st.encode(f):
                    keluar.mux(paket)
        for paket in st.encode(None):
            keluar.mux(paket)


def durasi(wav):
    import av

    with av.open(str(wav)) as w:
        return float(w.duration) / 1e6


def sisipkan_hening(wav, tujuan, detik, bagian):
    """Potong audio menjadi `bagian` bagian sama panjang dan sisipkan `detik` detik hening di antaranya, awal, dan akhir.

    Meniru rapat nyata: kata yang diucapkan sama, tetapi ada jeda panjang (misalnya jalur suara sistem saat
    hanya mikrofon yang bicara). Teks kunci tetap berlaku, jadi WER tetap bisa dihitung.
    """
    import wave

    with wave.open(str(wav)) as w:
        param, data = w.getparams(), w.readframes(w.getnframes())
    lebar = param.sampwidth * param.nchannels
    jumlah = len(data) // lebar
    hening = b"\x00" * (int(detik * param.framerate) * lebar)
    with wave.open(str(tujuan), "wb") as k:
        k.setparams(param)
        k.writeframes(hening)
        for i in range(bagian):
            awal, akhir = jumlah * i // bagian * lebar, jumlah * (i + 1) // bagian * lebar
            k.writeframes(data[awal:akhir])
            k.writeframes(hening)


def mesin_faster_cpu(wav, a, vad=True, beam=5):
    from faster_whisper import WhisperModel

    from notula import lokasi
    from notula.transkripsi import MODEL_BAWAAN, jumlah_thread

    t0 = time.time()
    model = WhisperModel(str(lokasi.MODEL / f"faster-whisper-{MODEL_BAWAAN}"), device="cpu", compute_type="int8",
                         cpu_threads=jumlah_thread())
    muat = time.time() - t0
    t1 = time.time()
    segmen, _ = model.transcribe(str(wav), language="id", vad_filter=vad, beam_size=beam,
                                 condition_on_previous_text=False, hotwords=PETUNJUK)
    teks = " ".join(s.text for s in segmen)
    return teks, muat, time.time() - t1


def mesin_cpp(wav, a, gpu):
    exe = Path(a.cpp_folder) / "whisper-cli.exe"
    perintah = [str(exe), "-m", str(a.cpp_model), "-f", str(wav), "-l", "id", "-bs", "5", "-np",
                "--prompt", PETUNJUK]  # tanpa -nt: mode tanpa penanda waktu merusak transkrip dan Simak butuh waktu per segmen
    if a.cpp_vad:
        # Hasil diagnosa WER: konteks antar kalimat dimatikan (-mc 0) dan VAD Silero dinyalakan, seperti faster-whisper
        perintah += ["-mc", "0", "--vad", "--vad-model", str(a.cpp_vad)]
    if not gpu:
        perintah.append("-ng")
    t0 = time.time()
    hasil = subprocess.run(perintah, capture_output=True, text=True, encoding="utf-8", errors="replace")
    total = time.time() - t0
    if hasil.returncode != 0:
        raise RuntimeError("whisper-cli gagal (kode %s): %s" % (hasil.returncode, hasil.stderr[-300:].replace("\n", " ")))
    # Waktu muat model dan waktu transkrip dibaca dari ringkasan yang dicetak whisper.cpp di stderr
    muat = transkrip = None
    for baris in hasil.stderr.splitlines():
        if "load time" in baris:
            muat = float(baris.split("=")[1].split("ms")[0]) / 1000
        if "total time" in baris:
            transkrip = float(baris.split("=")[1].split("ms")[0]) / 1000
    muat = muat if muat is not None else 0.0
    transkrip = (transkrip - muat) if transkrip is not None else total - muat
    # Bukti perangkat yang dipakai: baris Vulkan dan "using ... backend" dari log whisper.cpp
    for baris in hasil.stderr.splitlines():
        kecil = baris.lower()
        if ("vulkan" in kecil and ("found" in kecil or "device" in kecil)) or "using " in kecil and "backend" in kecil:
            print("INFO " + baris.strip()[:150], flush=True)
    return hasil.stdout, muat, max(transkrip, 0.001)


def mesin_openvino(wav, a, perangkat):
    import numpy as np
    import openvino_genai as ov

    import av

    sampel = []
    with av.open(str(wav)) as w:
        for frame in w.decode(audio=0):
            sampel.append(frame.to_ndarray().reshape(-1))
    audio = (np.concatenate(sampel).astype(np.float32) / 32768.0).tolist()
    t0 = time.time()
    pipa = ov.WhisperPipeline(str(a.ov_model), perangkat)
    muat = time.time() - t0
    t1 = time.time()
    if a.ov_potong:
        # NPU memakai bentuk tetap: audio dipotong per `ov_potong` detik (Simak sendiri akan memotong per ucapan lewat VAD)
        ukuran = int(a.ov_potong * 16000)
        bagian, total_detik = [], 0.0
        for awal in range(0, len(audio), ukuran):
            t1 = time.time()
            h = pipa.generate(audio[awal:awal + ukuran], language="<|id|>", task="transcribe", num_beams=a.ov_beam)
            total_detik += time.time() - t1
            bagian.append(str(h))
        return " ".join(bagian), muat, total_detik
    try:
        hasil = pipa.generate(audio, language="<|id|>", task="transcribe", num_beams=a.ov_beam, return_timestamps=True)
    except RuntimeError as e:
        if "beam_idx" not in str(e) or a.ov_beam == 1:
            raise
        # Model hasil ekspor tanpa mode stateful tidak mendukung beam search: ulangi dengan pencarian rakus (beam 1)
        print("INFO model tidak mendukung beam search, dipakai beam 1", flush=True)
        t1 = time.time()
        hasil = pipa.generate(audio, language="<|id|>", task="transcribe", num_beams=1, return_timestamps=True)
    return str(hasil), muat, time.time() - t1


MESIN = {
    "faster-cpu": ("faster-whisper CPU int8 (Simak sekarang)", lambda w, a: mesin_faster_cpu(w, a)),
    "faster-cpu-b1": ("faster-whisper CPU, beam 1 (Mode cepat Simak)", lambda w, a: mesin_faster_cpu(w, a, beam=1)),
    "faster-cpu-tanpavad": ("faster-whisper CPU, TANPA VAD (pembanding)", lambda w, a: mesin_faster_cpu(w, a, vad=False)),
    "cpp-cpu": ("whisper.cpp CPU", lambda w, a: mesin_cpp(w, a, gpu=False)),
    "cpp-vulkan": ("whisper.cpp Vulkan (GPU Arc)", lambda w, a: mesin_cpp(w, a, gpu=True)),
    "ov-cpu": ("OpenVINO CPU int8", lambda w, a: mesin_openvino(w, a, "CPU")),
    "ov-gpu": ("OpenVINO GPU int8", lambda w, a: mesin_openvino(w, a, "GPU")),
    "ov-npu": ("OpenVINO NPU int8", lambda w, a: mesin_openvino(w, a, "NPU")),
}


def jalankan_satu(kode, a):
    """Dijalankan di proses anak: cetak satu baris JSON berisi angka saja."""
    import jiwer

    from uji_wer import rapikan

    wav = Path(a.wav16)
    teks, muat, transkrip = MESIN[kode][1](wav, a)
    wer = None if a.tanpa_kunci else jiwer.wer(rapikan(KUNCI.read_text(encoding="utf-8")), rapikan(teks)) * 100
    print("HASIL " + json.dumps({"muat": muat, "transkrip": transkrip, "wer": wer, "kata": len(teks.split())}), flush=True)
    if a.cetak_teks:  # hanya untuk pemanggil yang membaca lewat pipa dan membuangnya; tidak pernah ditulis ke berkas
        print("TEKS " + json.dumps(teks), flush=True)


def ukur_memori(proses, hasil):
    import psutil

    puncak = 0
    try:
        p = psutil.Process(proses.pid)
        while proses.poll() is None:
            total = p.memory_info().rss
            for anak in p.children(recursive=True):
                try:
                    total += anak.memory_info().rss
                except psutil.Error:
                    pass
            puncak = max(puncak, total)
            time.sleep(0.2)
    except psutil.Error:
        pass
    hasil["ram_mb"] = puncak / 1048576


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mesin", nargs="*")
    ap.add_argument("--cpp-folder")
    ap.add_argument("--cpp-model")
    ap.add_argument("--cpp-vad", help="model VAD Silero berformat GGML; bila diisi, whisper.cpp dijalankan tanpa konteks + VAD")
    ap.add_argument("--ov-model")
    ap.add_argument("--ov-beam", type=int, default=5)
    ap.add_argument("--tanpa-kunci", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--cetak-teks", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--ov-potong", type=float, default=0.0, help="potong audio per sekian detik sebelum diberikan ke OpenVINO (perlu untuk NPU)")
    ap.add_argument("--batas", type=int, default=900, help="batas waktu tiap percobaan dalam detik; lewat dari itu dihentikan")
    ap.add_argument("--hening", type=float, default=0.0, help="sisipkan hening sekian detik di antara 10 bagian audio (meniru rapat nyata)")
    ap.add_argument("--ulang", type=int, default=1, help="berapa kali tiap mesin dijalankan (angka tengah dilaporkan)")
    ap.add_argument("--satu", help=argparse.SUPPRESS)
    ap.add_argument("--wav16", help=argparse.SUPPRESS)
    a = ap.parse_args()
    salah = [m for m in a.mesin if m not in MESIN]
    if salah:
        ap.error("mesin tidak dikenal: %s (pilihan: %s)" % (", ".join(salah), ", ".join(MESIN)))
    if a.satu:
        return jalankan_satu(a.satu, a)

    with tempfile.TemporaryDirectory() as tmp:
        wav16 = Path(tmp) / "uji16k.wav"
        ke_wav_16k(AUDIO, wav16)
        ucapan = durasi(wav16)
        if a.hening > 0:
            wav_hening = Path(tmp) / "uji16k-hening.wav"
            sisipkan_hening(wav16, wav_hening, a.hening, 10)
            wav16 = wav_hening
        panjang = durasi(wav16)
        keterangan = f", berisi {ucapan:.0f} detik ucapan dan {panjang - ucapan:.0f} detik hening ({(panjang - ucapan) / panjang:.0%})" if a.hening > 0 else ""
        print(f"Audio uji {panjang:.0f} detik{keterangan}. Tiap mesin dijalankan {a.ulang}x di proses terpisah.\n", flush=True)
        baris = []
        for kode in a.mesin:
            nama = MESIN[kode][0]
            if kode.startswith("cpp") and a.cpp_model:
                nama += " " + Path(a.cpp_model).stem.replace("ggml-large-v3-turbo-", "")
            percobaan = []
            for i in range(a.ulang):
                print(f"[{kode}] percobaan {i + 1}/{a.ulang} ...", flush=True)
                perintah = [sys.executable, "-I", str(Path(__file__).resolve()), "--satu", kode, "--wav16", str(wav16)]
                for opsi in ("cpp_folder", "cpp_model", "cpp_vad", "ov_model", "ov_beam", "ov_potong"):
                    if getattr(a, opsi):
                        perintah += ["--" + opsi.replace("_", "-"), str(getattr(a, opsi))]
                proses = subprocess.Popen(perintah, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                          errors="replace", cwd=str(AKAR))
                ukur = {}
                utas = threading.Thread(target=ukur_memori, args=(proses, ukur), daemon=True)
                utas.start()
                try:
                    keluar, galat = proses.communicate(timeout=a.batas)
                except subprocess.TimeoutExpired:
                    # Mesin yang macet (misalnya kompilasi NPU yang tidak selesai) tidak boleh menahan seluruh uji
                    for anak in __import__("psutil").Process(proses.pid).children(recursive=True):
                        anak.kill()
                    proses.kill()
                    proses.communicate()
                    utas.join()
                    print(f"      GAGAL: tidak selesai dalam {a.batas} detik, dihentikan", flush=True)
                    break
                utas.join()
                if i == 0:
                    for b in keluar.splitlines():
                        if b.startswith("INFO "):
                            print("      " + b[5:], flush=True)
                baris_hasil = [b for b in keluar.splitlines() if b.startswith("HASIL ")]
                if not baris_hasil:
                    print(f"      GAGAL: {(galat or keluar).strip()[-400:]}", flush=True)
                    break
                d = json.loads(baris_hasil[-1][6:])
                d["ram_mb"] = ukur.get("ram_mb", 0)
                percobaan.append(d)
                print(f"      muat {d['muat']:.1f} dtk | transkrip {d['transkrip']:.1f} dtk | {panjang / d['transkrip']:.1f}x | "
                      f"WER {d['wer']:.1f}% | RAM puncak {d['ram_mb']:.0f} MB", flush=True)
            if percobaan:
                tengah = sorted(percobaan, key=lambda x: x["transkrip"])[len(percobaan) // 2]
                baris.append({"kode": kode, "nama": nama, "audio_detik": panjang, **tengah})

    print("\n=== PERBANDINGAN (angka tengah) ===")
    print(f"{'Mesin':42} {'Transkrip':>10} {'Kecepatan':>10} {'Muat':>7} {'WER':>6} {'RAM':>8}")
    dasar = next((b for b in baris if b["kode"] == "faster-cpu"), None)
    for b in baris:
        rel = f"  ({dasar['transkrip'] / b['transkrip']:.1f}x dari Simak sekarang)" if dasar and b is not dasar else ""
        print(f"{b['nama']:42} {b['transkrip']:8.1f} s {b['audio_detik'] / b['transkrip']:8.1f}x {b['muat']:5.1f} s {b['wer']:5.1f}% {b['ram_mb']:6.0f} MB{rel}")
    BERKAS_HASIL.write_text(json.dumps(baris, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
