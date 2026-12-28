import AVFoundation
import SimakInti

@MainActor
final class Model: ObservableObject {
    @Published private(set) var daftar: [Rapat] = []
    @Published var pesan: String?
    @Published var jalur: [String] = []
    @Published var merekam: String?

    let gudang: Gudang
    let perekam = Perekam()

    init(akar: URL? = nil) {
        var folder = akar ?? FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("rapat")
        do { gudang = try Gudang(akar: folder) } catch { fatalError("Folder rapat tidak bisa dibuat: \(error)") }
        var nilai = URLResourceValues()
        nilai.isExcludedFromBackup = true
        try? folder.setResourceValues(nilai)
        try? FileManager.default.removeItem(at: Self.folderPaket)
        let pulih = gudang.pulihkan(namaAudio: Perekam.namaAudio, durasi: Self.durasi)
        if !pulih.isEmpty { pesan = "\(pulih.count) rekaman yang terputus sudah dipulihkan." }
        perekam.saatTerhenti = { [weak self] in self?.terhentiSendiri() }
        segarkan()
    }

    nonisolated static var folderPaket: URL { FileManager.default.temporaryDirectory.appendingPathComponent("paket") }

    nonisolated static func durasi(_ berkas: URL) -> Double? {
        guard let f = try? AVAudioFile(forReading: berkas), f.length > 0 else { return nil }
        return Double(f.length) / f.fileFormat.sampleRate
    }

    func segarkan() { daftar = gudang.daftar() }

    func rapat(_ uid: String) -> Rapat? { daftar.first { $0.uid == uid } }

    func ubah(_ kerja: () throws -> Void) {
        do { try kerja() } catch { pesan = "Perubahan tidak bisa disimpan. Periksa ruang penyimpanan." }
        segarkan()
    }

    func mulaiRekam(judul: String, jenis: JenisRapat) async {
        let boleh = await withCheckedContinuation { c in AVAudioSession.sharedInstance().requestRecordPermission { c.resume(returning: $0) } }
        guard boleh else {
            pesan = "Izin mikrofon belum diberikan. Aktifkan di Pengaturan iPhone, bagian Simak."
            return
        }
        guard let baru = try? gudang.buat(judul: judul, jenis: jenis) else {
            pesan = "Rapat tidak bisa dibuat. Periksa ruang penyimpanan."
            return
        }
        do {
            try perekam.mulai(uid: baru.uid, berkas: gudang.folder(baru.uid).appendingPathComponent(Perekam.namaAudio))
            segarkan()
            merekam = baru.uid
        } catch {
            _ = perekam.berhenti()
            try? gudang.hapus(baru.uid)
            segarkan()
            pesan = "Rekaman tidak bisa dimulai. Mikrofon mungkin sedang dipakai panggilan."
        }
    }

    func selesaiRekam() {
        guard let uid = perekam.uid else { return }
        let lama = perekam.berhenti()
        ubah { try gudang.selesaikan(uid, audio: Perekam.namaAudio, durasi: lama) }
        merekam = nil
        jalur = [uid]
    }

    private func terhentiSendiri() {
        guard perekam.uid != nil else { return }
        selesaiRekam()
        pesan = "iOS menghentikan rekaman. Bagian yang sudah terekam tetap disimpan."
    }

    func impor(_ sumber: URL) {
        guard let akhiran = PaketSimak.akhiranSuara(sumber.lastPathComponent) else {
            pesan = "Jenis berkas belum didukung. Pakai MP3, M4A, WAV, MP4, AAC, atau OGG."
            return
        }
        let izin = sumber.startAccessingSecurityScopedResource()
        defer { if izin { sumber.stopAccessingSecurityScopedResource() } }
        var uid: String?
        do {
            let baru = try gudang.buat(judul: Teks.judulDariBerkas(sumber.lastPathComponent), diimpor: true)
            uid = baru.uid
            let tujuan = try gudang.folder(baru.uid).appendingPathComponent("audio.\(akhiran)")
            try FileManager.default.copyItem(at: sumber, to: tujuan)
            try gudang.ubah(baru.uid) {
                $0.audio = tujuan.lastPathComponent
                $0.durasiDetik = Self.durasi(tujuan)
                $0.selesai = true
            }
            segarkan()
            jalur = [baru.uid]
        } catch {
            if let uid { try? gudang.hapus(uid) }
            segarkan()
            pesan = "Berkas tidak bisa disalin. Periksa ruang penyimpanan."
        }
    }

    func hapus(_ uid: String) {
        jalur = []
        ubah { try gudang.hapus(uid) }
    }

    func buatPaket(_ r: Rapat) async -> URL? {
        let gudang = gudang
        let hasil = await Task.detached { () -> URL? in
            let tujuan = Self.folderPaket.appendingPathComponent(PaketSimak.namaBerkas(r))
            do {
                try? FileManager.default.removeItem(at: Self.folderPaket)
                try PaketSimak.tulis(r, folder: gudang.folder(r.uid), ke: tujuan)
                return tujuan
            } catch { return nil }
        }.value
        if hasil == nil { pesan = "Paket tidak bisa dibuat. Periksa ruang penyimpanan." }
        return hasil
    }
}
