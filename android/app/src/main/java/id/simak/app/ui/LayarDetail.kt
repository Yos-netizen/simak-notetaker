package id.simak.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import id.simak.app.data.Rapat

private val NAMA_JENIS = mapOf(
    Rapat.JENIS_TATAP_MUKA to "Tatap muka", Rapat.JENIS_ONLINE to "Online", Rapat.JENIS_CAMPURAN to "Campuran",
)

@Composable
fun LayarDetail(
    rapat: Rapat, memutar: Boolean, sibuk: Boolean,
    onKembali: () -> Unit, onJudul: (String) -> Unit, onJenis: (String) -> Unit, onRahasia: (Boolean) -> Unit,
    onPutar: () -> Unit, onBagikanPaket: () -> Unit, onBagikanTeks: () -> Unit,
    onHapusMomen: (Int) -> Unit, onHapusRapat: () -> Unit,
) {
    var ubahJudul by remember { mutableStateOf(false) }
    var hapus by remember { mutableStateOf(false) }
    var hapusMomen by remember { mutableStateOf<Int?>(null) }
    var peringatanRahasia by remember { mutableStateOf(false) }

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        TombolTeks("Kembali", onKembali)
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(rapat.judul, style = MaterialTheme.typography.headlineMedium)
            Text(
                tanggalPendek(rapat.mulai) + " · " + jamMulai(rapat.mulai) + (rapat.durasiDetik?.let { " · " + jam(it) } ?: "") +
                    " · " + if (rapat.asal == Rapat.ASAL_IMPOR) "diimpor" else "direkam di HP",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TombolGaris("Ubah judul", { ubahJudul = true })
            TombolGaris(if (memutar) "Hentikan putar" else "Putar rekaman", onPutar, aktif = rapat.audio != null)
        }

        Kartu {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("Jenis rapat", style = MaterialTheme.typography.titleMedium)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Rapat.JENIS.forEach { j -> FilterChip(rapat.jenis == j, { onJenis(j) }, { Text(NAMA_JENIS[j] ?: j) }) }
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("Rahasia", style = MaterialTheme.typography.titleMedium)
                        Text(
                            "Rapat Rahasia tidak dikirim ke layanan awan. Simak Android tidak memakai layanan awan sama sekali, " +
                                "dan tanda ini ikut ke Simak Windows.",
                            style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Switch(rapat.rahasia, onRahasia)
                }
            }
        }

        Kartu {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("Catatan dan tanda", style = MaterialTheme.typography.titleMedium)
                if (rapat.momen.isEmpty()) {
                    Text("Tidak ada catatan atau tanda di rapat ini.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                rapat.momen.forEachIndexed { i, m ->
                    Row(verticalAlignment = Alignment.Top) {
                        Column(Modifier.weight(1f)) { BarisMomen(m) }
                        TombolTeks("Hapus", { hapusMomen = i })
                    }
                }
            }
        }

        Kartu {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("Bagikan", style = MaterialTheme.typography.titleMedium)
                Text(
                    "Paket berisi rekaman, catatan, dan tanda. Buka paket itu di Simak Windows lewat Impor rekaman, " +
                        "lalu Simak Windows membuat transkrip dan ringkasannya.",
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                TombolUtama(
                    if (sibuk) "Menyiapkan paket" else "Bagikan paket ke Simak Windows",
                    { if (rapat.rahasia) peringatanRahasia = true else onBagikanPaket() },
                    Modifier.fillMaxWidth(), aktif = rapat.audio != null && !sibuk,
                )
                TombolGaris("Bagikan catatan sebagai teks", onBagikanTeks, Modifier.fillMaxWidth())
            }
        }

        TombolGaris("Hapus rapat dari HP", { hapus = true }, Modifier.fillMaxWidth())
        Spacer(Modifier.height(16.dp))
    }

    if (ubahJudul) {
        var teks by remember { mutableStateOf(rapat.judul) }
        androidx.compose.material3.AlertDialog(
            onDismissRequest = { ubahJudul = false },
            title = { Text("Ubah judul", style = MaterialTheme.typography.titleMedium) },
            text = { OutlinedTextField(teks, { teks = it }, Modifier.fillMaxWidth(), singleLine = true, shape = MaterialTheme.shapes.small) },
            confirmButton = { TombolUtama("Simpan", { onJudul(teks); ubahJudul = false }, aktif = teks.isNotBlank()) },
            dismissButton = { TombolGaris("Batal", { ubahJudul = false }) },
        )
    }
    if (hapus) {
        Konfirmasi(
            "Hapus rapat ini?",
            "Rekaman suara dan semua catatan rapat ini dihapus dari HP dan tidak bisa dikembalikan. Salinan yang sudah kamu bagikan tidak ikut terhapus.",
            "Hapus", "Batal", { hapus = false; onHapusRapat() }, { hapus = false }, berbahaya = true,
        )
    }
    hapusMomen?.let { i ->
        Konfirmasi(
            "Hapus catatan ini?", "Catatan atau tanda ini dihapus dari rapat dan tidak bisa dikembalikan.",
            "Hapus", "Batal", { hapusMomen = null; onHapusMomen(i) }, { hapusMomen = null }, berbahaya = true,
        )
    }
    if (peringatanRahasia) {
        Konfirmasi(
            "Rapat ini Rahasia",
            "Paket berisi rekaman dan catatan rapat. Simak tidak mengirimnya ke mana pun. Kamu yang memilih aplikasi dan tujuan di menu Bagikan berikutnya.",
            "Lanjut bagikan", "Batal", { peringatanRahasia = false; onBagikanPaket() }, { peringatanRahasia = false },
        )
    }
}
