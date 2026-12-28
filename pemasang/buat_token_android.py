"""Buat token warna Simak Android dan iOS dari `notula/tampilan/gaya.css`, supaya warnanya sama dengan Simak Windows.

    python pemasang/buat_token_android.py            # tulis TokenSimak.kt dan TokenSimak.swift
    python pemasang/buat_token_android.py --periksa  # hanya cek berkas sudah sesuai (dipakai tes)

Yang dibaca: blok `:root` (terang), `[data-tema="gelap"]` (gelap), dan blok `[data-aksen=...]` per aksen.
Aksen bawaan (biru) adalah nilai `:root` sendiri. Berkas hasil tidak boleh diedit tangan.
"""

import re
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
CSS = AKAR / "notula" / "tampilan" / "gaya.css"
KOTLIN = AKAR / "android" / "app" / "src" / "main" / "java" / "id" / "simak" / "app" / "ui" / "TokenSimak.kt"

SWIFT = AKAR / "ios" / "App" / "TokenSimak.swift"

# (nama variabel CSS, nama kolom Kotlin)
KOLOM = [
    ("kertas", "kertas"), ("kartu", "kartu"), ("isian", "isian"), ("tinta", "tinta"), ("redup", "redup"),
    ("garis", "garis"), ("garis-isian", "garisIsian"), ("nila", "nila"), ("nila-tua", "nilaTua"),
    ("nila-muda", "nilaMuda"), ("on-nila", "onNila"), ("aksen-teks", "aksenTeks"), ("stabilo", "stabilo"),
    ("rekam", "rekam"), ("on-rekam", "onRekam"), ("rekam-muda", "rekamMuda"), ("merah-tua", "merahTua"),
    ("hijau", "hijau"), ("hijau-muda", "hijauMuda"), ("titik-belum", "titikBelum"),
    ("waspada", "waspada"), ("waspada-garis", "waspadaGaris"),
]
AKSEN_KOLOM = ("nila", "nila-tua", "nila-muda", "on-nila", "aksen-teks", "stabilo")
AKSEN = ("teal", "indigo", "hitam", "amber", "oranye")  # urutan pilihan; "biru" adalah bawaan. Hijau tidak ditawarkan.
SUDUT = {"chip": "--sudut-chip", "tombol": "--sudut-tombol", "sedang": "--sudut-sedang", "kartu": "--sudut-kartu"}


def _variabel(isi):
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"--([a-z0-9-]+):\s*([^;]+);", isi)}


def _blok(css, pembuka):
    """Isi blok CSS yang dibuka tepat dengan `pembuka`, digabung bila ada beberapa blok sama."""
    hasil = {}
    for m in re.finditer(r"(?m)^" + re.escape(pembuka) + r"\s*\{(.*?)\n?\}", css, flags=re.S):
        hasil.update(_variabel(m.group(1)))
    return hasil


def baca(css_teks):
    terang = _blok(css_teks, ":root")
    gelap = {**terang, **_blok(css_teks, '[data-tema="gelap"]')}
    aksen = {"biru": ({k: terang[k] for k in AKSEN_KOLOM}, {k: gelap[k] for k in AKSEN_KOLOM})}
    for nama in AKSEN:
        t = {**{k: terang[k] for k in AKSEN_KOLOM}, **{k: v for k, v in _blok(css_teks, f'[data-aksen="{nama}"]').items() if k in AKSEN_KOLOM}}
        g = {**{k: gelap[k] for k in AKSEN_KOLOM}, **{k: v for k, v in _blok(css_teks, f'[data-tema="gelap"][data-aksen="{nama}"]').items() if k in AKSEN_KOLOM}}
        aksen[nama] = (t, g)
    sudut = {k: int(terang[v.lstrip("-")].replace("px", "")) for k, v in SUDUT.items()}
    return terang, gelap, aksen, sudut


def _warna(nilai):
    m = re.fullmatch(r"#([0-9A-Fa-f]{6})", nilai.strip())
    if not m:
        raise ValueError(f"warna bukan #RRGGBB: {nilai!r}")
    return f"Color(0xFF{m.group(1).upper()})"


def _palet(dasar, aksen):
    nilai = {**dasar, **aksen}
    return "Palet(" + ", ".join(f"{kt}={_warna(nilai[css])}" for css, kt in KOLOM) + ")"


def buat(css_teks=None):
    terang, gelap, aksen, sudut = baca(css_teks if css_teks is not None else CSS.read_text(encoding="utf-8"))
    baris = [
        "// Dibuat oleh pemasang/buat_token_android.py dari notula/tampilan/gaya.css. Jangan diedit tangan.",
        "package id.simak.app.ui",
        "",
        "import androidx.compose.ui.graphics.Color",
        "",
        "data class Palet(",
        *[f"    val {kt}: Color," for _, kt in KOLOM],
        ")",
        "",
        "object TokenSimak {",
        f"    const val SUDUT_CHIP = {sudut['chip']}",
        f"    const val SUDUT_TOMBOL = {sudut['tombol']}",
        f"    const val SUDUT_SEDANG = {sudut['sedang']}",
        f"    const val SUDUT_KARTU = {sudut['kartu']}",
        "",
        "    /** Kode aksen yang ditawarkan, sama urutannya dengan Pengaturan > Tampilan di Simak Windows. */",
        "    val DAFTAR_AKSEN = listOf(" + ", ".join(f'"{a}"' for a in ("biru", *AKSEN)) + ")",
        "",
        "    fun palet(gelap: Boolean, aksen: String): Palet = when (aksen) {",
    ]
    for nama in ("biru", *AKSEN):
        t, g = aksen[nama]
        baris.append(f'        "{nama}" -> if (gelap) GELAP_{nama.upper()} else TERANG_{nama.upper()}')
    baris.append("        else -> if (gelap) GELAP_BIRU else TERANG_BIRU")
    baris.append("    }")
    baris.append("")
    for nama in ("biru", *AKSEN):
        t, g = aksen[nama]
        baris.append(f"    private val TERANG_{nama.upper()} = {_palet(terang, t)}")
        baris.append(f"    private val GELAP_{nama.upper()} = {_palet(gelap, g)}")
    baris.append("}")
    return "\n".join(baris) + "\n"


def buat_swift(css_teks=None):
    """iOS memakai aksen bawaan (biru) dan mengikuti mode terang atau gelap sistem."""
    terang, gelap, _, sudut = baca(css_teks if css_teks is not None else CSS.read_text(encoding="utf-8"))
    baris = ["// Dibuat oleh pemasang/buat_token_android.py dari notula/tampilan/gaya.css. Jangan diedit tangan.",
             "import SwiftUI", "", "enum Warna {"]
    for css, nama in KOLOM:
        _warna(terang[css]), _warna(gelap[css])  # menolak nilai yang bukan #RRGGBB
        baris.append(f"    static let {nama} = Color(terang: 0x{terang[css][1:].upper()}, gelap: 0x{gelap[css][1:].upper()})")
    baris += ["}", "", "enum Sudut {", f"    static let tombol: CGFloat = {sudut['tombol']}",
              f"    static let kartu: CGFloat = {sudut['kartu']}", "}"]
    return "\n".join(baris) + "\n"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    beda = False
    for path, hasil in ((KOTLIN, buat()), (SWIFT, buat_swift())):
        if "--periksa" in argv:
            sama = path.exists() and path.read_text(encoding="utf-8") == hasil
            beda = beda or not sama
            print(f"{path.name} " + ("sesuai gaya.css" if sama else "tidak sesuai gaya.css. Jalankan: python pemasang/buat_token_android.py"))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(hasil, encoding="utf-8")
        print(f"Ditulis: {path}")
    return 1 if beda else 0


if __name__ == "__main__":
    sys.exit(main())
