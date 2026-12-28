import AVFoundation
import SimakInti
import SwiftUI

struct DetailView: View {
    let uid: String
    @EnvironmentObject private var model: Model
    @Environment(\.scenePhase) private var fase
    @State private var judul = ""
    @State private var paket: Paket?
    @State private var menyiapkan = false
    @State private var tanyaHapus = false
    @State private var tanyaRahasia = false
    @State private var pemutar: AVAudioPlayer?

    struct Paket: Identifiable {
        let id = UUID()
        let berkas: URL
    }

    var body: some View {
        if let r = model.rapat(uid) {
            Form {
                Section("Judul") {
                    TextField("Judul", text: $judul).onSubmit { model.ubah { try model.gudang.ubahJudul(uid, judul) } }
                }
                Section {
                    LabeledContent("Waktu", value: tanggal(r.mulai))
                    if let d = r.durasiDetik { LabeledContent("Durasi", value: Teks.jam(d)) }
                    Picker("Jenis rapat", selection: Binding(get: { r.jenis }, set: { j in model.ubah { try model.gudang.ubah(uid) { $0.jenis = j } } })) {
                        ForEach(JenisRapat.allCases, id: \.self) { Text($0.nama) }
                    }
                    if r.audio != nil { Button(pemutar == nil ? "Putar rekaman" : "Berhenti memutar") { putar(r) } }
                }
                Section {
                    Toggle("Rahasia", isOn: Binding(get: { r.rahasia }, set: { v in model.ubah { try model.gudang.ubah(uid) { $0.rahasia = v } } }))
                } footer: {
                    Text("Tanda ini ikut ke Simak Windows. Di sana rapat Rahasia hanya diproses di laptop.")
                }
                Section("Catatan dan tanda") {
                    if r.momen.isEmpty { Text("Tidak ada catatan di rapat ini.").foregroundStyle(Warna.redup) }
                    ForEach(Array(r.momen.enumerated()), id: \.offset) { BarisMomen(momen: $0.element) }
                }
                Section {
                    Button(menyiapkan ? "Menyiapkan paket" : "Bagikan ke Simak Windows") { r.rahasia ? tanyaRahasia = true : bagikan(r) }
                        .buttonStyle(GayaTombol(peran: .utama))
                        .listRowInsets(EdgeInsets())
                        .disabled(r.audio == nil || menyiapkan)
                } footer: {
                    Text("Paket berisi rekaman dan catatan. Di Simak Windows, buka lewat Impor rekaman.")
                }
                Section { Button("Hapus rapat", role: .destructive) { tanyaHapus = true } }
            }
            .scrollContentBackground(.hidden)
            .background(Warna.kertas)
            .navigationTitle(r.judul)
            .navigationBarTitleDisplayMode(.inline)
            .onAppear { judul = r.judul }
            .onDisappear {
                pemutar?.stop()
                if judul != r.judul, model.rapat(uid) != nil { model.ubah { try model.gudang.ubahJudul(uid, judul) } }
            }
            // iOS memotret layar untuk daftar aplikasi; isi rapat Rahasia ditutup lebih dulu
            .overlay { if r.rahasia && fase != .active { Warna.kertas.ignoresSafeArea() } }
            .sheet(item: $paket) { LembarBagikan(berkas: $0.berkas) }
            .confirmationDialog("Hapus rapat ini?", isPresented: $tanyaHapus, titleVisibility: .visible) {
                Button("Hapus rekaman dan catatan", role: .destructive) { model.hapus(uid) }
            } message: {
                Text("Rekaman dan catatannya dihapus dari perangkat ini dan tidak bisa dikembalikan. Paket yang sudah dibagikan tidak ikut terhapus.")
            }
            .confirmationDialog("Bagikan rapat Rahasia?", isPresented: $tanyaRahasia, titleVisibility: .visible) {
                Button("Lanjut bagikan") { bagikan(r) }
            } message: {
                Text("Paket ini tidak terenkripsi. Pilih tujuan yang Anda percaya, misalnya AirDrop atau kabel.")
            }
        } else {
            Text("Rapat ini sudah tidak ada.").foregroundStyle(Warna.redup)
        }
    }

    private func bagikan(_ r: Rapat) {
        menyiapkan = true
        Task {
            if let berkas = await model.buatPaket(r) { paket = Paket(berkas: berkas) }
            menyiapkan = false
        }
    }

    private func putar(_ r: Rapat) {
        if let pemutar {
            pemutar.stop()
            self.pemutar = nil
            return
        }
        guard let audio = r.audio, let berkas = try? model.gudang.folder(uid).appendingPathComponent(audio) else { return }
        try? AVAudioSession.sharedInstance().setCategory(.playback)
        guard let baru = try? AVAudioPlayer(contentsOf: berkas), baru.play() else {
            model.pesan = "Rekaman ini tidak bisa diputar di iPhone. Simak Windows mungkin tetap bisa membukanya."
            return
        }
        pemutar = baru
    }
}

private struct LembarBagikan: UIViewControllerRepresentable {
    let berkas: URL
    func makeUIViewController(context: Context) -> UIActivityViewController { UIActivityViewController(activityItems: [berkas], applicationActivities: nil) }
    func updateUIViewController(_ vc: UIActivityViewController, context: Context) {}
}
