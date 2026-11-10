"""Catatan pemakaian AI: berapa token dan detik tiap panggilan, di laptop atau di awan.

Yang dicatat hanya angka, nama layanan, dan nama model. Teks rapat dan kunci tidak pernah masuk catatan.
Catatan dipakai untuk dua hal: ringkasan pemakaian bulanan di Pengaturan, dan kecepatan nyata AI di laptop ini
(dasar saran di Perangkat, lebih jujur daripada menebak dari spesifikasi).
"""


class PencatatPemakaian:
    """Pembungkus tipis di sekitar objek AI: meneruskan semuanya, dan mencatat statistik setiap `tanya`."""

    def __init__(self, ai):
        self._ai = ai
        self.catatan_pemakaian = []

    def __getattr__(self, nama):  # hanya dipanggil bila atribut tidak ada di pembungkus ini
        return getattr(self._ai, nama)

    def tanya(self, *args, **kwargs):
        hasil = self._ai.tanya(*args, **kwargs)
        self.catatan_pemakaian.append(self._catat())
        return hasil

    def _catat(self):
        ai = self._ai
        stat = getattr(ai, "statistik", None) or {}
        awan = getattr(ai, "_awan", None) if hasattr(ai, "memakai_awan") else None
        if awan is not None:  # sesudah panggilan: kalau awan gagal di tengah jalan, _awan sudah None (jatuh ke laptop)
            layanan = getattr(awan, "kode", "gemini")
            model = getattr(awan, "model_nama", None) or getattr(awan, "model", "")
            sumber = "awan"
        else:
            lokal = getattr(ai, "_lokal", ai)
            layanan, model, sumber = "lokal", getattr(lokal, "model", ""), "lokal"
        return {"sumber": sumber, "layanan": layanan, "model": str(model),
                "token_masuk": int(stat.get("token_masuk") or 0), "token_keluar": int(stat.get("token_keluar") or 0),
                "detik": float(stat.get("detik") or 0.0)}

    def kosongkan(self):
        """Ambil semua catatan yang terkumpul dan mulai dari nol (dipanggil antrean setelah menyimpannya)."""
        catatan, self.catatan_pemakaian = self.catatan_pemakaian, []
        return catatan


def bungkus(ai):
    return ai if isinstance(ai, PencatatPemakaian) else PencatatPemakaian(ai)
