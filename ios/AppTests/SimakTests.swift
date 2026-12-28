import AVFoundation
import SimakInti
import SwiftUI
import XCTest
@testable import Simak

@MainActor
final class SimakTests: XCTestCase {
    private var akar: URL!

    override func setUp() { akar = FileManager.default.temporaryDirectory.appendingPathComponent("uji-\(UUID().uuidString)") }
    override func tearDown() { try? FileManager.default.removeItem(at: akar) }

    /// Nada dua detik dengan pengaturan yang sama dengan Perekam; simulator CI tidak punya mikrofon.
    private func tulisNada(_ berkas: URL) throws {
        let f = try AVAudioFile(forWriting: berkas, settings: Perekam.pengaturan)
        let buf = AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: 32_000)!
        buf.frameLength = 32_000
        for i in 0..<32_000 { buf.floatChannelData![0][i] = sin(Float(i) / 12) * 0.3 }
        try f.write(from: buf)
    }

    func testBerkasRekamanAdtsDanTetapTerbacaWalauTerpotong() throws {
        try FileManager.default.createDirectory(at: akar, withIntermediateDirectories: true)
        let berkas = akar.appendingPathComponent(Perekam.namaAudio)
        try tulisNada(berkas)
        var data = try Data(contentsOf: berkas)
        XCTAssertEqual(data[0], 0xFF, "bukan ADTS")
        XCTAssertEqual(data[1] & 0xF0, 0xF0, "bukan ADTS")
        data.removeLast(data.count / 3)
        try data.write(to: berkas)
        XCTAssertGreaterThan(try XCTUnwrap(Model.durasi(berkas)), 1)
    }

    func testRekamanTerputusPulihSaatAplikasiDibuka() throws {
        let g = try Gudang(akar: akar), r = try g.buat(judul: "Putus")
        try tulisNada(g.folder(r.uid).appendingPathComponent(Perekam.namaAudio))
        let m = Model(akar: akar)
        XCTAssertEqual(m.rapat(r.uid)?.selesai, true)
        XCTAssertGreaterThan(m.rapat(r.uid)?.durasiDetik ?? 0, 1.5)
        XCTAssertNotNil(m.pesan)
    }

    func testImporMembuatRapatDanMenolakJenisLain() async throws {
        try FileManager.default.createDirectory(at: akar, withIntermediateDirectories: true)
        let sumber = FileManager.default.temporaryDirectory.appendingPathComponent("rapat_mitra.aac")
        try tulisNada(sumber)
        let m = Model(akar: akar)
        m.impor(sumber)
        XCTAssertEqual(m.daftar.map(\.judul), ["rapat mitra"])
        let berkas = await m.buatPaket(m.daftar[0])
        XCTAssertEqual(berkas?.pathExtension, "simak")
        m.impor(URL(fileURLWithPath: "/tmp/a.caf"))
        XCTAssertEqual(m.daftar.count, 1)
        XCTAssertNotNil(m.pesan)
        m.hapus(m.daftar[0].uid)
        XCTAssertTrue(m.daftar.isEmpty)
    }

    func testFolderRapatTidakIkutCadangan() throws {
        _ = Model(akar: akar)
        XCTAssertEqual(try akar.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup, true)
    }

    /// Tangkapan layar terang dan gelap, dilampirkan ke hasil tes supaya bisa diperiksa tanpa iPhone.
    func testGambarLayar() throws {
        let g = try Gudang(akar: akar), r = try g.buat(judul: "Rapat panitia contoh")
        try g.tambahMomen(r.uid, detik: 47, catatan: "Anggaran naik 10 persen")
        try g.tambahMomen(r.uid, detik: 80)
        try tulisNada(g.folder(r.uid).appendingPathComponent(Perekam.namaAudio))
        let m = Model(akar: akar)
        m.pesan = nil
        let layar: [(String, AnyView)] = [
            ("daftar", AnyView(DaftarView())), ("rekam", AnyView(RekamView(rapat: m.rapat(r.uid)!))),
            ("detail", AnyView(NavigationStack { DetailView(uid: r.uid) })),
        ]
        for gaya in [UIUserInterfaceStyle.light, .dark] {
            for (nama, isi) in layar {
                let w = UIWindow(frame: UIScreen.main.bounds)
                w.overrideUserInterfaceStyle = gaya
                w.rootViewController = UIHostingController(rootView: isi.environmentObject(m).environmentObject(m.perekam).tint(Warna.nila))
                w.makeKeyAndVisible()
                RunLoop.main.run(until: Date().addingTimeInterval(1))
                let gambar = UIGraphicsImageRenderer(bounds: w.bounds).image { _ in w.drawHierarchy(in: w.bounds, afterScreenUpdates: true) }
                let lampiran = XCTAttachment(image: gambar)
                lampiran.name = "\(nama)-\(gaya == .dark ? "gelap" : "terang")"
                lampiran.lifetime = .keepAlways
                add(lampiran)
            }
        }
    }
}
