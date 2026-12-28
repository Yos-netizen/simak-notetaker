// Dibuat oleh pemasang/buat_token_android.py dari notula/tampilan/gaya.css. Jangan diedit tangan.
package id.simak.app.ui

import androidx.compose.ui.graphics.Color

data class Palet(
    val kertas: Color,
    val kartu: Color,
    val isian: Color,
    val tinta: Color,
    val redup: Color,
    val garis: Color,
    val garisIsian: Color,
    val nila: Color,
    val nilaTua: Color,
    val nilaMuda: Color,
    val onNila: Color,
    val aksenTeks: Color,
    val stabilo: Color,
    val rekam: Color,
    val onRekam: Color,
    val rekamMuda: Color,
    val merahTua: Color,
    val hijau: Color,
    val hijauMuda: Color,
    val titikBelum: Color,
    val waspada: Color,
    val waspadaGaris: Color,
)

object TokenSimak {
    const val SUDUT_CHIP = 4
    const val SUDUT_TOMBOL = 6
    const val SUDUT_SEDANG = 8
    const val SUDUT_KARTU = 8

    /** Kode aksen yang ditawarkan, sama urutannya dengan Pengaturan > Tampilan di Simak Windows. */
    val DAFTAR_AKSEN = listOf("biru", "teal", "indigo", "hitam", "amber", "oranye")

    fun palet(gelap: Boolean, aksen: String): Palet = when (aksen) {
        "biru" -> if (gelap) GELAP_BIRU else TERANG_BIRU
        "teal" -> if (gelap) GELAP_TEAL else TERANG_TEAL
        "indigo" -> if (gelap) GELAP_INDIGO else TERANG_INDIGO
        "hitam" -> if (gelap) GELAP_HITAM else TERANG_HITAM
        "amber" -> if (gelap) GELAP_AMBER else TERANG_AMBER
        "oranye" -> if (gelap) GELAP_ORANYE else TERANG_ORANYE
        else -> if (gelap) GELAP_BIRU else TERANG_BIRU
    }

    private val TERANG_BIRU = Palet(kertas=Color(0xFFF6F6F5), kartu=Color(0xFFFFFFFF), isian=Color(0xFFFAFAF9), tinta=Color(0xFF0B0B0C), redup=Color(0xFF5B5B60), garis=Color(0xFFE4E4E2), garisIsian=Color(0xFF85858A), nila=Color(0xFF1D4ED8), nilaTua=Color(0xFF1E40AF), nilaMuda=Color(0xFFE8EEFD), onNila=Color(0xFFFFFFFF), aksenTeks=Color(0xFF1E40AF), stabilo=Color(0xFFD5E1FB), rekam=Color(0xFFD3263B), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFFFDECEE), merahTua=Color(0xFFA3162A), hijau=Color(0xFF1F7A4D), hijauMuda=Color(0xFFE3F2EA), titikBelum=Color(0xFFA86B00), waspada=Color(0xFFFFF4D6), waspadaGaris=Color(0xFFB07A00))
    private val GELAP_BIRU = Palet(kertas=Color(0xFF080A0F), kartu=Color(0xFF10131A), isian=Color(0xFF161A23), tinta=Color(0xFFF2F4F7), redup=Color(0xFFA0A7B5), garis=Color(0xFF232938), garisIsian=Color(0xFF6B7385), nila=Color(0xFF7C9BFF), nilaTua=Color(0xFF9DB4FF), nilaMuda=Color(0xFF121A33), onNila=Color(0xFF0B0B0C), aksenTeks=Color(0xFF9DB4FF), stabilo=Color(0xFF1F2C5C), rekam=Color(0xFFC93346), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFF3B1820), merahTua=Color(0xFFFF8D9B), hijau=Color(0xFF5FC892), hijauMuda=Color(0xFF16342A), titikBelum=Color(0xFFE3A93D), waspada=Color(0xFF2B2209), waspadaGaris=Color(0xFFB98A1E))
    private val TERANG_TEAL = Palet(kertas=Color(0xFFF6F6F5), kartu=Color(0xFFFFFFFF), isian=Color(0xFFFAFAF9), tinta=Color(0xFF0B0B0C), redup=Color(0xFF5B5B60), garis=Color(0xFFE4E4E2), garisIsian=Color(0xFF85858A), nila=Color(0xFF0E7490), nilaTua=Color(0xFF155E75), nilaMuda=Color(0xFFE2F3F7), onNila=Color(0xFFFFFFFF), aksenTeks=Color(0xFF155E75), stabilo=Color(0xFFCDE9F0), rekam=Color(0xFFD3263B), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFFFDECEE), merahTua=Color(0xFFA3162A), hijau=Color(0xFF1F7A4D), hijauMuda=Color(0xFFE3F2EA), titikBelum=Color(0xFFA86B00), waspada=Color(0xFFFFF4D6), waspadaGaris=Color(0xFFB07A00))
    private val GELAP_TEAL = Palet(kertas=Color(0xFF080A0F), kartu=Color(0xFF10131A), isian=Color(0xFF161A23), tinta=Color(0xFFF2F4F7), redup=Color(0xFFA0A7B5), garis=Color(0xFF232938), garisIsian=Color(0xFF6B7385), nila=Color(0xFF34C2D8), nilaTua=Color(0xFF67D4E4), nilaMuda=Color(0xFF0B2A31), onNila=Color(0xFF0B0B0C), aksenTeks=Color(0xFF67D4E4), stabilo=Color(0xFF104450), rekam=Color(0xFFC93346), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFF3B1820), merahTua=Color(0xFFFF8D9B), hijau=Color(0xFF5FC892), hijauMuda=Color(0xFF16342A), titikBelum=Color(0xFFE3A93D), waspada=Color(0xFF2B2209), waspadaGaris=Color(0xFFB98A1E))
    private val TERANG_INDIGO = Palet(kertas=Color(0xFFF6F6F5), kartu=Color(0xFFFFFFFF), isian=Color(0xFFFAFAF9), tinta=Color(0xFF0B0B0C), redup=Color(0xFF5B5B60), garis=Color(0xFFE4E4E2), garisIsian=Color(0xFF85858A), nila=Color(0xFF3949AB), nilaTua=Color(0xFF283593), nilaMuda=Color(0xFFE8EAF6), onNila=Color(0xFFFFFFFF), aksenTeks=Color(0xFF283593), stabilo=Color(0xFFD5D9F0), rekam=Color(0xFFD3263B), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFFFDECEE), merahTua=Color(0xFFA3162A), hijau=Color(0xFF1F7A4D), hijauMuda=Color(0xFFE3F2EA), titikBelum=Color(0xFFA86B00), waspada=Color(0xFFFFF4D6), waspadaGaris=Color(0xFFB07A00))
    private val GELAP_INDIGO = Palet(kertas=Color(0xFF080A0F), kartu=Color(0xFF10131A), isian=Color(0xFF161A23), tinta=Color(0xFFF2F4F7), redup=Color(0xFFA0A7B5), garis=Color(0xFF232938), garisIsian=Color(0xFF6B7385), nila=Color(0xFF8C9EFF), nilaTua=Color(0xFFAEBBFF), nilaMuda=Color(0xFF171B3D), onNila=Color(0xFF0B0B0C), aksenTeks=Color(0xFFAEBBFF), stabilo=Color(0xFF272F66), rekam=Color(0xFFC93346), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFF3B1820), merahTua=Color(0xFFFF8D9B), hijau=Color(0xFF5FC892), hijauMuda=Color(0xFF16342A), titikBelum=Color(0xFFE3A93D), waspada=Color(0xFF2B2209), waspadaGaris=Color(0xFFB98A1E))
    private val TERANG_HITAM = Palet(kertas=Color(0xFFF6F6F5), kartu=Color(0xFFFFFFFF), isian=Color(0xFFFAFAF9), tinta=Color(0xFF0B0B0C), redup=Color(0xFF5B5B60), garis=Color(0xFFE4E4E2), garisIsian=Color(0xFF85858A), nila=Color(0xFF1F2937), nilaTua=Color(0xFF111827), nilaMuda=Color(0xFFECEFF3), onNila=Color(0xFFFFFFFF), aksenTeks=Color(0xFF1F2937), stabilo=Color(0xFFE2E6EC), rekam=Color(0xFFD3263B), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFFFDECEE), merahTua=Color(0xFFA3162A), hijau=Color(0xFF1F7A4D), hijauMuda=Color(0xFFE3F2EA), titikBelum=Color(0xFFA86B00), waspada=Color(0xFFFFF4D6), waspadaGaris=Color(0xFFB07A00))
    private val GELAP_HITAM = Palet(kertas=Color(0xFF080A0F), kartu=Color(0xFF10131A), isian=Color(0xFF161A23), tinta=Color(0xFFF2F4F7), redup=Color(0xFFA0A7B5), garis=Color(0xFF232938), garisIsian=Color(0xFF6B7385), nila=Color(0xFFF2F4F7), nilaTua=Color(0xFFD8DCE3), nilaMuda=Color(0xFF1D222C), onNila=Color(0xFF0B0B0C), aksenTeks=Color(0xFFF2F4F7), stabilo=Color(0xFF343B49), rekam=Color(0xFFC93346), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFF3B1820), merahTua=Color(0xFFFF8D9B), hijau=Color(0xFF5FC892), hijauMuda=Color(0xFF16342A), titikBelum=Color(0xFFE3A93D), waspada=Color(0xFF2B2209), waspadaGaris=Color(0xFFB98A1E))
    private val TERANG_AMBER = Palet(kertas=Color(0xFFF6F6F5), kartu=Color(0xFFFFFFFF), isian=Color(0xFFFAFAF9), tinta=Color(0xFF0B0B0C), redup=Color(0xFF5B5B60), garis=Color(0xFFE4E4E2), garisIsian=Color(0xFF85858A), nila=Color(0xFFB45309), nilaTua=Color(0xFF92400E), nilaMuda=Color(0xFFFEF3E2), onNila=Color(0xFFFFFFFF), aksenTeks=Color(0xFF92400E), stabilo=Color(0xFFFDE7B8), rekam=Color(0xFFD3263B), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFFFDECEE), merahTua=Color(0xFFA3162A), hijau=Color(0xFF1F7A4D), hijauMuda=Color(0xFFE3F2EA), titikBelum=Color(0xFFA86B00), waspada=Color(0xFFFFF4D6), waspadaGaris=Color(0xFFB07A00))
    private val GELAP_AMBER = Palet(kertas=Color(0xFF080A0F), kartu=Color(0xFF10131A), isian=Color(0xFF161A23), tinta=Color(0xFFF2F4F7), redup=Color(0xFFA0A7B5), garis=Color(0xFF232938), garisIsian=Color(0xFF6B7385), nila=Color(0xFFF5B94A), nilaTua=Color(0xFFFFD27A), nilaMuda=Color(0xFF2B2008), onNila=Color(0xFF0B0B0C), aksenTeks=Color(0xFFFFD27A), stabilo=Color(0xFF4A3708), rekam=Color(0xFFC93346), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFF3B1820), merahTua=Color(0xFFFF8D9B), hijau=Color(0xFF5FC892), hijauMuda=Color(0xFF16342A), titikBelum=Color(0xFFE3A93D), waspada=Color(0xFF2B2209), waspadaGaris=Color(0xFFB98A1E))
    private val TERANG_ORANYE = Palet(kertas=Color(0xFFF6F6F5), kartu=Color(0xFFFFFFFF), isian=Color(0xFFFAFAF9), tinta=Color(0xFF0B0B0C), redup=Color(0xFF5B5B60), garis=Color(0xFFE4E4E2), garisIsian=Color(0xFF85858A), nila=Color(0xFFF26B1D), nilaTua=Color(0xFFDB5A0D), nilaMuda=Color(0xFFFFEFE5), onNila=Color(0xFF0B0B0C), aksenTeks=Color(0xFFB24A0B), stabilo=Color(0xFFFFDCC4), rekam=Color(0xFFD3263B), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFFFDECEE), merahTua=Color(0xFFA3162A), hijau=Color(0xFF1F7A4D), hijauMuda=Color(0xFFE3F2EA), titikBelum=Color(0xFFA86B00), waspada=Color(0xFFFFF4D6), waspadaGaris=Color(0xFFB07A00))
    private val GELAP_ORANYE = Palet(kertas=Color(0xFF080A0F), kartu=Color(0xFF10131A), isian=Color(0xFF161A23), tinta=Color(0xFFF2F4F7), redup=Color(0xFFA0A7B5), garis=Color(0xFF232938), garisIsian=Color(0xFF6B7385), nila=Color(0xFFFF8A3D), nilaTua=Color(0xFFFFA25F), nilaMuda=Color(0xFF2B1A10), onNila=Color(0xFF0B0B0C), aksenTeks=Color(0xFFFF9F5C), stabilo=Color(0xFF5A2E12), rekam=Color(0xFFC93346), onRekam=Color(0xFFFFFFFF), rekamMuda=Color(0xFF3B1820), merahTua=Color(0xFFFF8D9B), hijau=Color(0xFF5FC892), hijauMuda=Color(0xFF16342A), titikBelum=Color(0xFFE3A93D), waspada=Color(0xFF2B2209), waspadaGaris=Color(0xFFB98A1E))
}
