import SwiftUI

@main
struct SimakApp: App {
    @StateObject private var model = Model()

    var body: some Scene {
        WindowGroup {
            DaftarView()
                .environmentObject(model)
                .environmentObject(model.perekam)
                .tint(Warna.nila)
        }
    }
}

extension Color {
    init(terang: UInt32, gelap: UInt32) {
        self.init(uiColor: UIColor { sifat in
            let w = sifat.userInterfaceStyle == .dark ? gelap : terang
            return UIColor(red: CGFloat(w >> 16 & 255) / 255, green: CGFloat(w >> 8 & 255) / 255, blue: CGFloat(w & 255) / 255, alpha: 1)
        })
    }
}

struct GayaTombol: ButtonStyle {
    enum Peran { case utama, garis, rekam }
    let peran: Peran
    @Environment(\.isEnabled) private var aktif

    func makeBody(configuration: Configuration) -> some View {
        let latar = [Peran.utama: Warna.nila, .garis: Warna.kartu, .rekam: Warna.rekam][peran]!
        let tulisan = [Peran.utama: Warna.onNila, .garis: Warna.tinta, .rekam: Warna.onRekam][peran]!
        configuration.label
            .font(.body.weight(.semibold))
            .foregroundStyle(tulisan)
            .frame(maxWidth: .infinity, minHeight: 48)
            .background(latar, in: RoundedRectangle(cornerRadius: Sudut.tombol))
            .overlay { if peran == .garis { RoundedRectangle(cornerRadius: Sudut.tombol).stroke(Warna.garisIsian) } }
            .opacity(!aktif ? 0.45 : configuration.isPressed ? 0.8 : 1)
    }
}

func tanggal(_ mulai: String) -> String {
    guard let t = ISO8601DateFormatter().date(from: mulai) else { return mulai }
    let f = DateFormatter()
    f.locale = Locale(identifier: "id_ID")
    f.dateFormat = "d MMM yyyy, HH.mm"
    return f.string(from: t)
}
