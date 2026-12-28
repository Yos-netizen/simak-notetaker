package id.simak.app.data

import android.content.Context

/** Pengaturan tampilan: tema (ikuti sistem, terang, gelap) dan aksen. Hanya dua nilai, tersimpan di HP ini. */
class Pengaturan(konteks: Context) {
    private val pref = konteks.getSharedPreferences("pengaturan", Context.MODE_PRIVATE)

    var tema: String
        get() = pref.getString("tema", TEMA_IKUTI) ?: TEMA_IKUTI
        set(v) = pref.edit().putString("tema", v).apply()

    var aksen: String
        get() = pref.getString("aksen", "biru") ?: "biru"
        set(v) = pref.edit().putString("aksen", v).apply()

    companion object {
        const val TEMA_IKUTI = "ikuti"
        const val TEMA_TERANG = "terang"
        const val TEMA_GELAP = "gelap"
    }
}
