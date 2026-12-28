import XCTest
@testable import SimakInti

final class SimakIntiTests: XCTestCase {
    private var akar: URL!
    private var waktu = Date(timeIntervalSince1970: 1_797_129_000) // 13-12-2026 09.30 WIB

    override func setUpWithError() throws {
        akar = FileManager.default.temporaryDirectory.appendingPathComponent("simak-uji-\(UUID().uuidString)")
    }

    override func tearDown() { try? FileManager.default.removeItem(at: akar) }

    private func gudang() throws -> Gudang {
        try Gudang(akar: akar, zona: TimeZone(secondsFromGMT: 7 * 3600)!, sekarang: { self.waktu })
    }

    private func suara(_ g: Gudang, _ uid: String, _ isi: Data = Data(repeating: 7, count: 3_000_000)) throws {
        try isi.write(to: g.folder(uid).appendingPathComponent("audio.aac"))
    }

    func testRapatBaruPunyaJudulBawaanDanWaktuBerzona() throws {
        let g = try gudang(), r = try g.buat(judul: "  \n ")
        XCTAssertEqual(r.judul, "Rapat 13-12-2026 09.30")
        XCTAssertEqual(r.mulai, "2026-12-13T09:30:00+07:00")
        XCTAssertEqual(g.ambil(r.uid), r)
    }

    func testDaftarTerbaruDiAtasDanMelewatiFolderRusak() throws {
        let g = try gudang(), a = try g.buat(judul: "A")
        waktu += 60
        let b = try g.buat(judul: "B")
        let rusak = try g.buat(judul: "C")
        try Data("{setengah".utf8).write(to: g.folder(rusak.uid).appendingPathComponent("rapat.json"))
        XCTAssertEqual(g.daftar().map(\.uid), [b.uid, a.uid])
        XCTAssertTrue(FileManager.default.fileExists(atPath: try g.folder(rusak.uid).path))
    }

    func testCatatanDirapikanDiurutkanDanEmojiTidakTerbelah() throws {
        let g = try gudang(), r = try g.buat(judul: "Uji")
        try g.tambahMomen(r.uid, detik: 30, catatan: " Anggaran \n naik\u{0} 10% ")
        try g.tambahMomen(r.uid, detik: 5)
        try g.tambahMomen(r.uid, detik: 9, catatan: "   ")
        try g.tambahMomen(r.uid, detik: -1, catatan: String(repeating: "a", count: 499) + "👨‍👩‍👧zz")
        let m = g.ambil(r.uid)!.momen
        XCTAssertEqual(m.map(\.detik), [0, 5, 30])
        XCTAssertTrue(m[0].teks.hasSuffix("a👨‍👩‍👧"))
        XCTAssertEqual(m[2].teks, "Anggaran naik 10%")
    }

    func testUidYangMencobaKeluarFolderDitolak() throws {
        XCTAssertThrowsError(try gudang().folder("../../etc"))
    }

    func testCatatanSerentakTidakAdaYangHilang() throws {
        let g = try gudang(), r = try g.buat(judul: "Serentak")
        DispatchQueue.concurrentPerform(iterations: 100) { i in _ = try? g.tambahMomen(r.uid, detik: Double(i), catatan: "c\(i)") }
        XCTAssertEqual(g.ambil(r.uid)!.momen.count, 100)
    }

    func testRekamanTerputusDipulihkanDanYangBerisiCatatanDipertahankan() throws {
        let g = try gudang()
        let ada = try g.buat(judul: "Ada"), catatan = try g.buat(judul: "Catatan"), kosong = try g.buat(judul: "Kosong"), jalan = try g.buat(judul: "Jalan")
        try suara(g, ada.uid)
        try suara(g, jalan.uid)
        try g.tambahMomen(catatan.uid, detik: 3, catatan: "penting")
        XCTAssertEqual(g.pulihkan(kecuali: jalan.uid, namaAudio: "audio.aac") { _ in 42 }, [ada.uid])
        XCTAssertEqual(g.ambil(ada.uid)?.durasiDetik, 42)
        XCTAssertNotNil(g.ambil(catatan.uid))
        XCTAssertNil(g.ambil(kosong.uid))
        XCTAssertEqual(g.ambil(jalan.uid)?.selesai, false)
    }

    func testRapatJsonSamaDenganContohKontrak() throws {
        let contoh = URL(fileURLWithPath: #filePath).deletingLastPathComponent().appendingPathComponent("../../../../kontrak/contoh/rapat.json")
        var harap = try JSONSerialization.jsonObject(with: Data(contentsOf: contoh)) as! [String: Any]
        harap["perangkat"] = "iPhone"
        let r = Rapat(uid: "0b7e4a52-6c1d-4c7e-9f33-5b2e8a1d9c40", judul: "Rapat panitia contoh", mulai: "2026-12-13T09:30:00+07:00", durasiDetik: 125,
                      audio: "audio.ogg", momen: [Momen(detik: 12.5, jenis: .tanda), Momen(detik: 47, jenis: .catatan, teks: "Anggaran naik 10 persen")])
        let hasil = try JSONSerialization.jsonObject(with: PaketSimak.rapatJson(r)) as! NSDictionary
        XCTAssertEqual(hasil, harap as NSDictionary)
    }

    /// Menulis paket ke SIMAK_KELUAR bila diset, supaya `tests/periksa_paket_ios.py` membacanya dengan kode Simak Windows.
    func testTulisPaket() throws {
        let g = try gudang(), r = try g.buat(judul: "Rapat iPhone 📱")
        let luar = ProcessInfo.processInfo.environment
        if let sumber = luar["SIMAK_SUARA"] { try suara(g, r.uid, Data(contentsOf: URL(fileURLWithPath: sumber))) } else { try suara(g, r.uid) }
        try g.tambahMomen(r.uid, detik: 1, catatan: "Catatan uji")
        try g.ubah(r.uid) { $0.rahasia = true }
        let jadi = try g.selesaikan(r.uid, audio: "audio.aac", durasi: 2)
        XCTAssertEqual(PaketSimak.namaBerkas(jadi), "2026-12-13-rapat-iphone.simak")
        let tujuan = luar["SIMAK_KELUAR"].map { URL(fileURLWithPath: $0) } ?? akar.appendingPathComponent("x.simak")
        try PaketSimak.tulis(jadi, folder: g.folder(r.uid), ke: tujuan)
        XCTAssertEqual(try Data(contentsOf: tujuan).prefix(4), Data([0x50, 0x4B, 3, 4]))
    }

    func testPaketMenolakSuaraKosong() throws {
        let g = try gudang(), r = try g.buat(judul: "K")
        try suara(g, r.uid, Data())
        let jadi = try g.selesaikan(r.uid, audio: "audio.aac", durasi: 0)
        XCTAssertThrowsError(try PaketSimak.tulis(jadi, folder: g.folder(r.uid), ke: akar.appendingPathComponent("x.simak")))
    }

    func testAkhiranDanWaktu() {
        XCTAssertEqual(PaketSimak.akhiranSuara("a.OPUS"), "ogg")
        XCTAssertEqual(PaketSimak.akhiranSuara("Rekaman.m4a"), "m4a")
        XCTAssertNil(PaketSimak.akhiranSuara("a.caf"))
        XCTAssertEqual(Teks.jam(75), "01:15")
        XCTAssertEqual(Teks.jam(3725), "1:02:05")
        XCTAssertEqual(Teks.judulDariBerkas("rapat_mitra-21-10.m4a"), "rapat mitra 21 10")
        XCTAssertEqual(Teks.judulDariBerkas("_.m4a"), "Rekaman impor")
    }
}
