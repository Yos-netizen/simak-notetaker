package id.simak.app

import android.media.MediaPlayer
import java.io.File

/** Pemutar rekaman sederhana: satu berkas pada satu waktu. */
class Pemutar {
    private var pemutar: MediaPlayer? = null

    /** True bila pemutaran dimulai. [selesai] dipanggil saat rekaman habis. */
    fun putar(berkas: File, selesai: () -> Unit): Boolean {
        henti()
        return try {
            val m = MediaPlayer()
            m.setDataSource(berkas.absolutePath)
            m.setOnCompletionListener { henti(); selesai() }
            m.prepare()
            m.start()
            pemutar = m
            true
        } catch (e: Exception) {
            henti()
            false
        }
    }

    fun henti() {
        pemutar?.let {
            try { it.stop() } catch (_: Exception) {}
            it.release()
        }
        pemutar = null
    }
}
