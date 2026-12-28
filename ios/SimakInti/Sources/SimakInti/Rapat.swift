import Foundation

public struct Momen: Codable, Equatable, Sendable {
    public enum Jenis: String, Codable, Sendable { case tanda, catatan }
    public var detik: Double
    public var jenis: Jenis
    public var teks: String

    public init(detik: Double, jenis: Jenis, teks: String = "") {
        self.detik = detik
        self.jenis = jenis
        self.teks = teks
    }
}

public enum JenisRapat: String, Codable, CaseIterable, Sendable {
    case tatapMuka = "tatap_muka"
    case online
    case campuran

    public var nama: String {
        switch self {
        case .tatapMuka: return "Tatap muka"
        case .online: return "Online"
        case .campuran: return "Campuran"
        }
    }
}

/// Satu rapat di iPhone. Kolomnya sama dengan `rapat.json` di Simak Android; `selesai` dan `diimpor` tidak ikut ke paket.
public struct Rapat: Codable, Equatable, Identifiable, Sendable {
    public let uid: String
    public var judul: String
    /// ISO 8601 dengan zona waktu tempat rekaman dibuat.
    public let mulai: String
    public var durasiDetik: Double?
    public var jenis: JenisRapat
    public var rahasia: Bool
    public var audio: String?
    public var momen: [Momen]
    public var selesai: Bool
    public var diimpor: Bool

    public var id: String { uid }

    enum CodingKeys: String, CodingKey {
        case uid, judul, mulai, jenis, rahasia, audio, momen, selesai, diimpor
        case durasiDetik = "durasi_detik"
    }

    public init(uid: String, judul: String, mulai: String, durasiDetik: Double? = nil, jenis: JenisRapat = .tatapMuka,
                rahasia: Bool = false, audio: String? = nil, momen: [Momen] = [], selesai: Bool = false, diimpor: Bool = false) {
        self.uid = uid
        self.judul = judul
        self.mulai = mulai
        self.durasiDetik = durasiDetik
        self.jenis = jenis
        self.rahasia = rahasia
        self.audio = audio
        self.momen = momen
        self.selesai = selesai
        self.diimpor = diimpor
    }
}

public enum Teks {
    public static let batasJudul = 120
    public static let batasCatatan = 500

    /// Satu baris tanpa karakter kontrol. `prefix` pada String Swift memotong per karakter utuh, jadi emoji tidak terbelah.
    public static func rapikan(_ teks: String, batas: Int) -> String {
        let bagian = teks.unicodeScalars.split { CharacterSet.whitespacesAndNewlines.union(.controlCharacters).contains($0) && $0 != "\u{200D}" }
        return String(bagian.map { String($0) }.joined(separator: " ").prefix(batas))
    }

    /// 75 menjadi 01:15, 3725 menjadi 1:02:05.
    public static func jam(_ detik: Double) -> String {
        let t = Int(max(0, detik))
        let ekor = String(format: "%02d:%02d", t % 3600 / 60, t % 60)
        return t >= 3600 ? "\(t / 3600):\(ekor)" : ekor
    }

    /// "rapat_mitra-21-10.m4a" menjadi "rapat mitra 21 10", sama dengan impor di Simak Windows.
    public static func judulDariBerkas(_ nama: String) -> String {
        let tanpaAkhiran = (nama as NSString).deletingPathExtension
        let pisah = tanpaAkhiran.replacingOccurrences(of: "_", with: " ").replacingOccurrences(of: "-", with: " ")
        let judul = rapikan(pisah, batas: 80)
        return judul.isEmpty ? "Rekaman impor" : judul
    }
}
