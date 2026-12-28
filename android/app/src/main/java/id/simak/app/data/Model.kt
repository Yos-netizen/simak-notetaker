package id.simak.app.data

/** Tanda atau catatan yang dibuat saat merekam, pada detik ke-[detik] rekaman. Sama dengan tabel `momen` di Simak Windows. */
data class Momen(val detik: Double, val jenis: String, val teks: String = "") {
    companion object {
        const val TANDA = "tanda"
        const val CATATAN = "catatan"
    }
}

/**
 * Satu rapat. Disimpan sebagai `rapat.json` di folder rapat, dengan kolom yang sama dengan paket `.simak`
 * (lihat kontrak/paket-simak.md) ditambah [asal] dan [selesai] yang hanya dipakai di HP.
 */
data class Rapat(
    val uid: String,
    val judul: String,
    /** Waktu mulai ISO 8601 dengan zona, misalnya 2026-12-13T09:30:00+07:00. */
    val mulai: String,
    val durasiDetik: Double? = null,
    val jenis: String = JENIS_TATAP_MUKA,
    val rahasia: Boolean = false,
    /** "rekam" untuk rekaman di HP, "impor" untuk berkas suara dari aplikasi lain. */
    val asal: String = ASAL_REKAM,
    /** Nama berkas suara di folder rapat, atau null selama belum ada. */
    val audio: String? = null,
    val momen: List<Momen> = emptyList(),
    /** False selama rekaman masih berjalan atau terputus sebelum disimpan. */
    val selesai: Boolean = false,
) {
    companion object {
        const val JENIS_ONLINE = "online"
        const val JENIS_TATAP_MUKA = "tatap_muka"
        const val JENIS_CAMPURAN = "campuran"
        val JENIS = listOf(JENIS_TATAP_MUKA, JENIS_ONLINE, JENIS_CAMPURAN)
        const val ASAL_REKAM = "rekam"
        const val ASAL_IMPOR = "impor"
    }
}
