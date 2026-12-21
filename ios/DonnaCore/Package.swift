// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "DonnaCore",
    platforms: [.iOS("18.0"), .macOS("15.0")],
    products: [
        .library(name: "DonnaCore", targets: ["DonnaCore"]),
    ],
    targets: [
        .target(name: "DonnaCore"),
        .testTarget(
            name: "DonnaCoreTests",
            dependencies: ["DonnaCore"],
            resources: [.copy("Fixtures")]
        ),
    ]
)
