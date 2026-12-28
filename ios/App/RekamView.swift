import SimakInti
import SwiftUI

struct RekamView: View {
    let rapat: Rapat
    @EnvironmentObject private var model: Model
    @EnvironmentObject private var perekam: Perekam
    @State private var catatan = ""

    private var status: String {
        switch perekam.keadaan {
        case .merekam: return "Merekam"
        case .dijeda: return "Dijeda"
        case .terganggu: return "Terhenti karena panggilan atau aplikasi lain"
        case .diam: return "Menyimpan"
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text(rapat.judul).font(.title2.weight(.semibold)).lineLimit(2)
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                Text(Teks.jam(perekam.detik)).font(.system(size: 56, weight: .medium, design: .monospaced)).minimumScaleFactor(0.6).lineLimit(1)
                Text(status).foregroundStyle(perekam.keadaan == .merekam ? Warna.merahTua : Warna.redup)
            }
            .accessibilityElement(children: .combine)
            HStack(spacing: 12) {
                Button(perekam.keadaan == .merekam ? "Jeda" : "Lanjutkan") { perekam.keadaan == .merekam ? perekam.jeda() : perekam.lanjut() }
                    .buttonStyle(GayaTombol(peran: .garis))
                Button("Stop dan simpan") { model.selesaiRekam() }.buttonStyle(GayaTombol(peran: .rekam))
            }
            Divider()
            HStack(alignment: .bottom, spacing: 12) {
                TextField("Ketik catatan", text: $catatan, axis: .vertical).lineLimit(1...4).textFieldStyle(.roundedBorder)
                Button("Simpan") {
                    model.ubah { try model.gudang.tambahMomen(rapat.uid, detik: perekam.detik, catatan: catatan) }
                    catatan = ""
                }
                .frame(minHeight: 44)
                .disabled(catatan.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            }
            Button("Tandai momen penting") { model.ubah { try model.gudang.tambahMomen(rapat.uid, detik: perekam.detik) } }
                .buttonStyle(GayaTombol(peran: .garis))
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 12) {
                    ForEach(Array((model.rapat(rapat.uid)?.momen ?? []).enumerated().reversed()), id: \.offset) { BarisMomen(momen: $0.element) }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .scrollDismissesKeyboard(.immediately)
        }
        .padding(16)
        .background(Warna.kertas.ignoresSafeArea())
    }
}

struct BarisMomen: View {
    let momen: Momen

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(Teks.jam(momen.detik)).font(.subheadline.monospaced()).foregroundStyle(Warna.aksenTeks)
            Text(momen.jenis == .tanda ? "Ditandai penting" : momen.teks)
        }
    }
}
