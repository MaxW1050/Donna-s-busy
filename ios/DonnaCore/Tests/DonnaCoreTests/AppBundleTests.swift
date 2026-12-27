import Foundation
import XCTest
@testable import DonnaCore

/// What the app's bundle declares to Apple. These files are read from the Xcode project beside the package.
final class AppBundleTests: XCTestCase {
    /// A file under ios/, four folders up from this one.
    private func file(_ path: String) throws -> Data {
        var ios = URL(fileURLWithPath: #filePath)
        for _ in 1...4 { ios.deleteLastPathComponent() }
        return try Data(contentsOf: ios.appending(path: path))
    }

    private func plist(_ path: String) throws -> [String: Any] {
        try XCTUnwrap(PropertyListSerialization.propertyList(from: file(path), format: nil) as? [String: Any])
    }

    func testTheAppBundlesTheNewsFreeBillsFileAndNoHeadlines() throws {
        let project = String(decoding: try file("DonnasBusy.xcodeproj/project.pbxproj"), as: UTF8.self)
        XCTAssertTrue(project.contains("path = ../data/app/bills.json;"))
        XCTAssertFalse(project.contains("path = ../data/bills.json;"))
        XCTAssertFalse(project.contains("buzz"))
    }

    func testThePrivacyManifestDeclaresNoTrackingAndNothingCollected() throws {
        let manifest = try plist("DonnasBusy/PrivacyInfo.xcprivacy")
        XCTAssertEqual(manifest.keys.sorted(), [
            "NSPrivacyAccessedAPITypes", "NSPrivacyCollectedDataTypes", "NSPrivacyTracking", "NSPrivacyTrackingDomains",
        ])
        XCTAssertEqual(manifest["NSPrivacyTracking"] as? Bool, false)
        for key in ["NSPrivacyAccessedAPITypes", "NSPrivacyCollectedDataTypes", "NSPrivacyTrackingDomains"] {
            XCTAssertEqual((manifest[key] as? [Any])?.count, 0, key)
        }
    }

    func testOnlySecureConnectionsAndExemptEncryption() throws {
        let info = try plist("Config/Info.plist")
        XCTAssertEqual(info["ITSAppUsesNonExemptEncryption"] as? Bool, false)
        XCTAssertNil(info["NSAppTransportSecurity"], "no exception to Apple's https-only rule")
    }
}
