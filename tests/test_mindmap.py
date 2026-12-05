"""Peta pikiran pembicaraan. Semua isi fiktif."""

import xml.dom.minidom

from notula.mindmap import ke_markdown, ke_svg, susun_peta
from notula.penyimpanan import Bab, Segmen

BAB = [Bab(0.0, "Pembukaan", "Pak Rangga membuka rapat."), Bab(120.0, "Anggaran", "Anggaran bulan depan dibahas.")]
SEG = [Segmen(1, 5, "sistem", "Rangga", "Halo."), Segmen(6, 9, "sistem", "Dania", "Ya."), Segmen(10, 12, "sistem", "Rangga", "Lanjut."),
       Segmen(130, 140, "sistem", "Dania", "Anggaran naik.")]
RINGKASAN = ("## Ringkasan\nIsi.\n\n## Keputusan\n1. Anggaran disetujui. [02:10]\n2. Rapat berikutnya Senin.\n\n"
             "## Tindak Lanjut\n- Kirim data, PIC: **Dania**, tenggat: Jumat [02:30]\n\n## Poin Penting\n- Tidak ikut karena ada bab")


def test_cabang_dari_bab_dengan_pembicara_dan_bagian_tambahan():
    p = susun_peta("Rapat Anggaran", BAB, SEG, RINGKASAN)
    assert p["pusat"] == "Rapat Anggaran"
    judul = [c["judul"] for c in p["cabang"]]
    assert judul == ["Pembukaan", "Anggaran", "Keputusan", "Tindak Lanjut"], "bagian lain tidak ikut bila bab ada"
    assert p["cabang"][0]["anak"] == ["Pak Rangga membuka rapat.", "Bicara: Rangga, Dania"]
    assert p["cabang"][1]["anak"][-1] == "Bicara: Dania" and p["cabang"][1]["waktu"] == "02:00"
    assert p["cabang"][2]["anak"] == ["Anggaran disetujui.", "Rapat berikutnya Senin."], "nomor dan rujukan waktu dibuang"
    assert p["cabang"][3]["anak"] == ["Kirim data, PIC: Dania, tenggat: Jumat"], "tanda tebal dibuang"


def test_tanpa_bab_memakai_bagian_ringkasan():
    p = susun_peta("Rapat", [], SEG, RINGKASAN)
    assert [c["judul"] for c in p["cabang"]] == ["Keputusan", "Tindak Lanjut", "Poin Penting"]


def test_tanpa_bahan_cabang_kosong():
    assert susun_peta("Rapat", [], [], "")["cabang"] == []


def test_batas_cabang_dan_anak_dan_teks():
    bab = [Bab(float(i), f"Bab {i}", "x" * 500) for i in range(30)]
    p = susun_peta("R", bab, [])
    assert len(p["cabang"]) == 12 and all(len(a) <= 110 for c in p["cabang"] for a in c["anak"])


def test_svg_valid_dan_karakter_khusus_diloloskan():
    p = susun_peta("Rapat <A> & \"B\"", [Bab(0.0, "Judul <script>alert(1)</script>", "Isi & tanda \"kutip\"")], SEG)
    svg, lebar, tinggi = ke_svg(p)
    xml.dom.minidom.parseString(svg)  # harus XML sah
    assert "<script>" not in svg and "&lt;script&gt;" in svg
    assert lebar > 0 and tinggi > 0 and 'role="img"' in svg


def test_svg_peta_besar_tetap_sah_dan_tinggi_menyesuaikan():
    bab = [Bab(float(i * 60), f"Topik {i}", "Penjelasan panjang " * 8) for i in range(12)]
    kecil = ke_svg(susun_peta("R", bab[:2], SEG))
    besar = ke_svg(susun_peta("R", bab, SEG))
    xml.dom.minidom.parseString(besar[0])
    assert besar[2] > kecil[2]


def test_markdown():
    md = ke_markdown(susun_peta("Rapat Anggaran", BAB, SEG, RINGKASAN))
    assert md.startswith("# Rapat Anggaran\n\n## Pembukaan [00:00]\n- Pak Rangga membuka rapat.")
    assert "## Keputusan\n- Anggaran disetujui." in md


# Jembatan

import base64
from datetime import datetime

import pytest

from notula.jembatan import Jembatan
from notula.penyimpanan import Penyimpanan

PNG_MINI = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"x" * 20).decode()


@pytest.fixture
def jembatan(tmp_path):
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    s = Penyimpanan(db, folder)
    r = s.buat_rapat("Rapat Anggaran", datetime(2026, 12, 5, 9, 0))
    s.selesaikan_rekaman(r.id, 200.0)
    s.simpan_segmen(r.id, SEG)
    s.simpan_bab(r.id, BAB)
    s.simpan_ringkasan(r.id, "notulen", RINGKASAN, "qwen3.5:4b")
    kosong = s.buat_rapat("Tanpa bahan", datetime(2026, 12, 5, 10, 0))
    s.selesaikan_rekaman(kosong.id, 10.0)
    s.tutup()
    j = Jembatan(db, folder)
    j.rid, j.kosong, j.tmp = r.id, kosong.id, tmp_path
    return j


def test_jembatan_peta_ada_dan_kosong(jembatan):
    h = jembatan.peta_pikiran(jembatan.rid, "notulen")
    assert h["ada"] and h["svg"].startswith("<svg") and h["cabang"] == 4
    assert jembatan.peta_pikiran(jembatan.kosong, "notulen") == {"ada": False}


def test_simpan_peta_markdown_dan_png(jembatan, monkeypatch):
    from pathlib import Path

    tujuan = {}
    monkeypatch.setattr(jembatan, "_dialog", lambda jenis, **kw: Path(jembatan.tmp) / tujuan["nama"])
    tujuan["nama"] = "peta"
    h = jembatan.simpan_peta(jembatan.rid, "notulen", "md")
    assert h["ok"] and h["nama"] == "peta.md" and (jembatan.tmp / "peta.md").read_text(encoding="utf-8").startswith("# Rapat Anggaran")
    h = jembatan.simpan_peta(jembatan.rid, "notulen", "png", PNG_MINI)
    assert h["ok"] and (jembatan.tmp / "peta.png").read_bytes().startswith(b"\x89PNG")


@pytest.mark.parametrize("isi", [None, "", "bukan-base64!!", base64.b64encode(b"<html>bukan png</html>").decode()])
def test_simpan_peta_png_menolak_isi_bukan_png(jembatan, monkeypatch, isi):
    monkeypatch.setattr(jembatan, "_dialog", lambda *a, **k: pytest.fail("dialog tidak boleh dibuka"))
    assert jembatan.simpan_peta(jembatan.rid, "notulen", "png", isi)["ok"] is False


def test_simpan_peta_format_asing_dan_tanpa_bahan(jembatan, monkeypatch):
    monkeypatch.setattr(jembatan, "_dialog", lambda *a, **k: pytest.fail("dialog tidak boleh dibuka"))
    assert jembatan.simpan_peta(jembatan.rid, "notulen", "exe")["ok"] is False
    assert jembatan.simpan_peta(jembatan.kosong, "notulen", "md")["ok"] is False


def test_simpan_peta_dibatalkan_pengguna(jembatan, monkeypatch):
    monkeypatch.setattr(jembatan, "_dialog", lambda *a, **k: None)
    assert jembatan.simpan_peta(jembatan.rid, "notulen", "md") == {"ok": False, "batal": True}


def _tulis_antrean(jembatan, **hasil):
    s = Penyimpanan(jembatan.db_path if hasattr(jembatan, "db_path") else jembatan.tmp / "uji.db", jembatan.tmp / "rekaman")
    s.perbarui_antrean(jembatan.rid, hasil=hasil)
    s.tutup()


def test_lama_ringkasan_hanya_untuk_template_yang_cocok(jembatan):
    from notula.antrean import Antrean

    Antrean(jembatan.tmp / "uji.db", jembatan.tmp / "rekaman", lambda: None, lambda: None, lambda: None).tambah(jembatan.rid)
    _tulis_antrean(jembatan, template="notulen", detik_ringkasan=80)
    assert jembatan.ambil_ringkasan(jembatan.rid, "notulen")["lama"] == "1 menit 20 detik"
    assert jembatan.ambil_ringkasan(jembatan.rid, "notulen")["lama"] is not None
    # template lain yang dibuat belakangan tidak boleh memakai waktu milik template notulen
    s = Penyimpanan(jembatan.tmp / "uji.db", jembatan.tmp / "rekaman")
    s.simpan_ringkasan(jembatan.rid, "tindak", "# Tindak\n- Satu", "qwen3.5:4b")
    s.tutup()
    assert jembatan.ambil_ringkasan(jembatan.rid, "tindak")["lama"] is None


def test_peta_mengikuti_ringkasan_dan_kode_template(jembatan):
    tanpa = jembatan.peta_pikiran(jembatan.rid, "notulen")["cabang"]
    s = Penyimpanan(jembatan.tmp / "uji.db", jembatan.tmp / "rekaman")
    s.simpan_ringkasan(jembatan.rid, "tindak", "## Keputusan\n- Dari template lain", "qwen3.5:4b")
    s.tutup()
    h = jembatan.peta_pikiran(jembatan.rid, "tindak")
    assert h["ada"] and "Dari template lain" in h["svg"]
    assert "Dari template lain" not in jembatan.peta_pikiran(jembatan.rid, "notulen")["svg"]
    assert tanpa == jembatan.peta_pikiran(jembatan.rid, "notulen")["cabang"]
