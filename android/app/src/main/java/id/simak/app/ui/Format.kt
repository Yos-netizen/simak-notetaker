package id.simak.app.ui

import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

private val ID = Locale.forLanguageTag("id-ID")
private val TANGGAL = DateTimeFormatter.ofPattern("d MMM yyyy", ID)
private val JAM = DateTimeFormatter.ofPattern("HH.mm", ID)

/** 75 detik menjadi 01:15, dan 3725 detik menjadi 1:02:05. */
fun jam(detik: Double?): String {
    val total = (detik ?: 0.0).toLong().coerceAtLeast(0)
    val j = total / 3600
    val m = (total % 3600) / 60
    val d = total % 60
    return if (j > 0) "%d:%02d:%02d".format(j, m, d) else "%02d:%02d".format(m, d)
}

fun tanggalPendek(iso: String): String = try {
    OffsetDateTime.parse(iso).format(TANGGAL)
} catch (e: Exception) {
    iso.take(10)
}

fun jamMulai(iso: String): String = try {
    OffsetDateTime.parse(iso).format(JAM)
} catch (e: Exception) {
    ""
}
