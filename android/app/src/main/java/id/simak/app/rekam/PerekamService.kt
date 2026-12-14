package id.simak.app.rekam

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.MediaRecorder
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.SystemClock
import androidx.core.app.NotificationCompat
import id.simak.app.MainActivity
import id.simak.app.R
import id.simak.app.SimakApp
import java.io.File

/**
 * Merekam suara dari mikrofon sebagai Ogg Opus mono 16 kHz, 32 kbps (sekitar 14 MB per jam), di layanan latar belakang
 * supaya rekaman tidak berhenti saat layar mati. Isi notifikasi tidak pernah memuat judul rapat.
 */
class PerekamService : Service() {
    private var perekam: MediaRecorder? = null
    private var uid: String? = null
    private var berkas: File? = null
    private var mulaiJam = 0L // SystemClock.elapsedRealtime saat bagian rekaman yang sedang berjalan dimulai
    private var terkumpul = 0.0 // detik dari bagian rekaman sebelumnya (sebelum jeda)
    private val pengatur = Handler(Looper.getMainLooper())
    private val denyut = object : Runnable {
        override fun run() {
            StatusRekam.ubah { if (it.jalan && !it.jeda) it.copy(detik = detikSekarang()) else it }
            pengatur.postDelayed(this, 250)
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            AKSI_MULAI -> {
                // Android menuntut startForeground segera setelah startForegroundService, apa pun yang terjadi sesudahnya
                buatSaluran()
                mulaiLatar(notifikasi(jeda = StatusRekam.keadaan.value.jeda))
                mulai(intent.getStringExtra(EKSTRA_UID))
                if (perekam == null) {
                    stopForeground(STOP_FOREGROUND_REMOVE)
                    stopSelf()
                }
            }
            AKSI_JEDA -> jeda()
            AKSI_LANJUT -> lanjut()
            AKSI_STOP -> berhenti()
        }
        return START_NOT_STICKY
    }

    private fun mulai(uidBaru: String?) {
        if (uidBaru == null || perekam != null) return
        val gudang = (application as SimakApp).gudang
        val folder = gudang.folder(uidBaru)
        val tujuan = File(folder, NAMA_AUDIO)
        try {
            @Suppress("DEPRECATION")
            val m = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(this) else MediaRecorder()
            m.setAudioSource(MediaRecorder.AudioSource.MIC)
            m.setOutputFormat(MediaRecorder.OutputFormat.OGG)
            m.setAudioEncoder(MediaRecorder.AudioEncoder.OPUS)
            m.setAudioChannels(1)
            m.setAudioSamplingRate(16000)
            m.setAudioEncodingBitRate(32000)
            m.setOutputFile(tujuan.absolutePath)
            m.prepare()
            m.start()
            perekam = m
        } catch (e: Exception) {
            StatusRekam.setel(KeadaanRekam(galat = "Rekaman tidak bisa dimulai. Pastikan izin mikrofon aktif dan mikrofon tidak dipakai aplikasi lain."))
            return
        }
        uid = uidBaru
        berkas = tujuan
        terkumpul = 0.0
        mulaiJam = SystemClock.elapsedRealtime()
        StatusRekam.setel(KeadaanRekam(uid = uidBaru, jalan = true))
        pengatur.post(denyut)
    }

    private fun detikSekarang(): Double =
        terkumpul + (SystemClock.elapsedRealtime() - mulaiJam) / 1000.0

    private fun jeda() {
        val m = perekam ?: return
        if (StatusRekam.keadaan.value.jeda) return
        try {
            m.pause()
        } catch (e: Exception) {
            return
        }
        terkumpul = detikSekarang()
        StatusRekam.ubah { it.copy(jeda = true, detik = terkumpul) }
        perbaruiNotifikasi(jeda = true)
    }

    private fun lanjut() {
        val m = perekam ?: return
        if (!StatusRekam.keadaan.value.jeda) return
        try {
            m.resume()
        } catch (e: Exception) {
            return
        }
        mulaiJam = SystemClock.elapsedRealtime()
        StatusRekam.ubah { it.copy(jeda = false) }
        perbaruiNotifikasi(jeda = false)
    }

    private fun berhenti() {
        pengatur.removeCallbacks(denyut)
        val m = perekam
        val id = uid
        val tujuan = berkas
        val durasi = if (StatusRekam.keadaan.value.jeda) terkumpul else detikSekarang()
        var berhasil = false
        if (m != null) {
            try {
                m.stop()
                berhasil = true
            } catch (e: Exception) {
                berhasil = false // terlalu singkat, tidak ada suara yang tertangkap
            }
            m.release()
        }
        perekam = null
        if (id != null && tujuan != null) {
            val gudang = (application as SimakApp).gudang
            if (berhasil && tujuan.length() > 0) {
                gudang.selesaikan(id, tujuan.name, durasi)
            } else {
                tujuan.delete()
                gudang.hapus(id)
            }
        }
        uid = null
        berkas = null
        StatusRekam.setel(KeadaanRekam(galat = if (!berhasil && id != null) "Rekaman terlalu singkat, jadi tidak disimpan." else null))
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    override fun onDestroy() {
        pengatur.removeCallbacks(denyut)
        perekam?.let {
            try { it.stop() } catch (_: Exception) {}
            it.release()
        }
        perekam = null
        super.onDestroy()
    }

    private fun buatSaluran() {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(
            NotificationChannel(SALURAN, "Merekam", NotificationManager.IMPORTANCE_LOW).apply {
                description = "Tanda bahwa Simak sedang merekam"
                setShowBadge(false)
                lockscreenVisibility = Notification.VISIBILITY_PRIVATE
            },
        )
    }

    private fun mulaiLatar(n: Notification) {
        // Jenis layanan "microphone" baru ada di Android 11 (API 30); di Android 10 layanan latar biasa sudah boleh memakai mikrofon
        if (Build.VERSION.SDK_INT >= 30) startForeground(ID_NOTIFIKASI, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
        else startForeground(ID_NOTIFIKASI, n)
    }

    private fun perbaruiNotifikasi(jeda: Boolean) {
        getSystemService(NotificationManager::class.java).notify(ID_NOTIFIKASI, notifikasi(jeda))
    }

    private fun notifikasi(jeda: Boolean): Notification {
        val buka = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        fun aksi(nama: String, label: String, kode: Int) = NotificationCompat.Action.Builder(
            0, label,
            PendingIntent.getService(this, kode, Intent(this, PerekamService::class.java).setAction(nama), PendingIntent.FLAG_IMMUTABLE),
        ).build()
        return NotificationCompat.Builder(this, SALURAN)
            .setSmallIcon(R.drawable.ic_launcher_foreground)
            .setContentTitle(if (jeda) "Rekaman dijeda" else "Simak sedang merekam") // tanpa judul rapat, juga untuk rapat biasa
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
            .setContentIntent(buka)
            .addAction(if (jeda) aksi(AKSI_LANJUT, "Lanjut", 1) else aksi(AKSI_JEDA, "Jeda", 2))
            .addAction(aksi(AKSI_STOP, "Stop dan simpan", 3))
            .build()
    }

    companion object {
        const val NAMA_AUDIO = "audio.ogg"
        private const val SALURAN = "merekam"
        private const val ID_NOTIFIKASI = 1
        const val EKSTRA_UID = "uid"
        const val AKSI_MULAI = "id.simak.app.MULAI"
        const val AKSI_JEDA = "id.simak.app.JEDA"
        const val AKSI_LANJUT = "id.simak.app.LANJUT"
        const val AKSI_STOP = "id.simak.app.STOP"

        private fun kirim(konteks: Context, aksi: String, uid: String? = null) {
            val i = Intent(konteks, PerekamService::class.java).setAction(aksi)
            if (uid != null) i.putExtra(EKSTRA_UID, uid)
            if (aksi == AKSI_MULAI) konteks.startForegroundService(i) else konteks.startService(i)
        }

        fun mulai(konteks: Context, uid: String) = kirim(konteks, AKSI_MULAI, uid)
        fun jeda(konteks: Context) = kirim(konteks, AKSI_JEDA)
        fun lanjut(konteks: Context) = kirim(konteks, AKSI_LANJUT)
        fun berhenti(konteks: Context) = kirim(konteks, AKSI_STOP)
    }
}
