"""Uji Tahap 1a: rekam mikrofon dan audio sistem bersamaan ke dua file WAV.

Cara pakai (dari folder Notula):
    .venv\\Scripts\\python.exe uji\\uji_rekam.py
    .venv\\Scripts\\python.exe uji\\uji_rekam.py --detik 10 --keluar rekaman\\uji

Audio sistem direkam lewat WASAPI loopback dari perangkat keluaran default
(speaker atau earbuds yang sedang dipakai). Pola pencarian perangkat loopback
mengikuti contoh resmi PyAudioWPatch.
"""

import argparse
import array
import textwrap
import threading
import time
import wave
from datetime import datetime
from pathlib import Path

import pyaudiowpatch as pa

LEBAR_SAMPEL = 2  # 16-bit
BLOK = 1024


class PerekamJalur:
    """Merekam satu perangkat ke satu file WAV.

    Loopback WASAPI tidak mengirim data saat tidak ada suara yang diputar.
    Supaya durasi kedua file tetap sama, celah itu diisi hening berdasarkan jam.
    """

    def __init__(self, p, perangkat, path, isi_celah):
        self.kanal = perangkat["maxInputChannels"]
        self.laju = int(perangkat["defaultSampleRate"])
        self.isi_celah = isi_celah
        self.wav = wave.open(str(path), "wb")
        self.wav.setnchannels(self.kanal)
        self.wav.setsampwidth(LEBAR_SAMPEL)
        self.wav.setframerate(self.laju)
        self.ditulis = 0
        self.puncak = 0
        self.t0 = None
        self.kunci = threading.Lock()
        self.stream = p.open(
            format=pa.paInt16,
            channels=self.kanal,
            rate=self.laju,
            input=True,
            input_device_index=perangkat["index"],
            frames_per_buffer=BLOK,
            stream_callback=self._terima,
            start=False,
        )

    def _hening(self, jumlah_frame):
        if jumlah_frame > 0:
            self.wav.writeframes(b"\x00" * jumlah_frame * self.kanal * LEBAR_SAMPEL)
            self.ditulis += jumlah_frame

    def _terima(self, data, frame_count, info, status):
        with self.kunci:
            if self.isi_celah:
                harapan = int((time.monotonic() - self.t0) * self.laju) - frame_count
                if harapan - self.ditulis > self.laju // 10:
                    self._hening(harapan - self.ditulis)
            self.wav.writeframes(data)
            self.ditulis += frame_count
            sampel = array.array("h", data)
            if sampel:
                self.puncak = max(self.puncak, max(abs(min(sampel)), max(sampel)))
        return (None, pa.paContinue)

    def mulai(self, t0):
        self.t0 = t0
        self.stream.start_stream()

    def selesai(self, total_detik):
        self.stream.stop_stream()
        self.stream.close()
        with self.kunci:
            if self.isi_celah:
                self._hening(int(total_detik * self.laju) - self.ditulis)
            self.wav.close()
        return self.ditulis / self.laju, self.puncak / 32767


def cari_loopback(p):
    wasapi = p.get_host_api_info_by_type(pa.paWASAPI)
    keluaran = p.get_device_info_by_index(wasapi["defaultOutputDevice"])
    if keluaran.get("isLoopbackDevice"):
        return keluaran
    for perangkat in p.get_loopback_device_info_generator():
        if keluaran["name"] in perangkat["name"]:
            return perangkat
    raise RuntimeError(f"Perangkat loopback untuk '{keluaran['name']}' tidak ditemukan")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--detik", type=float, default=30)
    parser.add_argument("--keluar", default="rekaman/uji")
    parser.add_argument("--jeda", type=int, default=0, help="hitung mundur sebelum mulai merekam")
    parser.add_argument("--baca", help="file teks yang ditampilkan untuk dibacakan saat merekam")
    args = parser.parse_args()

    folder = Path(args.keluar)
    folder.mkdir(parents=True, exist_ok=True)
    cap = datetime.now().strftime("%d-%m-%Y_%H%M%S")

    p = pa.PyAudio()
    try:
        wasapi = p.get_host_api_info_by_type(pa.paWASAPI)
        mik = p.get_device_info_by_index(wasapi["defaultInputDevice"])
        loop = cari_loopback(p)
        print(f"Mikrofon     : {mik['name']}")
        print(f"Audio sistem : {loop['name']}")
        print()
        print("PENGINGAT: Sudahkah peserta diberi tahu bahwa rapat direkam?")
        print()

        jalur = {
            "mikrofon": PerekamJalur(p, mik, folder / f"Uji-Mikrofon-{cap}.wav", isi_celah=False),
            "sistem": PerekamJalur(p, loop, folder / f"Uji-Sistem-{cap}.wav", isi_celah=True),
        }

        for n in range(args.jeda, 0, -1):
            print(f"\rMulai merekam dalam {n} detik... ", end="", flush=True)
            time.sleep(1)
        print("\rSILAKAN BICARA SEKARANG.          ")
        if args.baca:
            print("\nBacakan teks berikut dengan suara biasa:\n")
            for baris in Path(args.baca).read_text(encoding="utf-8").strip().splitlines():
                print(textwrap.fill(baris, 70, subsequent_indent="   "))
            print()

        t0 = time.monotonic()
        for j in jalur.values():
            j.mulai(t0)
        sisa = args.detik
        while sisa > 0:
            print(f"\rMerekam... sisa {sisa:4.0f} detik ", end="", flush=True)
            time.sleep(min(1, sisa))
            sisa = args.detik - (time.monotonic() - t0)
        print("\rSelesai merekam.               ")

        total = time.monotonic() - t0
        for nama, j in jalur.items():
            durasi, puncak = j.selesai(total)
            tanda = "ADA SUARA" if puncak > 0.02 else "HAMPIR HENING"
            print(f"{nama:9}: {durasi:5.1f} detik, puncak {puncak:5.1%} ({tanda})")
        print(f"\nFile tersimpan di: {folder.resolve()}")
    finally:
        p.terminate()


if __name__ == "__main__":
    main()
