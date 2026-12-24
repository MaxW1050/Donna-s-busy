import XCTest
@testable import DonnaCore

final class ListQueryTests: XCTestCase {
    func testChamberAndSortTitlesMatchThePage() {
        XCTAssertEqual(Chamber.allCases.map(\.title), ["Both chambers", "House bills", "Senate bills"])
        XCTAssertEqual(BillSort.allCases.map(\.title), ["Media buzz", "Recently moved"])
    }

    func testIdentifiers() {
        XCTAssertEqual(Chamber.house.id, "house")
        XCTAssertEqual(BillSort.updated.id, "updated")
        XCTAssertEqual(Stage.law.id, 4)
        XCTAssertEqual(Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "T", stage: "law").id, "hr1")
    }
}
