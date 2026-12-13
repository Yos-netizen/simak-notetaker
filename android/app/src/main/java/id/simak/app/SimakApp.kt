package id.simak.app

import android.app.Application
import id.simak.app.data.Gudang
import java.io.File

class SimakApp : Application() {
    lateinit var gudang: Gudang
        private set

    override fun onCreate() {
        super.onCreate()
        gudang = Gudang(File(filesDir, "rapat"))
    }
}
