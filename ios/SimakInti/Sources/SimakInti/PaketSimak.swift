import Foundation

public enum GalatPaket: Error, Equatable {
    case tanpaSuara
    case terlaluBesar
}

/// Penulis paket `.simak` versi 1. Formatnya di `kontrak/paket-simak.md`, pembacanya `notula/paket_hp.py`.
public enum PaketSimak {
    static let tipe = ["ogg": "audio/ogg", "m4a": "audio/mp4", "mp4": "audio/mp4", "aac": "audio/aac",
                       "mp3": "audio/mpeg", "wav": "audio/wav", "webm": "audio/webm"]

    /// Akhiran yang dibuka Simak Windows, atau nil. `.opus` adalah Ogg, dan Windows hanya mengenalnya sebagai `.ogg`.
    public static func akhiranSuara(_ nama: String) -> String? {
        let akhiran = (nama as NSString).pathExtension.lowercased()
        let hasil = akhiran == "opus" ? "ogg" : akhiran
        return tipe[hasil] == nil ? nil : hasil
    }

    public static func rapatJson(_ r: Rapat) throws -> Data {
        guard let audio = r.audio else { throw GalatPaket.tanpaSuara }
        let isi: [String: Any] = [
            "format": "simak-paket", "versi": 1, "uid": r.uid, "judul": r.judul, "mulai": r.mulai,
            "durasi_detik": r.durasiDetik.map { $0 as Any } ?? NSNull(), "jenis": r.jenis.rawValue, "rahasia": r.rahasia,
            "perangkat": "iPhone",
            "momen": r.momen.map { ["detik": $0.detik, "jenis": $0.jenis.rawValue, "teks": $0.teks] as [String: Any] },
            "audio": ["berkas": audio, "tipe": tipe[(audio as NSString).pathExtension] ?? "application/octet-stream"],
        ]
        return try JSONSerialization.data(withJSONObject: isi, options: [.sortedKeys, .prettyPrinted])
    }

    public static func namaBerkas(_ r: Rapat) -> String {
        let huruf = r.judul.lowercased().map { $0.isASCII && ($0.isLetter || $0.isNumber) ? $0 : "-" }
        let judul = String(huruf).split(separator: "-").joined(separator: "-").prefix(40)
        return "\(r.mulai.prefix(10))-\(judul.isEmpty ? "rapat" : String(judul)).simak"
    }

    public static func tulis(_ r: Rapat, folder: URL, ke tujuan: URL) throws {
        let json = try rapatJson(r)
        guard let audio = r.audio else { throw GalatPaket.tanpaSuara }
        let suara = folder.appendingPathComponent(audio)
        let ukuran = (try? FileManager.default.attributesOfItem(atPath: suara.path)[.size] as? NSNumber)?.int64Value ?? 0
        guard ukuran > 0 else { throw GalatPaket.tanpaSuara }
        guard ukuran < 2 << 30 else { throw GalatPaket.terlaluBesar }

        try FileManager.default.createDirectory(at: tujuan.deletingLastPathComponent(), withIntermediateDirectories: true)
        FileManager.default.createFile(atPath: tujuan.path, contents: nil)
        var zip = try PenulisZip(tujuan)
        try zip.tambah("rapat.json", ukuran: json.count) { try $0(json) }
        try zip.tambah(audio, ukuran: Int(ukuran)) { tulis in
            let masuk = try FileHandle(forReadingFrom: suara)
            defer { try? masuk.close() }
            while let potongan = try masuk.read(upToCount: 1 << 20), !potongan.isEmpty { try tulis(potongan) }
        }
        try zip.tutup()
    }
}

/// Zip tanpa kompresi: suara sudah termampatkan, dan iOS tidak menyediakan penulis zip.
struct PenulisZip {
    private let keluar: FileHandle
    private var daftarIsi = Data()
    private var jumlah: UInt16 = 0
    private var posisi: UInt32 = 0

    init(_ berkas: URL) throws { keluar = try FileHandle(forWritingTo: berkas) }

    mutating func tambah(_ nama: String, ukuran: Int, isi: ((Data) throws -> Void) throws -> Void) throws {
        let namaData = Data(nama.utf8)
        let awal = posisi
        // CRC baru diketahui sesudah isi ditulis, lalu kepala ditulis ulang di tempatnya
        try keluar.write(contentsOf: kepala(namaData, crc: 0, ukuran: 0))
        var crc = CRC32()
        var tertulis = 0
        try isi { potongan in
            crc.tambah(potongan)
            tertulis += potongan.count
            try keluar.write(contentsOf: potongan)
        }
        let akhir = try keluar.offset()
        try keluar.seek(toOffset: UInt64(awal))
        try keluar.write(contentsOf: kepala(namaData, crc: crc.nilai, ukuran: UInt32(tertulis)))
        try keluar.seek(toOffset: akhir)
        posisi = UInt32(akhir)

        daftarIsi.le(UInt32(0x0201_4B50)); daftarIsi.le(UInt16(20))
        daftarIsi.append(kolom(crc: crc.nilai, ukuran: UInt32(tertulis), nama: namaData))
        daftarIsi.le(UInt16(0)); daftarIsi.le(UInt16(0)); daftarIsi.le(UInt16(0)); daftarIsi.le(UInt32(0)); daftarIsi.le(awal)
        daftarIsi.append(namaData)
        jumlah += 1
    }

    mutating func tutup() throws {
        try keluar.write(contentsOf: daftarIsi)
        var ekor = Data()
        ekor.le(UInt32(0x0605_4B50)); ekor.le(UInt16(0)); ekor.le(UInt16(0)); ekor.le(jumlah); ekor.le(jumlah)
        ekor.le(UInt32(daftarIsi.count)); ekor.le(posisi); ekor.le(UInt16(0))
        try keluar.write(contentsOf: ekor)
        try keluar.close()
    }

    private func kepala(_ nama: Data, crc: UInt32, ukuran: UInt32) -> Data {
        var d = Data()
        d.le(UInt32(0x0403_4B50))
        d.append(kolom(crc: crc, ukuran: ukuran, nama: nama))
        d.append(nama)
        return d
    }

    /// Kolom yang sama di kepala lokal dan daftar isi. Bit 11: nama berkas UTF-8. Tanggal 1-1-1980, nilai terkecil yang sah.
    private func kolom(crc: UInt32, ukuran: UInt32, nama: Data) -> Data {
        var d = Data()
        d.le(UInt16(20)); d.le(UInt16(1 << 11)); d.le(UInt16(0)); d.le(UInt16(0)); d.le(UInt16(0x21))
        d.le(crc); d.le(ukuran); d.le(ukuran); d.le(UInt16(nama.count)); d.le(UInt16(0))
        return d
    }
}

struct CRC32 {
    private static let tabel: [UInt32] = (0..<256).map { i in
        (0..<8).reduce(UInt32(i)) { c, _ in c & 1 == 1 ? 0xEDB8_8320 ^ (c >> 1) : c >> 1 }
    }
    private var c: UInt32 = 0xFFFF_FFFF
    var nilai: UInt32 { c ^ 0xFFFF_FFFF }

    mutating func tambah(_ data: Data) {
        data.withUnsafeBytes { for b in $0 { c = Self.tabel[Int((c ^ UInt32(b)) & 0xFF)] ^ (c >> 8) } }
    }
}

private extension Data {
    mutating func le<T: FixedWidthInteger>(_ nilai: T) {
        Swift.withUnsafeBytes(of: nilai.littleEndian) { append(contentsOf: $0) }
    }
}
