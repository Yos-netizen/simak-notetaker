package id.simak.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

/** Tinggi minimal 48 dp untuk semua kontrol yang disentuh. */
private val TINGGI = 48.dp

@Composable
fun TombolUtama(teks: String, onClick: () -> Unit, modifier: Modifier = Modifier, aktif: Boolean = true) {
    Button(onClick, modifier.heightIn(min = TINGGI), enabled = aktif, shape = MaterialTheme.shapes.small) { Text(teks) }
}

@Composable
fun TombolGaris(teks: String, onClick: () -> Unit, modifier: Modifier = Modifier, aktif: Boolean = true) {
    OutlinedButton(
        onClick, modifier.heightIn(min = TINGGI), enabled = aktif, shape = MaterialTheme.shapes.small,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
        colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.onSurface),
    ) { Text(teks) }
}

/** Merah hanya untuk merekam dan hal berbahaya, seperti di Simak Windows. */
@Composable
fun TombolMerah(teks: String, onClick: () -> Unit, modifier: Modifier = Modifier, aktif: Boolean = true) {
    Button(
        onClick, modifier.heightIn(min = 56.dp), enabled = aktif, shape = MaterialTheme.shapes.small,
        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error, contentColor = MaterialTheme.colorScheme.onError),
    ) { Text(teks) }
}

@Composable
fun TombolTeks(teks: String, onClick: () -> Unit, modifier: Modifier = Modifier) {
    TextButton(onClick, modifier.heightIn(min = TINGGI)) { Text(teks) }
}

@Composable
fun Kartu(modifier: Modifier = Modifier, isi: @Composable () -> Unit) {
    Surface(
        modifier = modifier.fillMaxWidth(), shape = MaterialTheme.shapes.large, color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) { isi() }
}

@Composable
fun Lencana(teks: String, modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier, shape = MaterialTheme.shapes.extraSmall, color = MaterialTheme.colorScheme.surfaceVariant,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) { Text(teks, Modifier.padding(horizontal = 8.dp, vertical = 4.dp), style = MaterialTheme.typography.labelMedium) }
}

@Composable
fun Konfirmasi(
    judul: String, isi: String, ya: String, tidak: String,
    onYa: () -> Unit, onTidak: () -> Unit, berbahaya: Boolean = false,
) {
    AlertDialog(
        onDismissRequest = onTidak,
        title = { Text(judul, style = MaterialTheme.typography.titleMedium) },
        text = { Text(isi, style = MaterialTheme.typography.bodyMedium) },
        confirmButton = {
            if (berbahaya) TombolMerah(ya, onYa) else TombolUtama(ya, onYa)
        },
        dismissButton = { TombolGaris(tidak, onTidak) },
    )
}

@Composable
fun Halaman(isi: @Composable () -> Unit) {
    Column(Modifier.fillMaxWidth().padding(PaddingValues(horizontal = 16.dp, vertical = 16.dp)), verticalArrangement = Arrangement.spacedBy(16.dp)) { isi() }
}
