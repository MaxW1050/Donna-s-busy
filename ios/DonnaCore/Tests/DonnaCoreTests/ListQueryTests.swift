import XCTest
@testable import DonnaCore

final class ListQueryTests: XCTestCase {
    func testChamberAndSortTitlesMatchThePage() {
        XCTAssertEqual(Chamber.allCases.map(\.title), ["Both chambers", "House bills", "Senate bills"])
        XCTAssertEqual(SortOrder.allCases.map(\.title), ["Media buzz", "Most progress first", "Least progress first", "Recent"])
    }

    func testIdentifiers() {
        XCTAssertEqual(Chamber.house.id, "house")
        XCTAssertEqual(SortOrder.progressAsc.id, "progress-asc")
        XCTAssertEqual(Stage.law.id, 4)
        XCTAssertEqual(Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "T", stage: "law").id, "hr1")
    }
}
