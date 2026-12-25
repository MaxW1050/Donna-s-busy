import XCTest
@testable import DonnaCore

final class ListQueryTests: XCTestCase {
    func testChamberAndSortTitlesMatchThePage() {
        XCTAssertEqual(Chamber.allCases.map(\.title), ["Both chambers", "House bills", "Senate bills"])
        XCTAssertEqual(BillSort.allCases.map(\.title), ["Media buzz", "Recently moved"])
    }

    func testSearchKnowsABillByTheNamesPeopleUse() {
        let bills = [
            Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "Common Cents Act", stage: "law"),
            Bill(id: "hr2", number: "H.R. 2", origin: "house", title: "Lower Costs under the Affordable Care Act", stage: "law"),
            Bill(id: "hr3", number: "H.R. 3", origin: "house", title: "Women and Health Savings Act", stage: "law"),
        ]
        let names = NamesData(bills: ["hr1": NamesData.Entry(names: ["penny act"])])
        let rules = Rules(snapshot: Snapshot(tracker: TrackerData(bills: bills), names: names,
                                             commonNames: ["obamacare": "affordable care act"]), now: .now)
        func found(_ query: String) -> [String] { rules.bills(query: query, chamber: .all, sort: .buzz).map(\.id) }
        XCTAssertEqual(found("penny act"), ["hr1"])
        XCTAssertEqual(found("Obamacare"), ["hr2"])
        XCTAssertEqual(found("women's health"), [])
    }

    func testSearchLooksInTheOfficialLongTitle() {
        let bills = [
            Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "Other Act",
                 longTitle: "To protect coastal lighthouses.", stage: "law"),
            Bill(id: "hr2", number: "H.R. 2", origin: "house", title: "Coastal Lighthouses Act", stage: "introduced"),
        ]
        let rules = Rules(snapshot: Snapshot(tracker: TrackerData(bills: bills)), now: .now)
        func found(_ query: String) -> [String] { rules.bills(query: query, chamber: .all, sort: .buzz).map(\.id) }
        XCTAssertEqual(found("coastal lighthouses"), ["hr2", "hr1"])
        XCTAssertEqual(found("lighthouses protect"), ["hr1"])
    }

    func testABillThatHasBeenSignedIsNotTheSameAsBefore() {
        let before = Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "T", stage: "second")
        var after = before
        after.signed = true
        XCTAssertNotEqual(before, after)
    }

    func testIdentifiers() {
        XCTAssertEqual(Chamber.house.id, "house")
        XCTAssertEqual(BillSort.updated.id, "updated")
        XCTAssertEqual(Stage.law.id, 4)
        XCTAssertEqual(Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "T", stage: "law").id, "hr1")
    }
}
