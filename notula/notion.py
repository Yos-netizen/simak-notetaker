"""Kirim notulen ke Notion sebagai halaman baru, lewat token integrasi internal milik pemakai.

Notion adalah layanan awan: rapat Rahasia ditolak di sini juga, tidak hanya di tampilan. Token ada di Windows Credential
Manager. Batas Notion yang ditangani (developers.notion.com/reference/request-limits): 100 blok per permintaan, 2000 huruf
per teks, rata-rata 3 permintaan per detik (429 dengan Retry-After).
"""

import json
import re
import time
import urllib.error
import urllib.request

from notula import kunci as brankas
from notula.catatan_md import beri_centang
from notula.transkrip_awan import _PEMBUKA
from notula.transkripsi import jam

ALAMAT = "https://api.notion.com"
VERSI = "2022-06-28"
NAMA_KUNCI = "notion"
MAKS_BLOK = 100
MAKS_TEKS = 1900  # batasnya 2000; sisanya untuk emoji, yang bisa dihitung dua
JEDA_MAKS = 30


class GalatNotion(Exception):
    """Pesan siap tampil. `alamat` terisi bila halaman terlanjur dibuat tetapi isinya belum lengkap."""

    def __init__(self, pesan, alamat=""):
        super().__init__(pesan)
        self.alamat = alamat


def id_halaman(teks):
    """Id 32 huruf dari tautan atau id Notion, atau None. Bagian sesudah '?' (misalnya id tampilan) diabaikan."""
    m = re.search(r"([0-9a-f]{32})$", (teks or "").strip().split("?")[0].split("#")[0].replace("-", "").lower())
    return m.group(1) if m else None


def teks_kaya(teks):
    """Teks dengan **tebal** menjadi rich_text, dipotong menurut batas Notion."""
    hasil = []
    for bagian in re.split(r"(\*\*[^*]+\*\*)", teks):
        tebal = len(bagian) > 4 and bagian.startswith("**") and bagian.endswith("**")
        isi = bagian[2:-2] if tebal else bagian
        for i in range(0, len(isi), MAKS_TEKS):
            hasil.append({"type": "text", "text": {"content": isi[i:i + MAKS_TEKS]}, "annotations": {"bold": tebal}})
    return hasil[:MAKS_BLOK]


def _blok(jenis, teks, **lain):
    return {"object": "block", "type": jenis, jenis: {"rich_text": teks_kaya(teks), **lain}}


def _tabel(baris):
    sel = [[c.strip() for c in b.strip().strip("|").split("|")] for b in baris if not re.fullmatch(r"\|?[\s:|-]+\|?", b.strip())]
    lebar = max(len(b) for b in sel)
    blok = []
    for i in range(0, len(sel), MAKS_BLOK):
        blok.append({"object": "block", "type": "table", "table": {
            "table_width": lebar, "has_column_header": i == 0, "has_row_header": False,
            "children": [{"object": "block", "type": "table_row", "table_row": {
                "cells": [teks_kaya(c) for c in b + [""] * (lebar - len(b))]}} for b in sel[i:i + MAKS_BLOK]]}})
    return blok


def markdown_ke_blok(md):
    blok, tabel = [], []
    for baris in md.splitlines() + [""]:
        if baris.strip().startswith("|"):
            tabel.append(baris)
            continue
        if tabel:
            blok += _tabel(tabel) if any(re.search(r"[^\s:|-]", b) for b in tabel) else []
            tabel = []
        t = baris.strip()
        if not t or re.fullmatch(r"-{3,}|\*{3,}", t):
            continue
        if m := re.match(r"(#{1,6})\s+(.*)", t):
            blok.append(_blok(f"heading_{min(3, len(m[1]))}", m[2]))
        elif m := re.match(r"[-*]\s+\[([ xX])\]\s+(.*)", t):
            blok.append(_blok("to_do", m[2], checked=m[1] != " "))
        elif m := re.match(r"[-*]\s+(.*)", t):
            blok.append(_blok("bulleted_list_item", m[1]))
        elif m := re.match(r"\d+[.)]\s+(.*)", t):
            blok.append(_blok("numbered_list_item", m[1]))
        else:
            blok.append(_blok("paragraph", t))
    return blok


def blok_transkrip(segmen):
    """Satu paragraf per giliran bicara, bukan per kalimat: rapat satu jam cukup beberapa permintaan."""
    giliran = []
    for s in segmen:
        if giliran and giliran[-1][1] == s.pembicara and len(giliran[-1][2]) + len(s.teks) < MAKS_TEKS:
            giliran[-1][2] += " " + s.teks
        else:
            giliran.append([s.mulai, s.pembicara, s.teks])
    return [_blok("paragraph", f"**{jam(m)} {p.replace('*', '')}** {t}") for m, p, t in giliran]


def _pesan_galat(kode, isi):
    if kode == 401:
        return "Token Notion ditolak. Salin ulang token integrasinya."
    if kode in (403, 404):
        return "Halaman tujuan tidak ditemukan. Di Notion, buka halaman itu, lalu hubungkan integrasi Anda lewat menu titik tiga, Connections."
    if kode == 429:
        return "Notion sedang membatasi permintaan. Coba lagi beberapa menit lagi."
    try:
        pesan = json.loads(isi).get("message", "")
    except (ValueError, AttributeError):
        pesan = ""
    return f"Notion menolak permintaan (kode {kode}). {pesan[:200]}".strip()


class Notion:
    def __init__(self, token=None, alamat=ALAMAT, tidur=time.sleep):
        self._token = token or brankas.baca(NAMA_KUNCI) or ""
        self._alamat, self._tidur = alamat, tidur
        if not self._token:
            raise GalatNotion("Token Notion belum disimpan.")

    def _minta(self, cara, jalur, badan=None):
        for percobaan in range(4):
            req = urllib.request.Request(self._alamat + jalur, json.dumps(badan).encode() if badan is not None else None, {
                "Authorization": f"Bearer {self._token}", "Notion-Version": VERSI, "Content-Type": "application/json"}, method=cara)
            try:
                with _PEMBUKA.open(req, timeout=60) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                # Hanya 429 yang diulang: galat 5xx bisa berarti blok sudah masuk, dan mengulangnya menggandakan isi
                if e.code == 429 and percobaan < 3:
                    jeda = e.headers.get("Retry-After") or ""
                    e.close()
                    self._tidur(min(JEDA_MAKS, float(jeda)) if jeda.isdigit() else 2 ** percobaan)
                    continue
                raise GalatNotion(brankas.bersihkan(_pesan_galat(e.code, e.read(4000)), self._token)) from None
            except (urllib.error.URLError, OSError, ValueError):
                raise GalatNotion("Notion tidak bisa dihubungi. Periksa internet.") from None

    def uji(self, induk):
        """Judul halaman tujuan. Membuktikan token sah dan halamannya sudah dihubungkan ke integrasi."""
        h = self._minta("GET", f"/v1/pages/{induk}")
        for isi in (h.get("properties") or {}).values():
            if isi.get("type") == "title":
                return "".join(t.get("plain_text", "") for t in isi["title"]) or "Tanpa judul"
        return "Tanpa judul"

    def _tambah(self, induk, blok):
        hasil = []
        for i in range(0, len(blok), MAKS_BLOK):
            hasil += self._minta("PATCH", f"/v1/blocks/{induk}/children", {"children": blok[i:i + MAKS_BLOK]}).get("results", [])
        return hasil

    def kirim(self, induk, rapat, keterangan, ringkasan, segmen, selesai=frozenset(), dengan_transkrip=True):
        """Buat satu halaman di bawah `induk`; mengembalikan alamat webnya."""
        if rapat.rahasia:
            raise GalatNotion("Rapat bertanda Rahasia tidak dikirim ke Notion.")
        isi = re.sub(r"^# .*\n?", "", (ringkasan or "").strip(), count=1)
        blok = [_blok("paragraph", keterangan)] + markdown_ke_blok(beri_centang(isi, selesai))
        halaman = self._minta("POST", "/v1/pages", {
            "parent": {"type": "page_id", "page_id": induk},
            "properties": {"title": {"title": [{"type": "text", "text": {"content": rapat.judul[:MAKS_TEKS]}}]}},
            "children": blok[:MAKS_BLOK]})
        alamat = halaman.get("url", "")
        try:
            self._tambah(halaman["id"], blok[MAKS_BLOK:])
            if dengan_transkrip and segmen:
                lipat = self._tambah(halaman["id"], [_blok("toggle", "Transkrip")])
                self._tambah(lipat[0]["id"], blok_transkrip(segmen))
        except (GalatNotion, KeyError, IndexError) as e:
            alasan = str(e) if isinstance(e, GalatNotion) else "Jawaban Notion tidak lengkap."
            raise GalatNotion(f"Halaman sudah dibuat di Notion, tetapi isinya belum lengkap. {alasan}", alamat) from None
        return alamat
