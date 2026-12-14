package id.simak.app

import android.Manifest
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.view.WindowManager
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.material3.Surface
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import id.simak.app.data.Gudang
import id.simak.app.data.HasilImpor
import id.simak.app.data.ImporAudio
import id.simak.app.data.Momen
import id.simak.app.data.PaketSimak
import id.simak.app.data.Pengaturan
import id.simak.app.data.Rapat
import id.simak.app.rekam.PerekamService
import id.simak.app.rekam.StatusRekam
import id.simak.app.ui.DialogSebelumRekam
import id.simak.app.ui.LayarDetail
import id.simak.app.ui.LayarPengaturan
import id.simak.app.ui.LayarRapat
import id.simak.app.ui.LayarRekam
import id.simak.app.ui.SimakTema
import id.simak.app.ui.jam
import id.simak.app.ui.judulBawaanSekarang
import id.simak.app.ui.tanggalPendek
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

class MainActivity : ComponentActivity() {
    private var uriMasuk by mutableStateOf<Uri?>(null)

    override fun onCreate(savedInstanceState: android.os.Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        bersihkanPaketLama(this)
        uriMasuk = uriDariIntent(intent)
        val pengaturan = Pengaturan(this)
        setContent {
            var tema by remember { mutableStateOf(pengaturan.tema) }
            var aksen by remember { mutableStateOf(pengaturan.aksen) }
            val gelap = when (tema) {
                Pengaturan.TEMA_TERANG -> false
                Pengaturan.TEMA_GELAP -> true
                else -> isSystemInDarkTheme()
            }
            SimakTema(gelap, aksen) {
                Surface(Modifier.fillMaxSize().safeDrawingPadding(), color = MaterialTheme.colorScheme.background) {
                    Aplikasi(
                        gudang = (application as SimakApp).gudang, tema = tema, aksen = aksen,
                        uriMasuk = uriMasuk, onUriDipakai = { uriMasuk = null },
                        setTema = { tema = it; pengaturan.tema = it }, setAksen = { aksen = it; pengaturan.aksen = it },
                        amankanLayar = { aman ->
                            // Layar rapat Rahasia tidak bisa di-screenshot dan tidak tampil di daftar aplikasi terbaru
                            if (aman) window.addFlags(WindowManager.LayoutParams.FLAG_SECURE) else window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
                        },
                    )
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        uriDariIntent(intent)?.let { uriMasuk = it }
    }

    private fun uriDariIntent(i: Intent?): Uri? =
        if (i?.action == Intent.ACTION_SEND) {
            @Suppress("DEPRECATION")
            if (Build.VERSION.SDK_INT >= 33) i.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java) else i.getParcelableExtra(Intent.EXTRA_STREAM)
        } else null

    private fun bersihkanPaketLama(konteks: Context) {
        File(konteks.cacheDir, "paket").deleteRecursively()
    }
}

private sealed interface Layar {
    data object Daftar : Layar
    data object Pengaturan : Layar
    data class Rekam(val uid: String) : Layar
    data class Detail(val uid: String) : Layar
}

@Composable
private fun Aplikasi(
    gudang: Gudang, tema: String, aksen: String, uriMasuk: Uri?, onUriDipakai: () -> Unit,
    setTema: (String) -> Unit, setAksen: (String) -> Unit, amankanLayar: (Boolean) -> Unit,
) {
    val konteks = LocalContext.current
    val skop = rememberCoroutineScope()
    var layar by remember { mutableStateOf<Layar>(Layar.Daftar) }
    var versi by remember { mutableIntStateOf(0) } // dinaikkan setiap data berubah supaya daftar dibaca ulang
    var pesan by remember { mutableStateOf<String?>(null) }
    var dialogRekam by rememberSaveable { mutableStateOf(false) }
    var memutar by remember { mutableStateOf(false) }
    var sibukPaket by remember { mutableStateOf(false) }
    val pemutar = remember { Pemutar() }
    val rekaman by StatusRekam.keadaan.collectAsStateWithLifecycle()

    val daftar = remember(versi) { gudang.daftar() }
    fun segarkan() { versi++ }

    // Rekaman yang sedang berjalan membawa pemakai ke layar Rekam; saat berhenti, ke rapat yang baru disimpan
    var rekamBerjalan by remember { mutableStateOf(false) }
    LaunchedEffect(rekaman) {
        val l = layar
        if (rekaman.jalan && rekaman.uid != null) {
            rekamBerjalan = true
            if (l !is Layar.Rekam) layar = Layar.Rekam(rekaman.uid!!)
        } else if (l is Layar.Rekam && (rekamBerjalan || rekaman.galat != null)) {
            rekamBerjalan = false
            val r = gudang.ambil(l.uid)
            if (r != null && r.selesai) {
                layar = Layar.Detail(l.uid)
            } else {
                if (r != null) gudang.hapus(l.uid) // rekaman gagal dimulai: rapat kosong dibuang
                pesan = rekaman.galat
                layar = Layar.Daftar
            }
            segarkan()
        }
    }
    LaunchedEffect(layar) {
        val rahasia = (layar as? Layar.Detail)?.let { gudang.ambil(it.uid)?.rahasia } == true
        amankanLayar(rahasia)
        if (layar !is Layar.Detail) { pemutar.henti(); memutar = false }
    }

    fun impor(uri: Uri) {
        skop.launch {
            val hasil = withContext(Dispatchers.IO) { ImporAudio.impor(konteks, gudang, uri) }
            segarkan()
            when (hasil) {
                is HasilImpor.Berhasil -> layar = Layar.Detail(hasil.rapat.uid)
                is HasilImpor.Gagal -> pesan = hasil.pesan
            }
        }
    }
    LaunchedEffect(Unit) {
        val pulih = withContext(Dispatchers.IO) {
            gudang.pulihkan(StatusRekam.keadaan.value.uid) { ImporAudio.durasiBerkas(it) }
        }
        if (pulih.isNotEmpty()) {
            segarkan()
            pesan = if (pulih.size == 1) "Satu rekaman yang terputus sudah dipulihkan." else "${pulih.size} rekaman yang terputus sudah dipulihkan."
        }
    }
    LaunchedEffect(uriMasuk) { uriMasuk?.let { impor(it); onUriDipakai() } }

    val pilihBerkas = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> uri?.let { impor(it) } }
    val izin = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { hasil ->
        if (hasil[Manifest.permission.RECORD_AUDIO] == true) dialogRekam = true
        else pesan = "Izin mikrofon diperlukan untuk merekam. Aktifkan di Pengaturan HP, bagian Izin aplikasi."
    }
    fun mintaRekam() {
        pesan = null
        val perlu = buildList {
            if (ContextCompat.checkSelfPermission(konteks, Manifest.permission.RECORD_AUDIO) != android.content.pm.PackageManager.PERMISSION_GRANTED) add(Manifest.permission.RECORD_AUDIO)
            if (Build.VERSION.SDK_INT >= 33 && ContextCompat.checkSelfPermission(konteks, Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED) add(Manifest.permission.POST_NOTIFICATIONS)
        }
        if (perlu.isEmpty()) dialogRekam = true else izin.launch(perlu.toTypedArray())
    }

    BackHandler(enabled = layar !is Layar.Daftar && layar !is Layar.Rekam) { layar = Layar.Daftar }

    when (val l = layar) {
        Layar.Daftar -> LayarRapat(
            daftar, pesan, onBuka = { layar = Layar.Detail(it.uid) }, onRekam = ::mintaRekam,
            onImpor = { pesan = null; pilihBerkas.launch(arrayOf("audio/*")) }, onPengaturan = { layar = Layar.Pengaturan },
        )
        Layar.Pengaturan -> LayarPengaturan(tema, aksen, "0.1.0", setTema, setAksen) { layar = Layar.Daftar }
        is Layar.Rekam -> {
            val rapat = remember(versi, rekaman.detik.toInt(), rekaman.jalan) { gudang.ambil(l.uid) }
            if (rapat != null) {
                LayarRekam(
                    rapat, rekaman,
                    onJeda = { PerekamService.jeda(konteks) }, onLanjut = { PerekamService.lanjut(konteks) },
                    onStop = { PerekamService.berhenti(konteks) },
                    onTandai = { gudang.tambahMomen(l.uid, Momen(rekaman.detik, Momen.TANDA)); segarkan() },
                    onCatat = { gudang.tambahMomen(l.uid, Momen(rekaman.detik, Momen.CATATAN, it)); segarkan() },
                )
            }
        }
        is Layar.Detail -> {
            val rapat = remember(versi, l.uid) { gudang.ambil(l.uid) }
            if (rapat == null) {
                LaunchedEffect(Unit) { layar = Layar.Daftar }
            } else LayarDetail(
                rapat, memutar, sibukPaket,
                onKembali = { layar = Layar.Daftar },
                onJudul = { gudang.ubahJudul(l.uid, it); segarkan() },
                onJenis = { gudang.ubahJenis(l.uid, it); segarkan() },
                onRahasia = { gudang.ubahRahasia(l.uid, it); segarkan(); amankanLayar(it) },
                onPutar = {
                    if (memutar) { pemutar.henti(); memutar = false }
                    else rapat.audio?.let { memutar = pemutar.putar(File(gudang.folder(l.uid), it)) { memutar = false } }
                },
                onBagikanPaket = {
                    sibukPaket = true
                    skop.launch {
                        val hasil = withContext(Dispatchers.IO) { runCatching { bagikanPaket(konteks, gudang, rapat) } }
                        sibukPaket = false
                        hasil.onFailure {
                            val galat = "Paket tidak bisa dibuat. Coba lagi."
                            pesan = galat
                            Toast.makeText(konteks, galat, Toast.LENGTH_SHORT).show()
                        }
                    }
                },
                onBagikanTeks = { bagikanTeks(konteks, rapat) },
                onHapusMomen = { gudang.hapusMomen(l.uid, it); segarkan() },
                onHapusRapat = { pemutar.henti(); memutar = false; gudang.hapus(l.uid); segarkan(); layar = Layar.Daftar },
            )
        }
    }

    if (dialogRekam) {
        DialogSebelumRekam(
            judulAwal = judulBawaanSekarang(),
            onMulai = { judul, jenis ->
                dialogRekam = false
                val rapat = gudang.buat(judul, jenis = jenis)
                layar = Layar.Rekam(rapat.uid)
                PerekamService.mulai(konteks, rapat.uid)
            },
            onBatal = { dialogRekam = false },
        )
    }
}

/** Buat paket di folder cache lalu buka menu Bagikan Android. Dipanggil di utas latar. */
private fun bagikanPaket(konteks: Context, gudang: Gudang, rapat: Rapat) {
    val berkas = File(konteks.cacheDir, "paket/" + PaketSimak.namaBerkas(rapat.judul, rapat.mulai))
    File(konteks.cacheDir, "paket").deleteRecursively()
    PaketSimak.tulis(rapat, gudang.folder(rapat.uid), berkas)
    val uri = FileProvider.getUriForFile(konteks, konteks.packageName + ".berkas", berkas)
    val kirim = Intent(Intent.ACTION_SEND).apply {
        type = "application/octet-stream"
        putExtra(Intent.EXTRA_STREAM, uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    konteks.startActivity(Intent.createChooser(kirim, "Bagikan paket Simak").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
}

private fun bagikanTeks(konteks: Context, r: Rapat) {
    val teks = buildString {
        appendLine(r.judul)
        appendLine(tanggalPendek(r.mulai) + (r.durasiDetik?.let { " · " + jam(it) } ?: ""))
        if (r.momen.isNotEmpty()) appendLine()
        r.momen.forEach { appendLine("[" + jam(it.detik) + "] " + if (it.jenis == Momen.CATATAN) it.teks else "Ditandai penting") }
    }.trim()
    val kirim = Intent(Intent.ACTION_SEND).apply { type = "text/plain"; putExtra(Intent.EXTRA_TEXT, teks) }
    konteks.startActivity(Intent.createChooser(kirim, "Bagikan catatan").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
}
