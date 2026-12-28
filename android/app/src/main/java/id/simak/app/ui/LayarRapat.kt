package id.simak.app.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import id.simak.app.data.Rapat

@Composable
fun LayarRapat(
    daftar: List<Rapat>, pesan: String?,
    onBuka: (Rapat) -> Unit, onRekam: () -> Unit, onImpor: () -> Unit, onPengaturan: () -> Unit,
) {
    var cari by rememberSaveable { mutableStateOf("") }
    val tampil = remember(daftar, cari) {
        val k = cari.trim().lowercase()
        if (k.isEmpty()) daftar else daftar.filter { r -> r.judul.lowercase().contains(k) || r.momen.any { it.teks.lowercase().contains(k) } }
    }
    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp)) {
        Row(Modifier.fillMaxWidth().padding(top = 16.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("Rapat", Modifier.weight(1f), style = MaterialTheme.typography.headlineMedium)
            TombolTeks("Pengaturan", onPengaturan)
        }
        if (pesan != null) {
            Spacer(Modifier.height(8.dp))
            Text(pesan, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onErrorContainer)
        }
        Spacer(Modifier.height(12.dp))
        OutlinedTextField(
            cari, { cari = it }, Modifier.fillMaxWidth(), label = { Text("Cari rapat") },
            placeholder = { Text("Judul atau catatan") }, singleLine = true, shape = MaterialTheme.shapes.small,
        )
        Spacer(Modifier.height(12.dp))
        if (daftar.isEmpty()) {
            Column(Modifier.weight(1f).fillMaxWidth().padding(vertical = 24.dp), verticalArrangement = Arrangement.Center) {
                Text("Belum ada rapat", style = MaterialTheme.typography.titleLarge)
                Spacer(Modifier.height(8.dp))
                Text(
                    "Tekan Rekam rapat untuk mulai merekam, atau Impor rekaman untuk memakai berkas suara yang sudah ada. " +
                        "Rekaman tersimpan di HP ini dan baru keluar bila kamu membagikannya.",
                    style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        } else {
            LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(tampil, key = { it.uid }) { r -> BarisRapat(r) { onBuka(r) } }
            }
        }
        Spacer(Modifier.height(12.dp))
        TombolGaris("Impor rekaman", onImpor, Modifier.fillMaxWidth())
        Spacer(Modifier.height(8.dp))
        TombolMerah("Rekam rapat", onRekam, Modifier.fillMaxWidth())
        Spacer(Modifier.height(16.dp))
    }
}

@Composable
private fun BarisRapat(r: Rapat, onKlik: () -> Unit) {
    Kartu(Modifier.clickable(onClick = onKlik)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(r.judul, style = MaterialTheme.typography.titleMedium)
            Text(
                tanggalPendek(r.mulai) + " · " + jamMulai(r.mulai) + (r.durasiDetik?.let { " · " + jam(it) } ?: ""),
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (!r.selesai) Lencana("Belum disimpan") else Lencana("Disimpan di HP")
                if (r.rahasia) Lencana("Rahasia")
                if (r.momen.isNotEmpty()) Lencana("${r.momen.size} catatan dan tanda")
            }
        }
    }
}
