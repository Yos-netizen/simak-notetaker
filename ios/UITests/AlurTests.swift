import XCTest

/// Menekan setiap tombol utama di simulator, dari daftar kosong sampai rapat dihapus lagi.
final class AlurTests: XCTestCase {
    private let app = XCUIApplication()

    override func setUp() { continueAfterFailure = false }

    private func potret(_ nama: String) {
        let lampiran = XCTAttachment(screenshot: app.screenshot())
        lampiran.name = nama
        lampiran.lifetime = .keepAlways
        add(lampiran)
    }

    private func tunggu(_ el: XCUIElement, _ detik: Double = 10, baris: UInt = #line) {
        XCTAssertTrue(el.waitForExistence(timeout: detik), "tidak muncul: \(el)", line: baris)
    }

    private func gulirKe(_ el: XCUIElement) {
        for _ in 0..<5 where !(el.exists && el.isHittable) { app.swipeUp() }
    }

    func testRekamCatatBagikanHapus() throws {
        XCUIDevice.shared.appearance = .light
        app.launch()
        tunggu(app.staticTexts["Belum ada rapat"])
        potret("1-kosong")

        app.buttons["Impor rekaman"].tap()
        let batalImpor = app.buttons.matching(NSPredicate(format: "label IN {'Cancel', 'Batal'}")).firstMatch
        if batalImpor.waitForExistence(timeout: 10) { batalImpor.tap() } else { app.swipeDown(velocity: .fast) }

        app.buttons["Rekam rapat"].tap()
        tunggu(app.buttons["Batal"])
        app.buttons["Batal"].tap()
        app.buttons["Rekam rapat"].tap()
        tunggu(app.textFields.firstMatch)
        app.textFields.firstMatch.tap()
        app.textFields.firstMatch.typeText("Rapat panitia contoh")
        potret("2-sebelum-rekam")
        app.buttons["Sudah, mulai rekam"].tap()
        let izin = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons.matching(NSPredicate(format: "label IN {'Allow', 'OK', 'Izinkan'}")).firstMatch
        if izin.waitForExistence(timeout: 10) { izin.tap() }

        let stop = app.buttons["Stop dan simpan"]
        guard stop.waitForExistence(timeout: 15) else {
            tunggu(app.buttons["Tutup"])
            print("CATATAN: simulator ini tanpa mikrofon, alur rekam dilewati")
            throw XCTSkip("simulator tanpa mikrofon")
        }
        let catatan = app.descendants(matching: .any).matching(NSPredicate(format: "placeholderValue == 'Ketik catatan'")).firstMatch
        tunggu(catatan)
        catatan.tap()
        catatan.typeText("Anggaran naik 10 persen")
        app.buttons["Simpan"].tap()
        tunggu(app.staticTexts["Anggaran naik 10 persen"])
        app.buttons["Tandai momen penting"].tap()
        tunggu(app.staticTexts["Ditandai penting"])
        app.buttons["Jeda"].tap()
        tunggu(app.buttons["Lanjutkan"])
        app.buttons["Lanjutkan"].tap()
        tunggu(app.buttons["Jeda"])
        potret("3-rekam")
        XCUIDevice.shared.press(.home)
        sleep(3)
        app.activate()
        tunggu(app.buttons["Jeda"])
        stop.tap()

        tunggu(app.buttons["Putar rekaman"])
        app.buttons["Putar rekaman"].tap()
        tunggu(app.buttons["Berhenti memutar"])
        app.buttons["Berhenti memutar"].tap()
        let rahasia = app.switches["Rahasia"].firstMatch
        gulirKe(rahasia)
        potret("4-detail")
        let tuas = rahasia.switches.firstMatch
        (tuas.exists ? tuas : rahasia).tap()
        XCTAssertEqual(rahasia.value as? String, "1")

        let bagikan = app.buttons["Bagikan ke Simak Windows"]
        gulirKe(bagikan)
        bagikan.tap()
        tunggu(app.staticTexts["Bagikan rapat Rahasia?"])
        potret("5-konfirmasi-rahasia")
        app.buttons["Lanjut bagikan"].tap()
        let lembar = app.otherElements["ActivityListView"]
        tunggu(lembar, 20)
        potret("6-bagikan")
        let tutup = app.buttons["header.closeButton"]
        if tutup.exists && tutup.isHittable { tutup.tap() } else { app.coordinate(withNormalizedOffset: CGVector(dx: 0.905, dy: 0.126)).tap() }
        XCTAssertTrue(lembar.waitForNonExistence(timeout: 10), "lembar bagikan tidak tertutup")

        let hapus = app.buttons["Hapus rapat"]
        gulirKe(hapus)
        hapus.tap()
        tunggu(app.buttons["Hapus rekaman dan catatan"])
        potret("7-hapus")
        app.buttons["Hapus rekaman dan catatan"].tap()
        tunggu(app.staticTexts["Belum ada rapat"])
    }

    /// Dijalankan sesudah tes utama (urut abjad), jadi izin mikrofon sudah diberikan.
    func testTampilanGelap() throws {
        XCUIDevice.shared.appearance = .dark
        defer { XCUIDevice.shared.appearance = .light }
        app.launch()
        app.buttons["Rekam rapat"].tap()
        tunggu(app.buttons["Sudah, mulai rekam"])
        potret("8-gelap-sebelum-rekam")
        app.buttons["Sudah, mulai rekam"].tap()
        guard app.buttons["Stop dan simpan"].waitForExistence(timeout: 15) else { throw XCTSkip("simulator tanpa mikrofon") }
        app.buttons["Tandai momen penting"].tap()
        tunggu(app.staticTexts["Ditandai penting"])
        potret("9-gelap-rekam")

        // Aplikasi dimatikan paksa di tengah rekaman; saat dibuka lagi rekamannya harus kembali
        sleep(3)
        app.terminate()
        app.launch()
        tunggu(app.alerts.staticTexts["1 rekaman yang terputus sudah dipulihkan."])
        app.buttons["Tutup"].tap()
        app.staticTexts["Tanpa rekaman"].exists ? XCTFail("suara hilang") : ()
        app.cells.firstMatch.tap()
        tunggu(app.buttons["Putar rekaman"])
        potret("9-gelap-detail-pulih")
        app.buttons["Putar rekaman"].tap()
        tunggu(app.buttons["Berhenti memutar"])
    }
}
