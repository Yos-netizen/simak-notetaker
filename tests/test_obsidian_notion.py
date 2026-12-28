"""Catatan Obsidian dan kiriman Notion. Notion memakai server tiruan di komputer sendiri; tidak ada yang ke internet."""

import json
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from notula import catatan_md, kunci, notion, pengaturan
from notula.jembatan import Jembatan
from notula.penyimpanan import Bab, Penyimpanan, Segmen

TOKEN = "ntn_" + "Ab3" * 14
HALAMAN = "0123456789abcdef0123456789abcdef"
RINGKASAN = "# Notulen\n\n## Keputusan\n1. Lokasi **aula** [01:00]\n\n## Tindak Lanjut\n- Pesan tenda, PIC: Dania [02:00]\n- Cetak undangan"


class NotionTiruan(BaseHTTPRequestHandler):
    diterima, galat = [], []  # galat: [(cara, kode, header)] yang dipakai berurutan untuk cara itu

    def log_message(self, *args):
        pass

    def _jawab(self):
        n = int(self.headers.get("Content-Length") or 0)
        badan = json.loads(self.rfile.read(n)) if n else None
        self.diterima.append((self.command, self.path, badan, self.headers.get("Authorization")))
        kode, tambahan = 200, {}
        if self.galat and self.galat[0][0] == self.command:
            _, kode, tambahan = self.galat.pop(0)
        if kode != 200:
            isi = {"message": f"ditolak {TOKEN}"}
        elif self.command == "GET":
            isi = {"properties": {"Nama": {"type": "title", "title": [{"plain_text": "Arsip Rapat"}]}}}
        elif self.command == "POST":
            isi = {"id": "hal1", "url": "https://www.notion.so/hal1"}
        else:
            isi = {"results": [{"id": f"blok{i}"} for i, _ in enumerate(badan["children"])]}
        data = json.dumps(isi).encode()
        self.send_response(kode)
        for k, v in {"Content-Length": str(len(data)), **tambahan}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = _jawab


@pytest.fixture
def server(monkeypatch):
    s = HTTPServer(("127.0.0.1", 0), NotionTiruan)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    NotionTiruan.diterima, NotionTiruan.galat = [], []
    alamat = f"http://127.0.0.1:{s.server_port}"
    asli = notion.Notion.__init__
    monkeypatch.setattr(notion.Notion, "__init__", lambda self, token=None: asli(self, token, alamat, lambda d: None))
    yield NotionTiruan
    s.shutdown()


@pytest.fixture
def j(tmp_path):
    s = Penyimpanan(tmp_path / "u.db", tmp_path / "r")
    r = s.buat_rapat('Panitia: "final"/2', datetime(2026, 12, 1, 9, 30))
    s.selesaikan_rekaman(r.id, 3600)
    s.simpan_segmen(r.id, [Segmen(0, 5, "sistem", "Rangga", "Halo."), Segmen(6, 9, "sistem", "Rangga", "Mulai."), Segmen(10, 15, "sistem", "Dania", "Baik.")])
    s.simpan_ringkasan(r.id, "notulen", RINGKASAN, "uji")
    s.simpan_bab(r.id, [Bab(0.0, "Pembukaan", "Salam")])
    s.tandai_tugas(r.id, "Cetak undangan", True)
    s.tutup()
    vault = tmp_path / "vault"
    vault.mkdir()
    pengaturan.simpan({"folder_obsidian": str(vault), "notion_halaman": HALAMAN})
    b = Jembatan(tmp_path / "u.db", tmp_path / "r")
    b.id, b.vault = r.id, vault
    return b


def rahasiakan(j):
    s = j._buka()
    s.atur_rahasia(j.id, True)
    s.tutup()


# Obsidian

def test_catatan_obsidian_lengkap_dan_yaml_sah(j):
    yaml = pytest.importorskip("yaml")
    h = j.simpan_obsidian(j.id, "notulen")
    assert h == {"ok": True, "nama": "2026-12-01 09.30 Panitia final 2.md"}
    teks = (j.vault / h["nama"]).read_text(encoding="utf-8")
    kepala = yaml.safe_load(teks.split("---")[1])
    assert kepala["judul"] == 'Panitia: "final"/2' and kepala["durasi_menit"] == 60 and kepala["jam"] == "09:30"
    assert kepala["peserta"] == ["Rangga", "Dania"] and kepala["tags"] == ["rapat"]
    assert "- [ ] Pesan tenda, PIC: Dania [02:00]\n- [x] Cetak undangan" in teks
    assert "1. Lokasi **aula** [01:00]" in teks and "- **00:00** Pembukaan: Salam" in teks
    assert "> [!quote]- Transkrip\n> **00:00 Rangga** Halo." in teks and "# Notulen" not in teks


def test_catatan_yang_sudah_ada_tidak_ditimpa_tanpa_persetujuan(j):
    nama = j.simpan_obsidian(j.id, "notulen")["nama"]
    (j.vault / nama).write_text("catatan saya sendiri", encoding="utf-8")
    assert j.simpan_obsidian(j.id, "notulen") == {"ok": False, "konfirmasi": "ada", "nama": nama}
    assert (j.vault / nama).read_text(encoding="utf-8") == "catatan saya sendiri"
    assert j.simpan_obsidian(j.id, "notulen", "salinan")["nama"].endswith(" (2).md")
    assert (j.vault / nama).read_text(encoding="utf-8") == "catatan saya sendiri"
    assert j.simpan_obsidian(j.id, "notulen", "timpa")["ok"]
    assert "Keputusan" in (j.vault / nama).read_text(encoding="utf-8")
    assert len(list(j.vault.iterdir())) == 2, "berkas sementara tidak tertinggal"


def test_rapat_rahasia_ke_obsidian_minta_persetujuan(j):
    rahasiakan(j)
    assert j.simpan_obsidian(j.id, "notulen") == {"ok": False, "konfirmasi": "rahasia"} and not list(j.vault.iterdir())
    assert j.simpan_obsidian(j.id, "notulen", setuju_rahasia=True)["ok"]


def test_folder_obsidian_hilang_atau_belum_dipilih(j):
    j.vault.rmdir()
    assert j.simpan_obsidian(j.id, "notulen")["perlu_folder"] and j.status_integrasi()["obsidian"]["ada"] is False
    j.lupakan_folder_obsidian()
    assert j.simpan_obsidian(j.id, "notulen")["perlu_folder"]


@pytest.mark.parametrize("judul", ["CON", "a/b\\c:d*?", "...", "[[tautan]] #tag ^blok", "x" * 300, "\x00\n"])
def test_nama_berkas_aman_di_windows_dan_obsidian(judul):
    nama = catatan_md.nama_berkas(judul, datetime(2026, 1, 2, 3, 4))
    assert nama.startswith("2026-01-02 03.04 ") and nama.endswith(".md") and len(nama) < 110
    assert not set(nama) & set('\\/:*?"<>|#^[]\x00\n') and not nama[:-3].endswith((".", " "))


# Notion

def test_id_halaman_dari_tautan():
    assert notion.id_halaman(f"https://www.notion.so/ruang/Arsip-Rapat-{HALAMAN}?v=ffffffffffffffffffffffffffffffff") == HALAMAN
    assert notion.id_halaman("01234567-89ab-cdef-0123-456789abcdef") == HALAMAN
    assert notion.id_halaman("https://contoh.com") is None and notion.id_halaman("") is None


def test_hubungkan_menyimpan_token_hanya_bila_uji_berhasil(j, server):
    server.galat = [("GET", 404, {})]
    h = j.hubungkan_notion(TOKEN, HALAMAN)
    assert not h["ok"] and "Connections" in h["pesan"] and not kunci.ada("notion")
    h = j.hubungkan_notion(TOKEN, HALAMAN)
    assert h["ok"] and h["notion"] == {"terhubung": True, "judul": "Arsip Rapat"} and kunci.baca("notion") == TOKEN
    assert TOKEN not in json.dumps(h) and TOKEN not in json.dumps(pengaturan.baca())
    assert j.putuskan_notion()["notion"]["terhubung"] is False and not kunci.ada("notion")


def test_kirim_membuat_halaman_dengan_todo_dan_transkrip_terlipat(j, server):
    kunci.simpan("notion", TOKEN)
    assert j.kirim_notion(j.id, "notulen") == {"ok": True}
    buat, lipat, isi = server.diterima
    assert buat[:2] == ("POST", "/v1/pages") and buat[2]["parent"]["page_id"] == HALAMAN and buat[3] == f"Bearer {TOKEN}"
    jenis = [b["type"] for b in buat[2]["children"]]
    assert jenis == ["paragraph", "heading_2", "numbered_list_item", "heading_2", "to_do", "to_do"]
    assert [b["to_do"]["checked"] for b in buat[2]["children"][4:]] == [False, True]
    assert lipat[1] == "/v1/blocks/hal1/children" and lipat[2]["children"][0]["type"] == "toggle"
    assert isi[1] == "/v1/blocks/blok0/children"
    giliran = ["".join(t["text"]["content"] for t in b["paragraph"]["rich_text"]) for b in isi[2]["children"]]
    assert giliran == ["00:00 Rangga Halo. Mulai.", "00:10 Dania Baik."]


def test_kirim_tanpa_transkrip_hanya_satu_permintaan(j, server):
    kunci.simpan("notion", TOKEN)
    assert j.kirim_notion(j.id, "notulen", False)["ok"] and len(server.diterima) == 1


def test_rapat_rahasia_tidak_pernah_sampai_ke_notion(j, server):
    kunci.simpan("notion", TOKEN)
    rahasiakan(j)
    h = j.kirim_notion(j.id, "notulen")
    assert not h["ok"] and "Rahasia" in h["pesan"] and server.diterima == []


def test_batas_notion_dipatuhi_untuk_rapat_panjang(j, server):
    kunci.simpan("notion", TOKEN)
    s = j._buka()
    s.simpan_segmen(j.id, [Segmen(i, i + 1, "sistem", f"P{i % 2}", "kata " * 900) for i in range(250)])
    s.simpan_ringkasan(j.id, "panjang", "## A\n" + "- butir\n" * 230, "uji")
    s.tutup()
    assert j.kirim_notion(j.id, "panjang")["ok"]
    for _, _, badan, _ in server.diterima:
        assert len(badan["children"]) <= 100
        for b in badan["children"]:
            assert all(len(t["text"]["content"]) <= 2000 for t in b[b["type"]]["rich_text"])
    assert sum(len(d[2]["children"]) for d in server.diterima) == 1 + 1 + 230 + 1 + 250


def test_429_diulang_tetapi_galat_server_tidak(j, server):
    kunci.simpan("notion", TOKEN)
    server.galat = [("POST", 429, {"Retry-After": "1"})]
    assert j.kirim_notion(j.id, "notulen")["ok"] and [d[0] for d in server.diterima].count("POST") == 2
    server.diterima.clear()
    server.galat = [("POST", 502, {})]
    h = j.kirim_notion(j.id, "notulen")
    assert not h["ok"] and len(server.diterima) == 1 and TOKEN not in h["pesan"]


def test_gagal_di_tengah_memberi_tahu_halaman_belum_lengkap(j, server):
    kunci.simpan("notion", TOKEN)
    server.galat = [("PATCH", 500, {})]
    h = j.kirim_notion(j.id, "notulen")
    assert not h["ok"] and h["sebagian"] and "belum lengkap" in h["pesan"]


def test_tabel_markdown_menjadi_tabel_notion():
    blok = notion.markdown_ke_blok("| Tugas | PIC |\n|---|---|\n| Tenda | Dania |\n| Kursi |\n\nSelesai")
    assert [b["type"] for b in blok] == ["table", "paragraph"]
    t = blok[0]["table"]
    assert t["table_width"] == 2 and len(t["children"]) == 3 and all(len(b["table_row"]["cells"]) == 2 for b in t["children"])
