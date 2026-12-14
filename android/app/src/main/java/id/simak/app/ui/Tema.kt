package id.simak.app.ui

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

val LocalPalet = staticCompositionLocalOf { TokenSimak.palet(false, "biru") }

/**
 * Lima ukuran huruf (12, 14, 16, 22, 28 sp) dan tiga bobot (400, 500, 600). Judul halaman serif seperti Simak Windows
 * (Lora dibundel di Windows; di Android memakai serif sistem sampai berkas huruf ikut dikemas).
 */
private val tipografi = Typography(
    headlineMedium = TextStyle(fontFamily = FontFamily.Serif, fontWeight = FontWeight.SemiBold, fontSize = 28.sp, lineHeight = 34.sp),
    titleLarge = TextStyle(fontFamily = FontFamily.Serif, fontWeight = FontWeight.SemiBold, fontSize = 22.sp, lineHeight = 28.sp),
    titleMedium = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 16.sp, lineHeight = 22.sp),
    bodyLarge = TextStyle(fontWeight = FontWeight.Normal, fontSize = 16.sp, lineHeight = 24.sp),
    bodyMedium = TextStyle(fontWeight = FontWeight.Normal, fontSize = 14.sp, lineHeight = 20.sp),
    labelLarge = TextStyle(fontWeight = FontWeight.Medium, fontSize = 14.sp, lineHeight = 20.sp),
    labelMedium = TextStyle(fontWeight = FontWeight.Medium, fontSize = 12.sp, lineHeight = 16.sp),
    bodySmall = TextStyle(fontWeight = FontWeight.Normal, fontSize = 12.sp, lineHeight = 16.sp),
)

/** Angka waktu: lebar digit sama supaya tidak bergoyang. Satu-satunya tempat huruf monospasi dipakai. */
val HurufWaktu = TextStyle(fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Medium, fontSize = 56.sp, lineHeight = 60.sp)
val HurufWaktuKecil = TextStyle(fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Medium, fontSize = 12.sp, lineHeight = 16.sp)

private val bentuk = Shapes(
    extraSmall = RoundedCornerShape(TokenSimak.SUDUT_CHIP.dp),
    small = RoundedCornerShape(TokenSimak.SUDUT_TOMBOL.dp),
    medium = RoundedCornerShape(TokenSimak.SUDUT_SEDANG.dp),
    large = RoundedCornerShape(TokenSimak.SUDUT_KARTU.dp),
    extraLarge = RoundedCornerShape(TokenSimak.SUDUT_KARTU.dp),
)

@Composable
fun SimakTema(gelap: Boolean, aksen: String, isi: @Composable () -> Unit) {
    val p = TokenSimak.palet(gelap, aksen)
    val skema = if (gelap) {
        darkColorScheme(
            primary = p.nila, onPrimary = p.onNila, primaryContainer = p.nilaMuda, onPrimaryContainer = p.aksenTeks,
            background = p.kertas, onBackground = p.tinta, surface = p.kartu, onSurface = p.tinta,
            surfaceVariant = p.isian, onSurfaceVariant = p.redup, outline = p.garisIsian, outlineVariant = p.garis,
            error = p.rekam, onError = p.onRekam, errorContainer = p.rekamMuda, onErrorContainer = p.merahTua,
        )
    } else {
        lightColorScheme(
            primary = p.nila, onPrimary = p.onNila, primaryContainer = p.nilaMuda, onPrimaryContainer = p.aksenTeks,
            background = p.kertas, onBackground = p.tinta, surface = p.kartu, onSurface = p.tinta,
            surfaceVariant = p.isian, onSurfaceVariant = p.redup, outline = p.garisIsian, outlineVariant = p.garis,
            error = p.rekam, onError = p.onRekam, errorContainer = p.rekamMuda, onErrorContainer = p.merahTua,
        )
    }
    CompositionLocalProvider(LocalPalet provides p) {
        MaterialTheme(colorScheme = skema, typography = tipografi, shapes = bentuk, content = isi)
    }
}
