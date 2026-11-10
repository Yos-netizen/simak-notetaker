"""Ekspor notulen ke Word (DOCX) atau Markdown, dengan nama Notulen-Judul-DD-MM-YYYY.

Yang dikenali dari Markdown ringkasan: judul (#, ##, ###), daftar bernomor, daftar berbutir,
tabel, **tebal**, dan paragraf biasa. Rujukan waktu [mm:ss] diberi warna supaya mudah dicari.
"""

import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Pt, RGBColor

POLA_WAKTU = re.compile(r"(\[\d{2}:\d{2}(?::\d{2})?\])")
WARNA_RUJUKAN = RGBColor(0x2F, 0x3F, 0x95)  # nila Simak


def nama_file(judul, waktu, akhiran):
    aman = re.sub(r"[^\w]+", "-", judul, flags=re.UNICODE).strip("-")[:60] or "Rapat"
    return f"Notulen-{aman}-{waktu:%d-%m-%Y}{akhiran}"


def susun_markdown(judul, keterangan, ringkasan, transkrip):
    """Satu dokumen: ringkasan (bila ada) lalu transkrip lengkap."""
    bagian = [f"# {judul}", keterangan]
    if ringkasan:
        # Judul utama ringkasan diganti judul rapat supaya tidak dobel
        bagian.append(re.sub(r"^# .*\n?", "", ringkasan.strip(), count=1).strip())
    if transkrip:
        bagian.append("## Transkrip\n\n" + "\n\n".join(transkrip.strip().splitlines()))
    return "\n\n".join(b for b in bagian if b) + "\n"


def tulis_teks(paragraf, teks):
    """Tulis teks dengan **tebal** dan rujukan [mm:ss] diberi warna."""
    for potongan in re.split(r"(\*\*[^*]+\*\*)", teks):
        tebal = potongan.startswith("**") and potongan.endswith("**")
        isi = potongan[2:-2] if tebal else potongan
        for bagian in POLA_WAKTU.split(isi):
            if not bagian:
                continue
            run = paragraf.add_run(bagian)
            run.bold = tebal
            if POLA_WAKTU.fullmatch(bagian):
                run.font.color.rgb = WARNA_RUJUKAN
                run.bold = True


def sel_tabel(baris):
    return [k.strip() for k in baris.strip().strip("|").split("|")]


def buat_dokumen(markdown):
    doc = Document()
    gaya = doc.styles["Normal"]
    gaya.font.name = "Calibri"
    gaya.font.size = Pt(11)

    baris = markdown.splitlines()
    i = 0
    while i < len(baris):
        b = baris[i].rstrip()
        if not b.strip():
            i += 1
            continue
        if b.startswith("|"):
            blok = []
            while i < len(baris) and baris[i].strip().startswith("|"):
                blok.append(baris[i])
                i += 1
            kepala = sel_tabel(blok[0])
            tabel = doc.add_table(rows=1, cols=len(kepala))
            tabel.style = "Table Grid"
            tabel.alignment = WD_TABLE_ALIGNMENT.CENTER
            for sel, teks in zip(tabel.rows[0].cells, kepala):
                sel.text = ""
                tulis_teks(sel.paragraphs[0], f"**{teks}**")
            for r in (sel_tabel(x) for x in blok[2:]):
                for sel, teks in zip(tabel.add_row().cells, r):
                    sel.text = ""
                    tulis_teks(sel.paragraphs[0], teks)
            continue
        if b.startswith("### "):
            doc.add_heading(b[4:], level=3)
        elif b.startswith("## "):
            doc.add_heading(b[3:], level=2)
        elif b.startswith("# "):
            doc.add_heading(b[2:], level=1)
        elif re.match(r"^\d+\.\s", b):
            tulis_teks(doc.add_paragraph(style="List Number"), re.sub(r"^\d+\.\s+", "", b))
        elif re.match(r"^[-*]\s", b):
            tulis_teks(doc.add_paragraph(style="List Bullet"), b[2:])
        else:
            tulis_teks(doc.add_paragraph(), b)
        i += 1

    catatan = doc.add_paragraph()
    run = catatan.add_run("Rujukan [mm:ss] menunjuk waktu di rekaman dan transkrip. Dibuat dengan Simak.")
    run.italic = True
    run.font.size = Pt(9)
    return doc


def simpan_berkas(markdown, path):
    """Simpan sebagai .docx atau .md sesuai akhiran nama file."""
    path = Path(path)
    if path.suffix.lower() == ".docx":
        buat_dokumen(markdown).save(str(path))
    else:
        path.write_text(markdown, encoding="utf-8")
    return path
