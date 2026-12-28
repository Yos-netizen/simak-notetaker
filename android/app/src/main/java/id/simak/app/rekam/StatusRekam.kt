package id.simak.app.rekam

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update

/** Keadaan rekaman yang sedang berjalan, dibaca layar Rekam. Satu rekaman pada satu waktu. */
data class KeadaanRekam(
    val uid: String? = null,
    val jalan: Boolean = false,
    val jeda: Boolean = false,
    /** Waktu rekaman dalam detik, tidak termasuk waktu jeda. */
    val detik: Double = 0.0,
    val galat: String? = null,
)

object StatusRekam {
    private val _keadaan = MutableStateFlow(KeadaanRekam())
    val keadaan: StateFlow<KeadaanRekam> = _keadaan

    fun ubah(ubah: (KeadaanRekam) -> KeadaanRekam) = _keadaan.update { ubah(it) }
    fun setel(k: KeadaanRekam) { _keadaan.value = k }
}
