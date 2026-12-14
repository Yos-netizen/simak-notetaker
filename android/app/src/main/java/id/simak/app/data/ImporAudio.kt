package id.simak.app.data

import android.content.Context
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.provider.OpenableColumns
import java.io.File

/** Hasil impor berkas suara: rapat baru, atau pesan galat yang bisa ditampilkan. */
sealed interface HasilImpor {
    data class Berhasil(val rapat: Rapat) : HasilImpor
    data class Gagal(val pesan: String) : HasilImpor
}

object ImporAudio {
    const val PESAN_JENIS = "Jenis berkas belum didukung. Pakai MP3, M4A, WAV, MP4, AAC, atau OGG."

    /** Salin berkas suara dari aplikasi lain ke penyimpanan Simak dan jadikan rapat baru. Jalankan di utas latar. */
    fun impor(konteks: Context, gudang: Gudang, uri: Uri): HasilImpor {
        val nama = namaBerkas(konteks, uri) ?: "rekaman"
        val akhiran = PaketSimak.akhiranAudio(nama) ?: return HasilImpor.Gagal(PESAN_JENIS)
        val durasi = durasiDetik(konteks, uri) ?: return HasilImpor.Gagal("Berkas ini tidak berisi suara yang bisa dibaca.")
        val rapat = gudang.buat(Gudang.judulDariNama(nama), asal = Rapat.ASAL_IMPOR)
        val tujuan = File(gudang.folder(rapat.uid), "audio.$akhiran")
        return try {
            konteks.contentResolver.openInputStream(uri)!!.use { masuk -> tujuan.outputStream().use { masuk.copyTo(it) } }
            if (tujuan.length() == 0L) error("kosong")
            HasilImpor.Berhasil(gudang.selesaikan(rapat.uid, tujuan.name, durasi) ?: rapat)
        } catch (e: Exception) {
            gudang.hapus(rapat.uid)
            HasilImpor.Gagal("Berkas tidak bisa disalin. Coba lagi.")
        }
    }

    /** Durasi berkas suara di penyimpanan Simak, atau null bila tidak terbaca. */
    fun durasiBerkas(berkas: File): Double? {
        val r = MediaMetadataRetriever()
        return try {
            r.setDataSource(berkas.absolutePath)
            r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()?.takeIf { it > 0 }?.let { it / 1000.0 }
        } catch (e: Exception) {
            null
        } finally {
            r.release()
        }
    }

    private fun namaBerkas(konteks: Context, uri: Uri): String? =
        konteks.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) it.getString(0) else null
        } ?: uri.lastPathSegment

    private fun durasiDetik(konteks: Context, uri: Uri): Double? {
        val r = MediaMetadataRetriever()
        return try {
            r.setDataSource(konteks, uri)
            r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()?.takeIf { it > 0 }?.let { it / 1000.0 }
        } catch (e: Exception) {
            null
        } finally {
            r.release()
        }
    }
}
