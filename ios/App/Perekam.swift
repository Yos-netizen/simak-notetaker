import AVFoundation
import SimakInti

/// Merekam mikrofon ke AAC berformat ADTS. Tiap bingkainya berdiri sendiri, jadi rekaman yang terputus karena aplikasi
/// dihentikan masih bisa dibaca; berkas .m4a tidak, karena daftar isinya baru ditulis saat rekaman ditutup.
@MainActor
final class Perekam: NSObject, ObservableObject, AVAudioRecorderDelegate {
    enum Keadaan: Equatable { case diam, merekam, dijeda, terganggu }

    static let namaAudio = "audio.aac"
    nonisolated static let pengaturan: [String: Any] = [
        AVFormatIDKey: kAudioFormatMPEG4AAC, AVSampleRateKey: 16_000, AVNumberOfChannelsKey: 1, AVEncoderBitRateKey: 32_000,
    ]

    @Published private(set) var keadaan = Keadaan.diam
    @Published private(set) var detik = 0.0
    private(set) var uid: String?
    /// Dipanggil bila iOS menghentikan rekaman tanpa diminta, misalnya karena penyimpanan penuh.
    var saatTerhenti: (() -> Void)?

    private var alat: AVAudioRecorder?
    private var pewaktu: Timer?
    private var pengamat: [NSObjectProtocol] = []

    func mulai(uid: String, berkas: URL) throws {
        let sesi = AVAudioSession.sharedInstance()
        // Mode .default membiarkan iOS menguatkan suara jauh; .measurement mematikannya, .voiceChat disetel untuk satu orang dekat
        try sesi.setCategory(.record, mode: .default)
        try sesi.setActive(true)
        let baru = try AVAudioRecorder(url: berkas, settings: Self.pengaturan)
        baru.delegate = self
        guard baru.record() else { throw CocoaError(.fileWriteUnknown) }
        // Berkas yang sudah terbuka tetap bisa ditulis saat layar terkunci, dan bisa dibuka lagi sesudah buka kunci pertama
        try? FileManager.default.setAttributes([.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication], ofItemAtPath: berkas.path)
        alat = baru
        self.uid = uid
        detik = 0
        keadaan = .merekam
        amati()
        pewaktu = Timer.scheduledTimer(withTimeInterval: 0.25, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.perbaruiWaktu() }
        }
    }

    func jeda() {
        guard keadaan == .merekam else { return }
        alat?.pause()
        perbaruiWaktu()
        keadaan = .dijeda
    }

    func lanjut() {
        guard keadaan == .dijeda || keadaan == .terganggu else { return }
        try? AVAudioSession.sharedInstance().setActive(true)
        if alat?.record() == true { keadaan = .merekam }
    }

    /// Mengembalikan lama rekaman. `currentTime` menjadi nol sesudah stop, jadi dibaca lebih dulu.
    func berhenti() -> Double {
        let lama = alat?.currentTime ?? 0
        alat?.delegate = nil
        alat?.stop()
        alat = nil
        uid = nil
        pewaktu?.invalidate()
        pengamat.forEach(NotificationCenter.default.removeObserver)
        pengamat = []
        keadaan = .diam
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        return max(lama, detik)
    }

    private func perbaruiWaktu() {
        if let alat, alat.currentTime > 0 { detik = alat.currentTime }
    }

    private func amati() {
        let pusat = NotificationCenter.default
        pengamat = [
            pusat.addObserver(forName: AVAudioSession.interruptionNotification, object: nil, queue: .main) { [weak self] n in
                let jenis = (n.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt).flatMap(AVAudioSession.InterruptionType.init)
                let opsi = AVAudioSession.InterruptionOptions(rawValue: n.userInfo?[AVAudioSessionInterruptionOptionKey] as? UInt ?? 0)
                Task { @MainActor in self?.terganggu(jenis, bolehLanjut: opsi.contains(.shouldResume)) }
            },
            pusat.addObserver(forName: AVAudioSession.mediaServicesWereResetNotification, object: nil, queue: .main) { [weak self] _ in
                Task { @MainActor in self?.saatTerhenti?() }
            },
        ]
    }

    private func terganggu(_ jenis: AVAudioSession.InterruptionType?, bolehLanjut: Bool) {
        if jenis == .began, keadaan == .merekam {
            alat?.pause()
            keadaan = .terganggu
        } else if jenis == .ended, keadaan == .terganggu, bolehLanjut {
            lanjut()
        }
    }

    nonisolated func audioRecorderDidFinishRecording(_ recorder: AVAudioRecorder, successfully flag: Bool) {
        Task { @MainActor in self.saatTerhenti?() }
    }

    nonisolated func audioRecorderEncodeErrorDidOccur(_ recorder: AVAudioRecorder, error: Error?) {
        Task { @MainActor in self.saatTerhenti?() }
    }
}
