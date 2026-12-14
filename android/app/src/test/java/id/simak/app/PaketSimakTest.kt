package id.simak.app

import id.simak.app.data.Momen
import id.simak.app.data.PaketSimak
import id.simak.app.data.Rapat
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.util.zip.ZipFile

class PaketSimakTest {
    @get:Rule
    val folder = TemporaryFolder()

    private fun rapatContoh() = Rapat(
        uid = "0b7e4a52-6c1d-4c7e-9f33-5b2e8a1d9c40", judul = "Rapat panitia contoh", mulai = "2026-12-13T09:30:00+07:00",
        durasiDetik = 125.0, jenis = "tatap_muka", rahasia = false, audio = "audio.ogg",
        momen = listOf(Momen(12.5, Momen.TANDA), Momen(47.0, Momen.CATATAN, "Anggaran naik 10 persen")), selesai = true,
    )

    @Test
    fun `rapat json sama dengan contoh kontrak bersama Windows`() {
        val contoh = JSONObject(File("../../kontrak/contoh/rapat.json").readText())
        val hasil = PaketSimak.rapatJson(rapatContoh())
        assertTrue("Beda dari kontrak/contoh/rapat.json:\n$hasil\n$contoh", contoh.similar(hasil))
    }

    @Test
    fun `kolom khusus HP tidak ikut paket dan perangkat tidak memuat tipe HP`() {
        val j = PaketSimak.rapatJson(rapatContoh().copy(asal = Rapat.ASAL_IMPOR, rahasia = true))
        assertFalse(j.has("asal"))
        assertFalse(j.has("selesai"))
        assertEquals("Android", j.getString("perangkat"))
        assertEquals(true, j.getBoolean("rahasia"))
    }

    @Test
    fun `paket berisi tepat rapat json dan suara`() {
        val sumber = folder.newFolder("rapat")
        File(sumber, "audio.ogg").writeBytes(ByteArray(2048) { (it % 251).toByte() })
        val keluar = File(folder.root, "keluar/contoh.simak")
        PaketSimak.tulis(rapatContoh(), sumber, keluar)
        ZipFile(keluar).use { z ->
            assertEquals(setOf("rapat.json", "audio.ogg"), z.entries().asSequence().map { it.name }.toSet())
            val suara = z.getInputStream(z.getEntry("audio.ogg")).readBytes()
            assertEquals(2048, suara.size)
            assertEquals(ByteArray(2048) { (it % 251).toByte() }.toList(), suara.toList())
            val json = JSONObject(z.getInputStream(z.getEntry("rapat.json")).readBytes().toString(Charsets.UTF_8))
            assertEquals("simak-paket", json.getString("format"))
            assertEquals(1, json.getInt("versi"))
        }
    }

    @Test(expected = IllegalArgumentException::class)
    fun `paket menolak suara yang kosong`() {
        val sumber = folder.newFolder("kosong")
        File(sumber, "audio.ogg").writeBytes(ByteArray(0))
        PaketSimak.tulis(rapatContoh(), sumber, File(folder.root, "x.simak"))
    }

    @Test(expected = IllegalArgumentException::class)
    fun `paket menolak rapat tanpa berkas suara`() {
        PaketSimak.tulis(rapatContoh().copy(audio = null), folder.newFolder("tanpa"), File(folder.root, "x.simak"))
    }

    @Test
    fun `akhiran suara dipetakan ke yang dikenal Windows`() {
        assertEquals("ogg", PaketSimak.akhiranAudio("pesan.opus"))
        assertEquals("m4a", PaketSimak.akhiranAudio("Rekaman 12.M4A"))
        assertEquals("mp3", PaketSimak.akhiranAudio("a.mp3"))
        assertNull(PaketSimak.akhiranAudio("rekaman.amr"))
        assertNull(PaketSimak.akhiranAudio("tanpa-akhiran"))
        assertNull(PaketSimak.akhiranAudio("virus.exe"))
    }

    @Test
    fun `nama berkas paket aman dan berurutan menurut tanggal`() {
        assertEquals("2026-12-13-rapat-panitia-contoh.simak", PaketSimak.namaBerkas("Rapat panitia contoh", "2026-12-13T09:30:00+07:00"))
        assertEquals("2026-12-13-rapat.simak", PaketSimak.namaBerkas("../../???", "2026-12-13T09:30:00+07:00"))
        assertTrue(PaketSimak.namaBerkas("x".repeat(200), "2026-12-13T09:30:00+07:00").length < 60)
    }
}
