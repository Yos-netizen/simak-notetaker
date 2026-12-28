package id.simak.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import id.simak.app.data.Pengaturan

private val NAMA_AKSEN = mapOf("biru" to "Biru", "teal" to "Teal", "indigo" to "Indigo", "hitam" to "Grafit", "amber" to "Amber", "oranye" to "Oranye")

@Composable
fun LayarPengaturan(tema: String, aksen: String, versi: String, onTema: (String) -> Unit, onAksen: (String) -> Unit, onKembali: () -> Unit) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            TombolTeks("Kembali", onKembali)
        }
        Text("Pengaturan", style = MaterialTheme.typography.headlineMedium)

        Text("Tema", style = MaterialTheme.typography.titleMedium)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(tema == Pengaturan.TEMA_IKUTI, { onTema(Pengaturan.TEMA_IKUTI) }, { Text("Ikuti sistem") })
            FilterChip(tema == Pengaturan.TEMA_TERANG, { onTema(Pengaturan.TEMA_TERANG) }, { Text("Terang") })
            FilterChip(tema == Pengaturan.TEMA_GELAP, { onTema(Pengaturan.TEMA_GELAP) }, { Text("Gelap") })
        }

        Text("Warna aksen", style = MaterialTheme.typography.titleMedium)
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            TokenSimak.DAFTAR_AKSEN.chunked(3).forEach { baris ->
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    baris.forEach { kode ->
                        val warna = TokenSimak.palet(false, kode).nila
                        FilterChip(
                            aksen == kode, { onAksen(kode) }, { Text(NAMA_AKSEN[kode] ?: kode) },
                            leadingIcon = { Surface(Modifier.size(12.dp), shape = CircleShape, color = warna, border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)) {} },
                        )
                    }
                }
            }
        }

        Kartu {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Tentang Simak Android", style = MaterialTheme.typography.titleMedium)
                Text("Versi $versi", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(
                    "Versi awal: merekam rapat, mengetik catatan, dan mengemas rapat menjadi paket untuk Simak Windows. " +
                        "Transkrip dan ringkasan dibuat di Simak Windows.",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        }
        Kartu {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Privasi", style = MaterialTheme.typography.titleMedium)
                Text(
                    "Simak Android tidak punya izin internet. Rekaman dan catatan tersimpan di HP ini dan tidak ikut cadangan Google. " +
                        "Rekaman baru keluar dari HP bila kamu membagikannya lewat menu Bagikan, dan kamu yang memilih ke mana.",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        }
        Spacer(Modifier.height(8.dp))
    }
}
