"""Skenario rapat FIKTIF untuk menguji tipe notulen dengan AI sungguhan.

Semua nama, lembaga, dan angka di sini karangan. Jangan menambahkan isi rapat asli ke berkas ini.

Tiap skenario: judul, kalimat (detik, pembicara, teks), tipe yang diharapkan disarankan AI, dan jebakan:
- harus_ada: (judul bagian, [kata alternatif]); salah satu kata harus muncul di bagian itu
- tidak_boleh: (judul bagian, [kata]); tidak satu pun boleh muncul di bagian itu
"""

R, D = "Rangga", "Dania"

SKENARIO = {
    "rapat-keputusan": {
        "judul": "Memilih lokasi seminar akhir tahun",
        "saran": "rapat-keputusan",
        "kalimat": [
            (5, R, "Baik, kita mulai. Hari ini kita harus memutuskan lokasi seminar akhir tahun, karena kontrak harus ditandatangani minggu depan."),
            (22, D, "Ada dua pilihan. Pertama Aula Kampus, kedua Gedung Serbaguna di pusat kota."),
            (40, D, "Aula Kampus sewanya murah, tiga juta rupiah per hari, tapi kapasitasnya cuma dua ratus orang."),
            (61, R, "Padahal pendaftar sudah hampir dua ratus lima puluh."),
            (75, D, "Betul. Gedung Serbaguna muat empat ratus orang, sewanya delapan juta per hari, dan ada proyektor serta pengeras suara."),
            (98, R, "Delapan juta memang lebih mahal, tapi anggaran kita masih cukup. Risikonya kalau pakai Aula, peserta harus ditolak."),
            (120, D, "Satu hal, parkir di Gedung Serbaguna terbatas. Saya khawatir peserta sulit parkir."),
            (140, R, "Dania, tolong cek tarif dan kapasitas parkir di sana sebelum Jumat ya."),
            (155, D, "Siap, saya cek sebelum Jumat."),
            (170, R, "Kalau begitu apakah kita sepakat memilih Gedung Serbaguna?"),
            (182, D, "Sepakat, kapasitas lebih penting."),
            (190, R, "Oke, keputusannya Gedung Serbaguna. Tanggal tetap lima Desember."),
            (205, R, "Soal konsumsi kita bahas lain kali saja, belum ada vendornya."),
            (216, D, "Baik, konsumsi ditunda dulu."),
        ],
        "harus_ada": [("Keputusan", ["Gedung Serbaguna"]), ("Tindak Lanjut", ["parkir"])],
        "tidak_boleh": [("Keputusan", ["parkir", "konsumsi"])],
    },
    "evaluasi-retrospektif": {
        "judul": "Evaluasi pekan raya komunitas",
        "saran": "evaluasi-retrospektif",
        "kalimat": [
            (4, R, "Terima kasih semua. Kita evaluasi acara kemarin supaya acara berikutnya lebih baik."),
            (20, D, "Yang berjalan baik menurut saya registrasi. Antrean cepat karena kita pakai kode QR."),
            (41, R, "Setuju, relawan registrasi juga sigap dan ramah."),
            (58, D, "Yang bermasalah pengeras suara. Di sesi kedua suaranya putus-putus selama sepuluh menit."),
            (79, R, "Itu karena baterai mikrofon habis dan tidak ada cadangan."),
            (95, D, "Jadwal juga molor tiga puluh menit karena sesi pembukaan kepanjangan."),
            (115, R, "Pelajarannya, kita harus punya mikrofon cadangan dan juru waktu yang tegas."),
            (133, D, "Saya akan membuat daftar periksa peralatan sebelum lima Desember."),
            (148, R, "Bagus. Saya yang urus juru waktu, dan saya pastikan sebelum rapat panitia berikutnya."),
        ],
        "harus_ada": [("Berjalan Baik", ["registrasi"]), ("Perlu Diperbaiki", ["pengeras suara", "mikrofon"]),
                      ("Tindak Lanjut", ["daftar periksa"])],
        "tidak_boleh": [("Berjalan Baik", ["pengeras suara"])],
    },
    "curah-gagasan": {
        "judul": "Gagasan kampanye literasi",
        "saran": "curah-gagasan",
        "kalimat": [
            (6, R, "Tujuan kita sore ini mencari gagasan kampanye literasi untuk pelajar. Silakan semua lempar ide, belum perlu dinilai."),
            (25, D, "Bagaimana kalau lomba foto buku favorit di media sosial?"),
            (42, R, "Boleh. Atau podcast yang mengundang penulis lokal."),
            (58, D, "Bisa juga kunjungan ke sekolah membawa kotak buku keliling."),
            (77, R, "Kalau kotak buku keliling, kita perlu relawan banyak."),
            (92, D, "Ada lagi, tantangan membaca tiga puluh hari dengan hadiah kecil."),
            (110, R, "Dari semuanya, saya condong ke lomba foto karena murah dan mudah disebar."),
            (125, D, "Saya setuju, lomba foto saja dulu. Podcast kita simpan untuk tahun depan."),
            (142, R, "Oke, lomba foto kita lanjutkan. Dania, tolong buat draf aturan lombanya sampai Rabu."),
        ],
        "harus_ada": [("Gagasan Terpilih", ["lomba foto"]), ("Gagasan", ["podcast", "kotak buku"])],
        "tidak_boleh": [("Gagasan Terpilih", ["podcast", "kotak buku"])],
    },
    "mitra-donatur": {
        "judul": "Pertemuan dengan calon donatur beasiswa",
        "saran": "mitra-donatur",
        "kalimat": [
            (5, R, "Selamat siang Ibu Sinta, terima kasih sudah berkenan bertemu. Kami dari Yayasan Karya Nusantara."),
            (20, "Sinta", "Siang. Saya sudah baca proposal beasiswa kalian. Saya tertarik pada laporan dampaknya, apakah ada laporan tahunan?"),
            (42, D, "Ada, Bu. Laporan dampak tahun lalu sudah terbit dan bisa dibaca di situs kami."),
            (58, "Sinta", "Bagus. Kalau melihat programnya, perusahaan kami bisa mendukung seratus dua puluh lima juta rupiah untuk beasiswa tahun depan."),
            (80, R, "Terima kasih banyak, Bu. Apakah dibayarkan sekaligus?"),
            (92, "Sinta", "Dua tahap. Separuh di bulan Januari, separuh lagi di bulan Juli, setelah laporan semester pertama."),
            (112, "Sinta", "Satu pertanyaan dari saya, berapa jumlah penerima beasiswa tahun lalu dan berapa yang lulus?"),
            (130, D, "Mohon maaf Bu, angka pastinya belum ada di tangan saya. Saya cek dan kabari."),
            (148, "Sinta", "Baik. Saya juga perlu surat perjanjian dari yayasan sebelum akhir bulan ini."),
            (165, R, "Kami siapkan, Bu. Dania yang kirim draf surat perjanjian paling lambat Jumat."),
        ],
        "harus_ada": [("Komitmen yang Disebut", ["125", "seratus dua puluh lima"]),
                      ("Komitmen yang Disebut", ["dua tahap", "Januari", "Juli"]),  # cara pembayaran tidak boleh hilang
                      ("Pertanyaan yang Perlu Dijawab", ["penerima", "lulus"]),
                      ("Tindak Lanjut", ["perjanjian"])],
        "tidak_boleh": [("Komitmen yang Disebut", ["laporan dampak", "laporan tahunan"])],
    },
    "seminar-pelatihan": {
        "judul": "Pelatihan literasi digital",
        "saran": "seminar-pelatihan",
        "kalimat": [
            (5, R, "Selamat pagi semua. Hari ini saya akan membahas literasi digital, terutama cara mengenali hoaks."),
            (28, R, "Pertama, apa itu hoaks. Hoaks adalah informasi palsu yang sengaja dibuat seolah-olah benar."),
            (52, R, "Kedua, ada istilah verifikasi silang, yaitu mencocokkan satu kabar dengan minimal dua sumber tepercaya."),
            (80, R, "Cara praktisnya, periksa tanggal, periksa penulis, dan cari kabar yang sama di situs berita lain."),
            (108, R, "Satu lagi, jangan langsung membagikan kabar yang membuat Anda marah, karena hoaks sengaja memancing emosi."),
            (135, D, "Pak, bagaimana kalau kabarnya datang dari grup keluarga?"),
            (148, R, "Perlakukan sama saja. Periksa dulu, lalu sampaikan dengan sopan jika ternyata keliru."),
            (170, R, "Bahan bacaan yang saya rekomendasikan ada di tautan yang saya bagikan di akhir sesi."),
        ],
        "harus_ada": [("Istilah dan Konsep", ["hoaks"]), ("Istilah dan Konsep", ["verifikasi silang"]), ("Tanya Jawab", ["grup keluarga"])],
        "tidak_boleh": [],
    },
    "rapat-proyek": {  # kontrol: saran harus tetap rapat-proyek, bukan salah satu tipe baru
        "judul": "Rapat mingguan tim program",
        "saran": "rapat-proyek",
        "kalimat": [
            (5, R, "Mari kita mulai rapat mingguan. Dania, bagaimana kemajuan modul pelatihan?"),
            (18, D, "Modul satu dan dua sudah selesai. Modul tiga baru separuh."),
            (36, R, "Ada hambatan?"),
            (42, D, "Ada. Penyunting belum mengirim hasil koreksi modul dua, jadi cetak mundur."),
            (60, R, "Oke, saya hubungi penyunting hari ini."),
            (75, D, "Kalau modul tiga, saya targetkan selesai Kamis."),
            (92, R, "Baik. Kita putuskan cetak modul satu dan dua dulu, modul tiga menyusul."),
            (108, D, "Setuju. Saya kirim ke percetakan besok."),
        ],
        "harus_ada": [("Hambatan", ["penyunting"]), ("Tindak Lanjut", ["penyunting", "percetakan"])],
        "tidak_boleh": [],
    },
}
