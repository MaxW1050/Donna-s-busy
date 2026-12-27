import XCTest
@testable import DonnaCore

/// "Recently moved" in three groups (movedRows() in js/app.js).
final class MovedTests: XCTestCase {
    private func bill(_ id: String, origin: String = "house") -> Bill {
        Bill(id: id, number: id.uppercased(), origin: origin, title: "\(id) Act", stage: "first")
    }

    private func rules(_ moved: [String: [String: MovedGroup]]?, bills: [Bill], others: [Bill] = []) -> Rules {
        Rules(snapshot: Snapshot(tracker: TrackerData(moved: moved, movedCards: others, bills: bills)), now: .now)
    }

    func testABillAlreadyAboveTheGroupsGetsItsOwnKey() throws {
        let moved = ["senate": ["all": MovedGroup(date: "2026-12-22", ids: ["hr1", "hr2"])]]
        let sections = try XCTUnwrap(rules(moved, bills: [bill("hr1"), bill("hr2")])
            .movedSections(chamber: .all, shown: [:], alreadyShown: ["hr1"]))
        XCTAssertEqual(sections[0].cards.map(\.key), ["hr1~senate", "hr2"])
    }

    func testAGroupIsReorderedByTheAppsCounts() throws {
        let moved = ["senate": ["all": MovedGroup(date: "2026-12-22", ids: ["hr1", "hr2", "hr3"])]]
        var law = bill("hr3")
        law.stage = "law"
        let snapshot = Snapshot(tracker: TrackerData(moved: moved, bills: [bill("hr1"), bill("hr2"), law]),
                                buzz: BuzzData(counts: ["hr2": 3]))
        let sections = try XCTUnwrap(Rules(snapshot: snapshot, now: .now)
            .movedSections(chamber: .all, shown: [:], byCounts: true))
        XCTAssertEqual(sections[0].cards.map(\.bill.id), ["hr2", "hr3", "hr1"])  // most counted, then furthest along
    }

    func testBillsFileCarriesTheGroups() throws {
        let json = #"{"bills":[],"moved":{"senate":{"all":{"date":"2026-12-22","ids":["s1","hr2"]}}}}"#
        let tracker = try JSONDecoder().decode(TrackerData.self, from: Data(json.utf8))
        XCTAssertEqual(tracker.moved?["senate"]?["all"], MovedGroup(date: "2026-12-22", ids: ["s1", "hr2"]))
    }

    func testDataFromBeforeTheGroupsHasNone() throws {
        let tracker = try JSONDecoder().decode(TrackerData.self, from: Data(#"{"bills":[]}"#.utf8))
        XCTAssertNil(tracker.moved)
        XCTAssertNil(tracker.movedCards)
        XCTAssertNil(rules(nil, bills: []).movedSections(chamber: .all, shown: [:]))
    }

    func testGroupsComeSenateHousePresidentInTheirOwnOrder() throws {
        let moved = [
            "president": ["all": MovedGroup(date: "2026-12-20", ids: ["hr1"])],
            "house": ["all": MovedGroup(date: "2026-12-21", ids: ["hr2", "hr1"])],
            "senate": ["all": MovedGroup(date: "2026-12-22", ids: ["hr1"])],
        ]
        let sections = try XCTUnwrap(rules(moved, bills: [bill("hr1"), bill("hr2")]).movedSections(chamber: .all, shown: [:]))
        XCTAssertEqual(sections.map(\.actor), [.senate, .house, .president])
        XCTAssertEqual(sections.map(\.actor.title), ["Senate", "House", "President"])
        XCTAssertEqual(sections.map(\.date), ["2026-12-22", "2026-12-21", "2026-12-20"])
        XCTAssertEqual(sections.map(\.count), [1, 2, 1])
        XCTAssertEqual(sections[1].cards.map(\.bill.id), ["hr2", "hr1"])
        XCTAssertEqual(sections.map(\.party), [.r, .r, .r])
    }

    func testABillInTwoGroupsHasItsOwnKeyInEach() throws {
        let moved = [
            "senate": ["all": MovedGroup(date: "2026-12-22", ids: ["hr1"])],
            "president": ["all": MovedGroup(date: "2026-12-22", ids: ["hr1"])],
        ]
        let sections = try XCTUnwrap(rules(moved, bills: [bill("hr1")]).movedSections(chamber: .all, shown: [:]))
        XCTAssertEqual(sections.flatMap(\.cards).map(\.key), ["hr1", "hr1~president"])
    }

    func testTheChamberFilterPicksItsOwnGroupsAndSkipsMissingOnes() throws {
        let moved = [
            "senate": ["all": MovedGroup(date: "2026-12-22", ids: ["hr1"])],
            "house": ["house": MovedGroup(date: "2026-12-19", ids: ["hr1"])],
        ]
        let found = rules(moved, bills: [bill("hr1")])
        XCTAssertEqual(found.movedSections(chamber: .house, shown: [:])?.map(\.actor), [.house])
        XCTAssertEqual(found.movedSections(chamber: .house, shown: [:])?.first?.date, "2026-12-19")
        XCTAssertEqual(found.movedSections(chamber: .senate, shown: [:]), [])
    }

    func testEachGroupShowsFiveUntilAskedForMore() throws {
        let bills = (1...40).map { bill("hr\($0)") }
        let group = MovedGroup(date: "2026-12-22", ids: bills.map(\.id))
        let found = rules(["senate": ["all": group], "house": ["all": group]], bills: bills)
        let first = try XCTUnwrap(found.movedSections(chamber: .all, shown: [:]))
        XCTAssertEqual(first.map(\.cards.count), [5, 5])
        XCTAssertEqual(first.map(\.hasMore), [true, true])
        let more = try XCTUnwrap(found.movedSections(chamber: .all, shown: [.senate: Rules.movedShown + Rules.movedStep]))
        XCTAssertEqual(more.map(\.cards.count), [30, 5])
        let all = try XCTUnwrap(found.movedSections(chamber: .all, shown: [.senate: 55]))
        XCTAssertFalse(all[0].hasMore)
    }

    func testBillsNotOnThePageComeWithTheData() throws {
        let json = #"""
        {"bills":[],"moved":{"senate":{"all":{"date":"2026-12-22","ids":["s9"]}}},
         "movedCards":[{"id":"s9","number":"S. 9","title":"Extra Act","origin":"senate","stage":"first"}]}
        """#
        let tracker = try JSONDecoder().decode(TrackerData.self, from: Data(json.utf8))
        let found = Rules(snapshot: Snapshot(tracker: tracker), now: .now)
        XCTAssertEqual(found.movedSections(chamber: .all, shown: [:])?.first?.cards.map(\.bill.title), ["Extra Act"])
        XCTAssertEqual(found.bill(id: "s9")?.title, "Extra Act")
        XCTAssertEqual(found.bills(query: "s9", chamber: .all, sort: .buzz), [], "search stays as before")
    }

    func testThePagesOwnCopyWinsOverOneReadFromTheFullList() {
        var old = bill("hr1")
        old.title = "Old Act"
        XCTAssertEqual(rules(nil, bills: [bill("hr1")], others: [old]).bill(id: "hr1")?.title, "hr1 Act")
    }
}
