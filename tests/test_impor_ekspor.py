"""Tes Tahap 5g: impor rekaman, ekspor notulen, ganti judul, hapus audio, hapus rapat."""

import math
import wave
from datetime import datetime

import av
import pytest
from docx import Document

from notula import ekspor, impor
from notula.jembatan import Jembatan
from notula.penyimpanan import Penyimpanan, Segmen


def buat_wav(path, detik=1.5, laju=44100, kanal=2):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(kanal)
        w.setsampwidth(2)
        w.setframerate(laju)
        nada = bytearray()
        for i in range(int(detik * laju)):
            s = int(8000 * math.sin(2 * math.pi * 440 * i / laju)).to_bytes(2, "little", signed=True)
            nada += s * kanal
        w.writeframes(bytes(nada))


def buat_m4a(path, detik=1.0, laju=44100):
    """File AAC kecil dibuat dengan av, seperti rekaman ponsel atau Zoom."""
    import numpy as np

    with av.open(str(path), "w") as wadah:
        s = wadah.add_stream("aac", rate=laju)
        s.layout = "mono"
        t = np.arange(int(detik * laju)) / laju
        data = (0.3 * np.sin(2 * np.pi * 440 * t)).astype("float32").reshape(1, -1)
        frame = av.AudioFrame.from_ndarray(data, format="fltp", layout="mono")
        frame.sample_rate = laju
        for p in s.encode(frame):
            wadah.mux(p)
        for p in s.encode(None):
            wadah.mux(p)


@pytest.mark.parametrize("akhiran", [".wav", ".m4a"])
def test_ubah_ke_wav_mono_16k(tmp_path, akhiran):
    sumber = tmp_path / f"rapat_mitra-21-10{akhiran}"
    (buat_wav if akhiran == ".wav" else buat_m4a)(sumber)
    tujuan = tmp_path / "sistem.wav"
    durasi = impor.ubah_ke_wav(sumber, tujuan)
    assert durasi == pytest.approx(1.5 if akhiran == ".wav" else 1.0, abs=0.1)
    with wave.open(str(tujuan)) as w:
        assert (w.getnchannels(), w.getframerate(), w.getsampwidth()) == (1, 16000, 2)
    assert impor.judul_dari_file(sumber) == "rapat mitra 21 10"


def test_file_salah_ditolak_dengan_pesan_jelas(tmp_path):
    teks = tmp_path / "catatan.txt"
    teks.write_text("bukan suara")
    with pytest.raises(impor.FileTidakDidukung, match="belum didukung"):
        impor.ubah_ke_wav(teks, tmp_path / "x.wav")
    rusak = tmp_path / "rusak.mp3"
    rusak.write_bytes(b"bukan mp3 sungguhan" * 10)
    with pytest.raises(impor.FileTidakDidukung):
        impor.ubah_ke_wav(rusak, tmp_path / "y.wav")


@pytest.fixture
def jembatan(tmp_path):
    db, folder = tmp_path / "uji.db", tmp_path / "rekaman"
    dibuang = []

    def buang(path):
        dibuang.append(path.name)
        if path.is_dir():
            import shutil
            shutil.rmtree(path)
        else:
            path.unlink()

    j = Jembatan(db, folder, buang_berkas=buang)
    j.dibuang = dibuang
    return j


def test_impor_membuat_rapat_tanpa_antrean(jembatan, tmp_path):
    sumber = tmp_path / "Rapat Zoom.wav"
    buat_wav(sumber)
    h = jembatan.impor_file(sumber)
    assert h["ok"] and h["durasi"] == "00:01" and h["diproses"] is False
    r = jembatan.ambil_rapat(h["rapat_id"])
    assert (r["judul"], r["asal"], r["status"], r["ada_audio"]) == ("Rapat Zoom", "impor", "Belum ditranskrip", True)
    assert jembatan.impor_file(sumber)["ok"], "file yang sama boleh diimpor lagi"


def test_impor_gagal_tidak_meninggalkan_rapat(jembatan, tmp_path):
    rusak = tmp_path / "rusak.mp3"
    rusak.write_bytes(b"x" * 500)
    h = jembatan.impor_file(rusak)
    assert h["ok"] is False and h["pesan"]
    assert jembatan.daftar_rapat() == []


def isi_rapat(jembatan, tmp_path):
    simpan = Penyimpanan(tmp_path / "uji.db", tmp_path / "rekaman")
    r = simpan.buat_rapat("Persiapan PRK", datetime(2026, 10, 23, 9, 30))
    buat_wav(r.folder / "mikrofon.wav", detik=0.2)
    simpan.selesaikan_rekaman(r.id, 90.0)
    simpan.simpan_segmen(r.id, [Segmen(11.0, 15.0, "sistem", "Pembicara 1", "Undangan sudah dikirim.")])
    simpan.simpan_ringkasan(r.id, "notulen", "# Notulen\n\n## Keputusan\n1. Konsumsi ditunda [00:11]\n\n"
                            "| Tugas | PIC |\n|---|---|\n| Kirim undangan | **Dania** |", "qwen3.5:4b")
    simpan.tutup()
    return r


def test_ekspor_docx_dan_markdown(jembatan, tmp_path):
    r = isi_rapat(jembatan, tmp_path)
    assert ekspor.nama_file(r.judul, r.mulai, ".docx") == "Notulen-Persiapan-PRK-23-10-2026.docx"
    md = jembatan.ekspor_ke(r.id, "notulen", tmp_path / "hasil.md")
    teks = (tmp_path / "hasil.md").read_text(encoding="utf-8")
    assert md["nama"] == "hasil.md"
    assert teks.startswith("# Persiapan PRK\n\n23 Okt 2026 09.30 · 01:30")
    assert "# Notulen" not in teks and "## Keputusan" in teks and "## Transkrip" in teks
    assert "[00:11] Pembicara 1: Undangan sudah dikirim." in teks
    h = jembatan.ekspor_ke(r.id, "notulen", tmp_path / "hasil.docx")
    doc = Document(h["path"])
    isi = [p.text for p in doc.paragraphs]
    assert "Persiapan PRK" in isi and "Konsumsi ditunda [00:11]" in isi
    assert doc.tables[0].rows[1].cells[1].text == "Dania"
    # Tanpa ringkasan template itu: transkrip saja
    jembatan.ekspor_ke(r.id, "wawancara", tmp_path / "tanpa.md")
    assert "## Transkrip" in (tmp_path / "tanpa.md").read_text(encoding="utf-8")


def test_ganti_judul_hapus_audio_hapus_rapat(jembatan, tmp_path):
    r = isi_rapat(jembatan, tmp_path)
    assert jembatan.ganti_judul(r.id, "  ")["ok"] is False
    assert jembatan.ganti_judul(r.id, "  Rapat   PRK  ")["rapat"]["judul"] == "Rapat PRK"
    h = jembatan.hapus_audio(r.id)
    assert h["ok"] and h["rapat"]["ada_audio"] is False and h["rapat"]["ada_transkrip"] is True
    assert jembatan.dibuang == ["mikrofon.wav"]
    assert jembatan.hapus_rapat(r.id) == {"ok": True}
    assert jembatan.ambil_rapat(r.id) is None and not r.folder.exists()


def test_audio_rapat_tanpa_transkrip_tidak_boleh_dihapus(jembatan, tmp_path):
    sumber = tmp_path / "a.wav"
    buat_wav(sumber)
    rid = jembatan.impor_file(sumber)["rapat_id"]
    assert "belum punya transkrip" in jembatan.hapus_audio(rid)["pesan"]
    assert jembatan.dibuang == []


def test_rapat_yang_sedang_diproses_tidak_boleh_dihapus(jembatan, tmp_path):
    r = isi_rapat(jembatan, tmp_path)
    simpan = Penyimpanan(tmp_path / "uji.db", tmp_path / "rekaman")
    simpan.antre(r.id, "ringkas")
    simpan.tutup()
    assert "sedang diproses" in jembatan.hapus_rapat(r.id)["pesan"]
    assert jembatan.ambil_rapat(r.id) is not None and jembatan.dibuang == []


def test_rekaman_aac_yang_ekornya_terpotong_tetap_diimpor(tmp_path):
    """Aplikasi HP yang dihentikan paksa meninggalkan bingkai AAC terakhir setengah jadi."""
    from notula import impor
    from periksa_paket_ios import siapkan

    siapkan(tmp_path / "putus.aac")
    assert 1.7 < impor.ubah_ke_wav(tmp_path / "putus.aac", tmp_path / "h.wav") < 2.2
