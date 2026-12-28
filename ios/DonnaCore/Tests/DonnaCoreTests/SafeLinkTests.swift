import XCTest
@testable import DonnaCore

/// The app opens only secure web pages, so altered data cannot send someone anywhere else.
final class SafeLinkTests: XCTestCase {
    func testASecureWebPageIsALink() {
        let page = "https://www.congress.gov/bill/119th-congress/house-bill/1"
        XCTAssertEqual(SafeLink.url(page)?.absoluteString, page)
        XCTAssertNotNil(SafeLink.url("HTTPS://clerk.house.gov/Votes"))
    }

    func testEveryOtherAddressIsNot() {
        for text in [
            "http://www.congress.gov/", "javascript:alert(1)", "file:///etc/hosts", "tel:5551234", "itms-apps://app",
            "data:text/html,hi", "//www.congress.gov/", "www.congress.gov", "https:///path", "https://",
            "https://www.congress.gov@example.com/", "https://user:secret@example.com/", "",
        ] {
            XCTAssertNil(SafeLink.url(text), text)
        }
        XCTAssertNil(SafeLink.url(nil))
    }

    func testEveryLinkInTheBillFixturesOpens() throws {
        let tracker = try JSONDecoder().decode(TrackerData.self, from: Fixture.data("bills"))
        let links = tracker.bills.flatMap { [$0.congressUrl] + $0.events.map { $0.source?.url } }.compactMap { $0 }
        XCTAssertGreaterThan(links.count, 20)
        XCTAssertEqual(links.filter { SafeLink.url($0) == nil }, [])
    }

    func testThePublishedPagesAreSecureOnceSet() {
        for page in [AppAddresses.privacyPage, AppAddresses.supportPage].compactMap({ $0 }) {
            XCTAssertNotNil(SafeLink.url(page.absoluteString))
        }
        for address in [AppAddresses.data, AppAddresses.live] {
            XCTAssertNotNil(SafeLink.url(address.absoluteString))
        }
    }
}
