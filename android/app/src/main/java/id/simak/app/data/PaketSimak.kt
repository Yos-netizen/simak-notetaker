package id.simak.app.data

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileInputStream
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * Format paket `.simak` (kontrak/paket-simak.md): zip berisi `rapat.json` dan satu berkas suara.
 * Dibaca oleh Simak Windows (`notula/paket_hp.py`). Berisi fungsi murni supaya bisa diuji tanpa perangkat.
 */
object PaketSimak {
    const val FORMAT = "simak-paket"
    const val VERSI = 1
    const val NAMA_RAPAT = "rapat.json"
    const val PERANGKAT = "Android" // sengaja tanpa nama tipe HP
    val AKHIRAN_DIDUKUNG = setOf("mp3", "m4a", "wav", "mp4", "aac", "ogg", "webm")

    /** `.opus` adalah Ogg Opus, tetapi Windows hanya mengenal `.ogg`. Akhiran lain yang tidak didukung dikembalikan null. */
    fun akhiranAudio(nama: String): String? {
        val akhiran = nama.substringAfterLast('.', "").lowercase()
        val ganti = if (akhiran == "opus") "ogg" else akhiran
        return ganti.takeIf { it in AKHIRAN_DIDUKUNG }
    }

    fun tipeAudio(berkas: String): String = when (berkas.substringAfterLast('.').lowercase()) {
        "ogg" -> "audio/ogg"
        "m4a", "mp4", "aac" -> "audio/mp4"
        "mp3" -> "audio/mpeg"
        "wav" -> "audio/wav"
        "webm" -> "audio/webm"
        else -> "application/octet-stream"
    }

    /** `rapat.json` untuk paket. Hanya kolom kontrak; kolom khusus HP (asal, selesai) tidak ikut. */
    fun rapatJson(r: Rapat): JSONObject {
        val berkas = requireNotNull(r.audio) { "Rapat belum punya berkas suara" }
        val momen = JSONArray()
        r.momen.forEach { momen.put(JSONObject().put("detik", it.detik).put("jenis", it.jenis).put("teks", it.teks)) }
        return JSONObject()
            .put("format", FORMAT)
            .put("versi", VERSI)
            .put("uid", r.uid)
            .put("judul", r.judul)
            .put("mulai", r.mulai)
            .put("durasi_detik", r.durasiDetik ?: JSONObject.NULL)
            .put("jenis", r.jenis)
            .put("rahasia", r.rahasia)
            .put("perangkat", PERANGKAT)
            .put("momen", momen)
            .put("audio", JSONObject().put("berkas", berkas).put("tipe", tipeAudio(berkas)))
    }

    /** Tulis paket ke [keluar]. [folderRapat] berisi berkas suara bernama [Rapat.audio]. */
    fun tulis(r: Rapat, folderRapat: File, keluar: File) {
        val berkas = requireNotNull(r.audio) { "Rapat belum punya berkas suara" }
        val suara = File(folderRapat, berkas)
        require(suara.isFile && suara.length() > 0) { "Berkas suara tidak ada atau kosong" }
        keluar.parentFile?.mkdirs()
        ZipOutputStream(keluar.outputStream().buffered()).use { zip ->
            zip.putNextEntry(ZipEntry(NAMA_RAPAT))
            zip.write(rapatJson(r).toString(2).toByteArray(Charsets.UTF_8))
            zip.closeEntry()
            zip.putNextEntry(ZipEntry(berkas))
            FileInputStream(suara).use { it.copyTo(zip) }
            zip.closeEntry()
        }
    }

    /** Nama berkas paket yang aman untuk semua aplikasi: huruf, angka, dan tanda hubung. */
    fun namaBerkas(judul: String, mulai: String): String {
        val tanggal = mulai.take(10)
        val bersih = judul.lowercase().replace(Regex("[^a-z0-9]+"), "-").trim('-').take(40).ifEmpty { "rapat" }
        return "$tanggal-$bersih.simak"
    }
}
