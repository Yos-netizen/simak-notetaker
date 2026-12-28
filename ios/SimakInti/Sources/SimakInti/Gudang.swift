import Foundation

public enum GalatGudang: Error, Equatable {
    case uidTidakSah
    case tidakAda
}

/// Satu folder per rapat, berisi `rapat.json` dan berkas suaranya.
public final class Gudang: @unchecked Sendable {
    public let akar: URL
    private let sekarang: () -> Date
    private let zona: TimeZone
    private let kunci = NSRecursiveLock()

    public init(akar: URL, zona: TimeZone = .current, sekarang: @escaping () -> Date = Date.init) throws {
        self.akar = akar
        self.zona = zona
        self.sekarang = sekarang
        try FileManager.default.createDirectory(at: akar, withIntermediateDirectories: true)
    }

    public func folder(_ uid: String) throws -> URL {
        guard UUID(uuidString: uid) != nil else { throw GalatGudang.uidTidakSah }
        return akar.appendingPathComponent(uid, isDirectory: true)
    }

    public func judulBawaan() -> String {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = zona
        f.dateFormat = "dd-MM-yyyy HH.mm"
        return "Rapat " + f.string(from: sekarang())
    }

    public func buat(judul: String, jenis: JenisRapat = .tatapMuka, diimpor: Bool = false) throws -> Rapat {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        f.timeZone = zona
        let bersih = Teks.rapikan(judul, batas: Teks.batasJudul)
        let rapat = Rapat(uid: UUID().uuidString.lowercased(), judul: bersih.isEmpty ? judulBawaan() : bersih,
                          mulai: f.string(from: sekarang()), jenis: jenis, diimpor: diimpor)
        try FileManager.default.createDirectory(at: folder(rapat.uid), withIntermediateDirectories: true)
        try simpan(rapat)
        return rapat
    }

    public func ambil(_ uid: String) -> Rapat? {
        kunci.lock()
        defer { kunci.unlock() }
        guard let berkas = try? folder(uid).appendingPathComponent("rapat.json"), let data = try? Data(contentsOf: berkas) else { return nil }
        return try? JSONDecoder().decode(Rapat.self, from: data)
    }

    /// Terbaru di atas. Folder yang `rapat.json`-nya rusak dilewati, tidak dihapus.
    public func daftar() -> [Rapat] {
        let nama = (try? FileManager.default.contentsOfDirectory(atPath: akar.path)) ?? []
        let f = ISO8601DateFormatter()
        return nama.compactMap(ambil).sorted { (f.date(from: $0.mulai) ?? .distantPast) > (f.date(from: $1.mulai) ?? .distantPast) }
    }

    @discardableResult
    public func ubah(_ uid: String, _ perubahan: (inout Rapat) -> Void) throws -> Rapat {
        kunci.lock()
        defer { kunci.unlock() }
        guard var rapat = ambil(uid) else { throw GalatGudang.tidakAda }
        perubahan(&rapat)
        try simpan(rapat)
        return rapat
    }

    @discardableResult
    public func ubahJudul(_ uid: String, _ judul: String) throws -> Rapat {
        let bersih = Teks.rapikan(judul, batas: Teks.batasJudul)
        return try ubah(uid) { if !bersih.isEmpty { $0.judul = bersih } }
    }

    @discardableResult
    public func tambahMomen(_ uid: String, detik: Double, catatan: String? = nil) throws -> Rapat {
        let teks = catatan.map { Teks.rapikan($0, batas: Teks.batasCatatan) }
        return try ubah(uid) {
            if let teks, teks.isEmpty { return }
            $0.momen.append(Momen(detik: max(0, detik), jenis: teks == nil ? .tanda : .catatan, teks: teks ?? ""))
            $0.momen.sort { $0.detik < $1.detik }
        }
    }

    @discardableResult
    public func selesaikan(_ uid: String, audio: String, durasi: Double) throws -> Rapat {
        try ubah(uid) {
            $0.audio = audio
            $0.durasiDetik = durasi
            $0.selesai = true
        }
    }

    public func hapus(_ uid: String) throws {
        try FileManager.default.removeItem(at: folder(uid))
    }

    /// Tandai selesai rekaman yang terputus karena aplikasi dihentikan. Rapat tanpa suara dan tanpa catatan dibuang.
    public func pulihkan(kecuali: String? = nil, namaAudio: String, durasi: (URL) -> Double?) -> [String] {
        var pulih: [String] = []
        for r in daftar() where !r.selesai && !r.diimpor && r.uid != kecuali {
            guard let suara = try? folder(r.uid).appendingPathComponent(namaAudio) else { continue }
            let ukuran = (try? FileManager.default.attributesOfItem(atPath: suara.path)[.size] as? NSNumber)?.int64Value ?? 0
            if ukuran > 0 {
                if (try? selesaikan(r.uid, audio: namaAudio, durasi: durasi(suara) ?? r.momen.last?.detik ?? 0)) != nil { pulih.append(r.uid) }
            } else if r.momen.isEmpty {
                try? hapus(r.uid)
            }
        }
        return pulih
    }

    private func simpan(_ rapat: Rapat) throws {
        kunci.lock()
        defer { kunci.unlock() }
        let berkas = try folder(rapat.uid).appendingPathComponent("rapat.json")
        #if os(iOS)
        // Catatan disimpan saat layar terkunci, jadi kelas `complete` akan membuat penyimpanan gagal di tengah rapat
        try JSONEncoder().encode(rapat).write(to: berkas, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        #else
        try JSONEncoder().encode(rapat).write(to: berkas, options: .atomic)
        #endif
    }
}
