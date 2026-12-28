// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "SimakInti",
    platforms: [.iOS(.v16), .macOS(.v13)],
    products: [.library(name: "SimakInti", targets: ["SimakInti"])],
    targets: [
        .target(name: "SimakInti"),
        .testTarget(name: "SimakIntiTests", dependencies: ["SimakInti"]),
    ]
)
