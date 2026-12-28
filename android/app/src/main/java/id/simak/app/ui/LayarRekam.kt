package id.simak.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import id.simak.app.data.Gudang
import id.simak.app.data.Rapat
import id.simak.app.rekam.KeadaanRekam

/** Dialog sebelum merekam: pertanyaan persetujuan peserta, judul, dan jenis rapat. Sama dengan Simak Windows. */
@Composable
fun DialogSebelumRekam(judulAwal: String, onMulai: (judul: String, jenis: String) -> Unit, onBatal: () -> Unit) {
    var judul by rememberSaveable { mutableStateOf(judulAwal) }
    var jenis by rememberSaveable { mutableStateOf(Rapat.JENIS_TATAP_MUKA) }
    androidx.compose.material3.AlertDialog(
        onDismissRequest = onBatal,
        title = { Text("Sebelum merekam", style = MaterialTheme.typography.titleMedium) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("Sudahkah peserta diberi tahu bahwa rapat direkam?", style = MaterialTheme.typography.bodyLarge)
                OutlinedTextField(judul, { judul = it }, Modifier.fillMaxWidth(), label = { Text("Judul rapat") }, singleLine = true, shape = MaterialTheme.shapes.small)
                Text("Jenis rapat", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(jenis == Rapat.JENIS_TATAP_MUKA, { jenis = Rapat.JENIS_TATAP_MUKA }, { Text("Tatap muka") })
                    FilterChip(jenis == Rapat.JENIS_ONLINE, { jenis = Rapat.JENIS_ONLINE }, { Text("Online") })
                }
            }
        },
        confirmButton = { TombolMerah("Sudah, mulai rekam", { onMulai(judul, jenis) }) },
        dismissButton = { TombolGaris("Belum, batalkan", onBatal) },
    )
}

@Composable
fun LayarRekam(
    rapat: Rapat, keadaan: KeadaanRekam,
    onJeda: () -> Unit, onLanjut: () -> Unit, onStop: () -> Unit, onTandai: () -> Unit, onCatat: (String) -> Unit,
) {
    var catatan by rememberSaveable { mutableStateOf("") }
    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 16.dp)) {
        Text(rapat.judul, style = MaterialTheme.typography.titleLarge)
        Spacer(Modifier.height(4.dp))
        Text(
            if (keadaan.jeda) "Dijeda" else "Merekam",
            style = MaterialTheme.typography.bodyMedium,
            color = if (keadaan.jeda) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.error,
        )
        Spacer(Modifier.height(8.dp))
        Text(jam(keadaan.detik), style = HurufWaktu, modifier = Modifier.fillMaxWidth())
        Spacer(Modifier.height(16.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
            TombolGaris(if (keadaan.jeda) "Lanjut" else "Jeda", if (keadaan.jeda) onLanjut else onJeda, Modifier.weight(1f))
            TombolMerah("Stop dan simpan", onStop, Modifier.weight(1f))
        }
        Spacer(Modifier.height(16.dp))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.Bottom) {
            OutlinedTextField(
                catatan, { catatan = it }, Modifier.weight(1f), label = { Text("Catatan") },
                placeholder = { Text("Ketik hal penting, misalnya keputusan atau tugas") }, shape = MaterialTheme.shapes.small, maxLines = 4,
            )
            TombolUtama("Catat", { onCatat(catatan); catatan = "" }, aktif = catatan.isNotBlank())
        }
        Spacer(Modifier.height(8.dp))
        TombolGaris("Tandai momen penting", onTandai, Modifier.fillMaxWidth())
        Spacer(Modifier.height(12.dp))
        if (rapat.momen.isNotEmpty()) {
            LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                itemsIndexed(rapat.momen.reversed()) { _, m -> BarisMomen(m) }
            }
        } else {
            Text(
                "Catatan yang kamu ketik dikirim ke AI sebagai petunjuk bagian penting saat rapat diproses di Simak Windows.",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        keadaan.galat?.let {
            Spacer(Modifier.height(8.dp))
            Text(it, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onErrorContainer)
        }
    }
}

@Composable
fun BarisMomen(m: id.simak.app.data.Momen) {
    Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.Top) {
        Text(jam(m.detik), style = HurufWaktuKecil, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 2.dp))
        Text(
            if (m.jenis == id.simak.app.data.Momen.CATATAN) m.teks else "Ditandai penting",
            style = MaterialTheme.typography.bodyMedium,
        )
    }
}

fun judulBawaanSekarang(): String = Gudang.judulBawaan(java.time.OffsetDateTime.now())
