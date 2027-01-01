// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "KostcoreCore",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [.library(name: "KostcoreCore", targets: ["KostcoreCore"])],
    targets: [
        .target(name: "KostcoreCore"),
        .testTarget(name: "KostcoreCoreTests", dependencies: ["KostcoreCore"])
    ]
)
