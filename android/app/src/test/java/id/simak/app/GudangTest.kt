package id.simak.app

import id.simak.app.data.Gudang
import id.simak.app.data.Momen
import id.simak.app.data.Rapat
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.OffsetDateTime
import java.time.ZoneOffset

class GudangTest {
    @get:Rule
    val folder = TemporaryFolder()

    private var urutan = 0
    private var waktu = OffsetDateTime.of(2026, 12, 13, 9, 30, 0, 0, ZoneOffset.ofHours(7))

    private fun gudang() = Gudang(
        File(folder.root, "rapat"), sekarang = { waktu }, buatUid = { "uid-" + (++urutan).toString().padStart(8, '0') },
    )

    @Test
    fun `rapat baru punya judul bawaan, waktu berzona, dan folder`() {
        val g = gudang()
        val r = g.buat("")
        assertEquals("Rapat 13-12-2026 09.30", r.judul)
        assertEquals("2026-12-13T09:30:00+07:00", r.mulai)
        assertTrue(g.folder(r.uid).isDirectory)
        assertEquals(r, g.ambil(r.uid))
        assertFalse(r.selesai)
    }

    @Test
    fun `daftar menaruh rapat terbaru di atas dan melewati folder rusak`() {
        val g = gudang()
        val a = g.buat("Pertama")
        waktu = waktu.plusHours(2)
        val b = g.buat("Kedua")
        File(folder.root, "rapat/rusak").mkdirs()
        File(folder.root, "rapat/rusak/rapat.json").writeText("{bukan json")
        assertEquals(listOf(b.uid, a.uid), g.daftar().map { it.uid })
    }

    @Test
    fun `catatan dirapikan, dipotong, dan diurutkan menurut detik`() {
        val g = gudang()
        val r = g.buat("Uji")
        g.tambahMomen(r.uid, Momen(30.0, Momen.CATATAN, "  Anggaran \n naik   10%  "))
        g.tambahMomen(r.uid, Momen(5.0, Momen.TANDA, "teks tanda diabaikan"))
        g.tambahMomen(r.uid, Momen(10.0, Momen.CATATAN, "   "))
        g.tambahMomen(r.uid, Momen(-4.0, Momen.CATATAN, "x".repeat(900)))
        val momen = g.ambil(r.uid)!!.momen
        assertEquals(listOf(0.0, 5.0, 30.0), momen.map { it.detik })
        assertEquals(Gudang.BATAS_TEKS, momen[0].teks.length)
        assertEquals("", momen[1].teks)
        assertEquals("Anggaran naik 10%", momen[2].teks)
    }

    @Test
    fun `hapus momen memakai indeks dan mengabaikan indeks yang salah`() {
        val g = gudang()
        val r = g.buat("Uji")
        g.tambahMomen(r.uid, Momen(1.0, Momen.TANDA))
        g.tambahMomen(r.uid, Momen(2.0, Momen.CATATAN, "b"))
        g.hapusMomen(r.uid, 7)
        assertEquals(2, g.ambil(r.uid)!!.momen.size)
        g.hapusMomen(r.uid, 0)
        assertEquals(listOf("b"), g.ambil(r.uid)!!.momen.map { it.teks })
    }

    @Test
    fun `judul dan jenis diubah, jenis yang tidak dikenal diabaikan, uid dan waktu tidak berubah`() {
        val g = gudang()
        val r = g.buat("Lama")
        g.ubahJudul(r.uid, "  Baru   sekali ")
        g.ubahJudul(r.uid, "   ")
        g.ubahJenis(r.uid, "online")
        g.ubahJenis(r.uid, "ngawur")
        g.ubahRahasia(r.uid, true)
        val a = g.ambil(r.uid)!!
        assertEquals("Baru sekali", a.judul)
        assertEquals("online", a.jenis)
        assertTrue(a.rahasia)
        assertEquals(r.uid, a.uid)
        assertEquals(r.mulai, a.mulai)
    }

    @Test
    fun `rekaman yang terputus dikenali sampai ditandai selesai`() {
        val g = gudang()
        val r = g.buat("Putus")
        assertEquals(listOf(r.uid), g.terputus().map { it.uid })
        g.selesaikan(r.uid, "audio.ogg", 61.0)
        assertTrue(g.terputus().isEmpty())
        val s = g.ambil(r.uid)!!
        assertEquals("audio.ogg", s.audio)
        assertEquals(61.0, s.durasiDetik!!, 0.0)
        assertTrue(s.selesai)
    }

    @Test
    fun `rekaman terputus dipulihkan, yang berisi catatan dipertahankan, dan yang kosong dibuang`() {
        val g = gudang()
        val ada = g.buat("Ada suara")
        File(g.folder(ada.uid), "audio.ogg").writeBytes(ByteArray(100))
        val catatanSaja = g.buat("Hanya catatan")
        g.tambahMomen(catatanSaja.uid, Momen(9.0, Momen.CATATAN, "penting"))
        val kosong = g.buat("Kosong")
        val berjalan = g.buat("Sedang berjalan")
        File(g.folder(berjalan.uid), "audio.ogg").writeBytes(ByteArray(100))

        val pulih = g.pulihkan(kecuali = berjalan.uid) { 42.5 }

        assertEquals(listOf(ada.uid), pulih)
        assertTrue(g.ambil(ada.uid)!!.selesai)
        assertEquals(42.5, g.ambil(ada.uid)!!.durasiDetik!!, 0.0)
        assertNotNull(g.ambil(catatanSaja.uid))
        assertFalse(g.ambil(catatanSaja.uid)!!.selesai)
        assertNull(g.ambil(kosong.uid))
        assertFalse(g.ambil(berjalan.uid)!!.selesai)
    }

    @Test
    fun `durasi pulihan memakai momen terakhir bila suara tidak terbaca`() {
        val g = gudang()
        val r = g.buat("Putus")
        g.tambahMomen(r.uid, Momen(30.0, Momen.TANDA))
        File(g.folder(r.uid), "audio.ogg").writeBytes(ByteArray(100))
        g.pulihkan(null) { null }
        assertEquals(30.0, g.ambil(r.uid)!!.durasiDetik!!, 0.0)
    }

    @Test
    fun `hapus menghilangkan folder dan isinya`() {
        val g = gudang()
        val r = g.buat("Hapus")
        File(g.folder(r.uid), "audio.ogg").writeBytes(ByteArray(10))
        assertTrue(g.hapus(r.uid))
        assertNull(g.ambil(r.uid))
        assertFalse(g.folder(r.uid).exists())
    }

    @Test(expected = IllegalArgumentException::class)
    fun `id rapat yang mencoba keluar folder ditolak`() {
        gudang().folder("../../etc")
    }

    @Test
    fun `semua kolom bertahan setelah disimpan dan dibaca lagi`() {
        val g = gudang()
        val r = g.buat("Lengkap", asal = Rapat.ASAL_IMPOR, jenis = Rapat.JENIS_CAMPURAN)
        g.tambahMomen(r.uid, Momen(3.5, Momen.CATATAN, "isi"))
        g.ubahRahasia(r.uid, true)
        g.selesaikan(r.uid, "audio.m4a", 99.0)
        val baru = Gudang(File(folder.root, "rapat")).ambil(r.uid)
        assertNotNull(baru)
        assertEquals(g.ambil(r.uid), baru)
    }

    @Test
    fun `pemotongan tidak memecah emoji dan karakter kontrol dibuang`() {
        val teks = "a".repeat(499) + "\uD83D\uDE00" + "zzz"
        val hasil = Gudang.rapatkan(teks, 500)
        assertEquals(499, hasil.length)
        assertFalse(Character.isHighSurrogate(hasil.last()))
        assertEquals("a b c", Gudang.rapatkan("a\u0000b\u0007\n c", 50))
        val g = gudang()
        val r = g.buat("Uji")
        g.tambahMomen(r.uid, Momen(1.0, Momen.CATATAN, "b".repeat(499) + "\uD83D\uDE00"))
        val simpan = g.ambil(r.uid)!!.momen[0].teks
        assertFalse(Character.isHighSurrogate(simpan.last()))
    }

    @Test
    fun `banyak utas menambah catatan bersamaan tanpa ada yang hilang`() {
        val g = gudang()
        val r = g.buat("Serentak")
        val utas = (1..8).map { n -> Thread { repeat(25) { i -> g.tambahMomen(r.uid, Momen(n * 100.0 + i, Momen.CATATAN, "u$n-$i")) } } }
        utas.forEach { it.start() }
        utas.forEach { it.join() }
        assertEquals(200, g.ambil(r.uid)!!.momen.size)
    }

    @Test
    fun `berkas sementara yang tertinggal dan rapat json terpotong tidak merusak daftar`() {
        val g = gudang()
        val baik = g.buat("Baik")
        File(g.folder(baik.uid), "rapat.json.tmp").writeText("{setengah")
        val rusak = g.buat("Rusak")
        File(g.folder(rusak.uid), "rapat.json").writeText(File(g.folder(rusak.uid), "rapat.json").readText().take(40))
        assertEquals(listOf(baik.uid), g.daftar().map { it.uid })
        assertNull(g.tambahMomen(rusak.uid, Momen(1.0, Momen.TANDA)))
        assertEquals(baik, g.ambil(baik.uid))
    }

    @Test
    fun `judul dari nama berkas seperti impor di Windows`() {
        assertEquals("rapat mitra 21 10", Gudang.judulDariNama("rapat_mitra-21-10.m4a"))
        assertEquals("Rekaman impor", Gudang.judulDariNama(".m4a"))
        assertEquals(80, Gudang.judulDariNama("a".repeat(200) + ".mp3").length)
    }
}
