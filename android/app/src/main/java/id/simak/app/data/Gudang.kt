package id.simak.app.data

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.UUID

/**
 * Penyimpanan rapat di folder aplikasi: satu folder per rapat berisi `rapat.json` dan berkas suara.
 * Tidak ada database. Folder rapat sama bentuknya dengan isi paket `.simak`, jadi membagikan rapat hanya mengemasnya.
 * Semua fungsi aman dipanggil dari beberapa utas.
 */
class Gudang(
    private val akar: File,
    private val sekarang: () -> OffsetDateTime = { OffsetDateTime.now(ZoneId.systemDefault()) },
    private val buatUid: () -> String = { UUID.randomUUID().toString() },
) {
    private val kunci = Any()

    init {
        akar.mkdirs()
    }

    fun folder(uid: String): File {
        require(uid.matches(Regex("[A-Za-z0-9-]{8,64}"))) { "Id rapat tidak valid" }
        return File(akar, uid)
    }

    fun buat(judul: String, asal: String = Rapat.ASAL_REKAM, jenis: String = Rapat.JENIS_TATAP_MUKA): Rapat = synchronized(kunci) {
        val waktu = sekarang().withNano(0)
        val rapat = Rapat(
            uid = buatUid(), judul = rapatkan(judul).ifEmpty { judulBawaan(waktu) },
            mulai = waktu.format(DateTimeFormatter.ISO_OFFSET_DATE_TIME), jenis = jenis, asal = asal,
        )
        folder(rapat.uid).mkdirs()
        simpan(rapat)
        rapat
    }

    fun ambil(uid: String): Rapat? = synchronized(kunci) { baca(File(folder(uid), "rapat.json")) }

    /** Semua rapat, yang terbaru di atas. Folder yang rusak dilewati. */
    fun daftar(): List<Rapat> = synchronized(kunci) {
        (akar.listFiles { f -> f.isDirectory } ?: emptyArray())
            .mapNotNull { baca(File(it, "rapat.json")) }
            .sortedByDescending { it.mulai }
    }

    fun ubah(uid: String, ubah: (Rapat) -> Rapat): Rapat? = synchronized(kunci) {
        val lama = baca(File(folder(uid), "rapat.json")) ?: return null
        val baru = ubah(lama).copy(uid = lama.uid, mulai = lama.mulai)
        simpan(baru)
        baru
    }

    fun ubahJudul(uid: String, judul: String) = ubah(uid) { it.copy(judul = rapatkan(judul).ifEmpty { it.judul }) }
    fun ubahJenis(uid: String, jenis: String) = ubah(uid) { if (jenis in Rapat.JENIS) it.copy(jenis = jenis) else it }
    fun ubahRahasia(uid: String, rahasia: Boolean) = ubah(uid) { it.copy(rahasia = rahasia) }

    fun tambahMomen(uid: String, momen: Momen): Rapat? = ubah(uid) { r ->
        val teks = if (momen.jenis == Momen.CATATAN) rapatkan(momen.teks, BATAS_TEKS) else ""
        if (momen.jenis == Momen.CATATAN && teks.isEmpty()) r
        else r.copy(momen = (r.momen + Momen(maxOf(0.0, momen.detik), momen.jenis, teks)).sortedBy { it.detik })
    }

    fun hapusMomen(uid: String, indeks: Int) = ubah(uid) { r ->
        if (indeks in r.momen.indices) r.copy(momen = r.momen.filterIndexed { i, _ -> i != indeks }) else r
    }

    /** Tandai rekaman selesai dengan durasi dan nama berkas suaranya. */
    fun selesaikan(uid: String, audio: String, durasiDetik: Double): Rapat? =
        ubah(uid) { it.copy(audio = audio, durasiDetik = durasiDetik, selesai = true) }

    /** Hapus folder rapat beserta suaranya. Pemanggil wajib sudah meminta persetujuan pemakai. */
    fun hapus(uid: String): Boolean = synchronized(kunci) { folder(uid).deleteRecursively() }

    /** Rapat yang rekamannya terputus (HP mati, aplikasi ditutup paksa): punya suara tetapi belum ditandai selesai. */
    fun terputus(): List<Rapat> = daftar().filter { !it.selesai && it.asal == Rapat.ASAL_REKAM }

    /**
     * Pulihkan rekaman yang terputus (HP mati, aplikasi dihentikan sistem): yang sudah punya suara ditandai selesai dengan
     * durasi dari [durasiAudio], atau dari momen terakhir bila durasi tidak terbaca. Rapat yang benar-benar kosong
     * (tanpa suara dan tanpa catatan) dibuang karena tidak ada isi pemakai yang hilang; yang punya catatan dibiarkan.
     * Rekaman yang sedang berjalan ([kecuali]) tidak disentuh. Mengembalikan uid yang dipulihkan.
     */
    fun pulihkan(kecuali: String?, durasiAudio: (File) -> Double?): List<String> {
        val pulih = mutableListOf<String>()
        for (r in terputus()) {
            if (r.uid == kecuali) continue
            val suara = File(folder(r.uid), "audio.ogg")
            if (suara.isFile && suara.length() > 0) {
                val durasi = durasiAudio(suara) ?: r.momen.maxOfOrNull { it.detik } ?: 0.0
                selesaikan(r.uid, suara.name, durasi)
                pulih += r.uid
            } else if (r.momen.isEmpty()) {
                hapus(r.uid)
            }
        }
        return pulih
    }

    private fun simpan(r: Rapat) {
        val berkas = File(folder(r.uid), "rapat.json")
        val sementara = File(berkas.parentFile, "rapat.json.tmp")
        sementara.writeText(ke(r).toString(2), Charsets.UTF_8)
        if (!sementara.renameTo(berkas)) {
            berkas.delete()
            check(sementara.renameTo(berkas)) { "Gagal menyimpan rapat" }
        }
    }

    private fun baca(berkas: File): Rapat? {
        if (!berkas.isFile) return null
        return try {
            dari(JSONObject(berkas.readText(Charsets.UTF_8)))
        } catch (e: Exception) {
            null
        }
    }

    companion object {
        const val BATAS_TEKS = 500
        private val FORMAT_JUDUL = DateTimeFormatter.ofPattern("dd-MM-yyyy HH.mm")

        fun judulBawaan(waktu: OffsetDateTime) = "Rapat " + waktu.format(FORMAT_JUDUL)

        /** Satu baris bersih: karakter kontrol dan spasi berlebih dibuang, dipotong [batas] tanpa memecah emoji. */
        fun rapatkan(teks: String, batas: Int = 120): String =
            potongAman(teks.replace(Regex("\\p{Cntrl}"), " ").trim().replace(Regex("\\s+"), " "), batas)

        /** Memotong tanpa meninggalkan setengah pasangan surrogat (emoji yang terpotong tidak valid di UTF-8). */
        fun potongAman(teks: String, batas: Int): String {
            if (teks.length <= batas) return teks
            var akhir = batas
            if (akhir > 0 && Character.isHighSurrogate(teks[akhir - 1]) && Character.isLowSurrogate(teks[akhir])) akhir--
            return teks.substring(0, akhir).trimEnd()
        }

        /** "rapat_mitra-21-10.m4a" menjadi "rapat mitra 21 10", seperti impor rekaman di Simak Windows. */
        fun judulDariNama(nama: String): String =
            nama.substringBeforeLast('.').replace(Regex("[_\\-\\s]+"), " ").trim().take(80).ifEmpty { "Rekaman impor" }

        fun ke(r: Rapat): JSONObject {
            val momen = JSONArray()
            r.momen.forEach { momen.put(JSONObject().put("detik", it.detik).put("jenis", it.jenis).put("teks", it.teks)) }
            return JSONObject()
                .put("uid", r.uid).put("judul", r.judul).put("mulai", r.mulai)
                .put("durasi_detik", r.durasiDetik ?: JSONObject.NULL)
                .put("jenis", r.jenis).put("rahasia", r.rahasia).put("asal", r.asal)
                .put("audio", r.audio ?: JSONObject.NULL).put("momen", momen).put("selesai", r.selesai)
        }

        fun dari(j: JSONObject): Rapat {
            val momen = j.optJSONArray("momen") ?: JSONArray()
            return Rapat(
                uid = j.getString("uid"), judul = j.getString("judul"), mulai = j.getString("mulai"),
                durasiDetik = if (j.isNull("durasi_detik")) null else j.getDouble("durasi_detik"),
                jenis = j.optString("jenis", Rapat.JENIS_TATAP_MUKA), rahasia = j.optBoolean("rahasia", false),
                asal = j.optString("asal", Rapat.ASAL_REKAM), audio = if (j.isNull("audio")) null else j.getString("audio"),
                momen = (0 until momen.length()).map {
                    val m = momen.getJSONObject(it)
                    Momen(m.getDouble("detik"), m.getString("jenis"), m.optString("teks", ""))
                },
                selesai = j.optBoolean("selesai", false),
            )
        }
    }
}
