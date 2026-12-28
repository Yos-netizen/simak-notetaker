import SimakInti
import SwiftUI

struct DaftarView: View {
    @EnvironmentObject private var model: Model
    @State private var cari = ""
    @State private var siapRekam = false
    @State private var pilihBerkas = false

    private var tampil: [Rapat] {
        let kata = cari.lowercased().split(separator: " ")
        return model.daftar.filter { r in
            let isi = ([r.judul] + r.momen.map(\.teks)).joined(separator: " ").lowercased()
            return kata.allSatisfy { isi.contains($0) }
        }
    }

    var body: some View {
        NavigationStack(path: $model.jalur) {
            List {
                if model.daftar.isEmpty {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Belum ada rapat").font(.title3.weight(.semibold))
                        Text("Rekaman tersimpan di perangkat ini sampai Anda membagikannya.").foregroundStyle(Warna.redup)
                    }
                    .padding(.vertical, 12)
                } else if tampil.isEmpty {
                    Text("Tidak ada rapat yang cocok.").foregroundStyle(Warna.redup)
                }
                ForEach(tampil) { r in
                    NavigationLink(value: r.uid) { BarisRapat(rapat: r) }
                }
            }
            .searchable(text: $cari, prompt: "Judul atau catatan")
            .scrollContentBackground(.hidden)
            .background(Warna.kertas)
            .navigationTitle("Rapat")
            .navigationDestination(for: String.self) { DetailView(uid: $0) }
            .safeAreaInset(edge: .bottom) {
                VStack(spacing: 8) {
                    Button("Rekam rapat") { siapRekam = true }.buttonStyle(GayaTombol(peran: .rekam))
                    Button("Impor rekaman") { pilihBerkas = true }.buttonStyle(GayaTombol(peran: .garis))
                }
                .padding(16)
                .background(Warna.kertas)
            }
        }
        .sheet(isPresented: $siapRekam) { SebelumRekamView() }
        .fullScreenCover(item: Binding(get: { model.merekam.flatMap(model.rapat) }, set: { _ in })) { RekamView(rapat: $0) }
        .fileImporter(isPresented: $pilihBerkas, allowedContentTypes: [.audio, .mpeg4Movie]) { hasil in
            if case .success(let berkas) = hasil { model.impor(berkas) }
        }
        .alert(model.pesan ?? "", isPresented: Binding(get: { model.pesan != nil }, set: { if !$0 { model.pesan = nil } })) {
            Button("Tutup", role: .cancel) {}
        }
    }
}

private struct BarisRapat: View {
    let rapat: Rapat

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(rapat.judul).font(.body.weight(.semibold))
            Text([tanggal(rapat.mulai), rapat.durasiDetik.map(Teks.jam)].compactMap { $0 }.joined(separator: " · "))
                .font(.subheadline).foregroundStyle(Warna.redup).monospacedDigit()
            if rapat.rahasia || !rapat.selesai {
                Text([rapat.rahasia ? "Rahasia" : nil, rapat.selesai ? nil : "Tanpa rekaman"].compactMap { $0 }.joined(separator: " · "))
                    .font(.footnote.weight(.medium)).foregroundStyle(Warna.aksenTeks)
            }
        }
        .padding(.vertical, 4)
    }
}

private struct SebelumRekamView: View {
    @EnvironmentObject private var model: Model
    @Environment(\.dismiss) private var tutup
    @State private var judul = ""
    @State private var jenis = JenisRapat.tatapMuka

    var body: some View {
        NavigationStack {
            Form {
                Section("Judul rapat") { TextField(model.gudang.judulBawaan(), text: $judul) }
                Section {
                    Picker("Jenis rapat", selection: $jenis) {
                        Text(JenisRapat.tatapMuka.nama).tag(JenisRapat.tatapMuka)
                        Text(JenisRapat.online.nama).tag(JenisRapat.online)
                    }
                } footer: {
                    Text("iPhone hanya merekam lewat mikrofon. Suara dari aplikasi Zoom atau panggilan di iPhone ini tidak ikut terekam.")
                }
                Section {
                    Button("Sudah, mulai rekam") {
                        tutup()
                        Task { await model.mulaiRekam(judul: judul, jenis: jenis) }
                    }
                    .buttonStyle(GayaTombol(peran: .rekam))
                    .listRowInsets(EdgeInsets())
                } header: {
                    Text("Sudahkah peserta diberi tahu bahwa rapat direkam?").textCase(nil)
                }
            }
            .scrollContentBackground(.hidden)
            .background(Warna.kertas)
            .navigationTitle("Sebelum merekam")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Batal") { tutup() } } }
        }
    }
}
