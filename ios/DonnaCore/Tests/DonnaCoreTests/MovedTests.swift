import XCTest
@testable import DonnaCore

/// "Recently moved" in three groups (movedRows() in js/app.js).
final class MovedTests: XCTestCase {
    private func bill(_ id: String, origin: String = "house") -> Bill {
        Bill(id: id, number: id.uppercased(), origin: origin, title: "\(id) Act", stage: "first")
    }

    private func rules(_ moved: [String: [String: MovedGroup]]?, bills: [Bill], others: [Bill] = []) -> Rules {
        Rules(snapshot: Snapshot(tracker: TrackerData(moved: moved, bills: bills)), others: others, now: .now)
    }

    func testBillsFileCarriesTheGroups() throws {
        let json = #"{"bills":[],"moved":{"senate":{"all":{"date":"2026-12-22","ids":["s1","hr2"]}}}}"#
        let tracker = try JSONDecoder().decode(TrackerData.self, from: Data(json.utf8))
        XCTAssertEqual(tracker.moved?["senate"]?["all"], MovedGroup(date: "2026-12-22", ids: ["s1", "hr2"]))
    }

    func testDataFromBeforeTheGroupsHasNone() throws {
        let tracker = try JSONDecoder().decode(TrackerData.self, from: Data(#"{"bills":[]}"#.utf8))
        XCTAssertNil(tracker.moved)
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

    func testBillsNotOnThePageComeFromTheFullList() throws {
        let group = MovedGroup(date: "2026-12-22", ids: ["hr1", "hr9"])
        let waiting = rules(["senate": ["all": group]], bills: [bill("hr1")])
        let before = try XCTUnwrap(waiting.movedSections(chamber: .all, shown: [:])?.first)
        XCTAssertEqual(before.cards.map(\.bill.id), ["hr1"])
        XCTAssertEqual(before.missing, ["hr9"])
        XCTAssertEqual(before.count, 2)
        XCTAssertEqual(waiting.untrackedMovedIDs, ["hr9"])

        let loaded = rules(["senate": ["all": group]], bills: [bill("hr1")], others: [bill("hr9")])
        let after = try XCTUnwrap(loaded.movedSections(chamber: .all, shown: [:])?.first)
        XCTAssertEqual(after.cards.map(\.bill.id), ["hr1", "hr9"])
        XCTAssertEqual(after.missing, [])
        XCTAssertEqual(loaded.bill(id: "hr9")?.title, "hr9 Act")
        XCTAssertEqual(loaded.bills(query: "hr9", chamber: .all, sort: .buzz), [], "search stays as before")
    }

    func testThePagesOwnCopyWinsOverOneReadFromTheFullList() {
        var old = bill("hr1")
        old.title = "Old Act"
        XCTAssertEqual(rules(nil, bills: [bill("hr1")], others: [old]).bill(id: "hr1")?.title, "hr1 Act")
    }

    // MARK: The full list and cards

    private let index = #"""
    {"congress":119,"fields":["type","number","title","actionDate","action","stage","veto"],"bills":[
    ["hr",1,"On The Page Act","2026-12-01","Passed House.","first"],
    ["hr",9,"Short Act","2026-12-22","Presented to President.","second"],
    ["s",3,"Full Act","2026-12-22","Passed Senate.","first"],
    ["hr",4,"Stale Act","2026-12-22","Passed Senate.","second"],
    ["sjres",5,"Vetoed Resolution","2026-12-22","Failed of passage over veto.","second","veto"]]}
    """#

    private let cards = #"""
    {"congress":119,"bills":[
    {"id":"s3","number":"S. 3","title":"Full Act","origin":"senate","stage":"first","updated":"2026-12-22","status":"Passed Senate.","summary":"All of it.","listed":[{"congress":119},["2026-12-22","Passed Senate."],null]},
    {"id":"hr4","number":"H.R. 4","title":"Stale Act","stage":"first","summary":"Old.","listed":[{"congress":119},["2026-12-01","Passed House."],null]}]}
    """#

    private func built(_ ids: Set<String>) throws -> [String: Bill] {
        let decoder = JSONDecoder()
        let list = try decoder.decode(BillList.self, from: Data(index.utf8))
        let set = try decoder.decode(CardSet.self, from: Data(cards.utf8))
        let bills = OtherBills.build(ids: ids, lists: [list], cards: [set])
        return Dictionary(uniqueKeysWithValues: bills.map { ($0.id, $0) })
    }

    func testABillWithNoCardIsDrawnFromTheList() throws {
        let bill = try XCTUnwrap(built(["hr9"])["hr9"])
        XCTAssertEqual(bill.number, "H.R. 9")
        XCTAssertEqual(bill.origin, "house")
        XCTAssertEqual(bill.status, "Presented to President.")
        XCTAssertEqual(bill.updated, "2026-12-22")
        XCTAssertEqual(bill.presented, true)
        XCTAssertEqual(bill.cleared, true)
        XCTAssertEqual(bill.congressUrl, "https://www.congress.gov/bill/119th-congress/house-bill/9")
    }

    func testAVetoBehindALaterActionIsKept() throws {
        let bill = try XCTUnwrap(built(["sjres5"])["sjres5"])
        XCTAssertEqual(bill.number, "S.J.Res. 5")
        XCTAssertEqual(bill.vetoed, true)
        XCTAssertEqual(bill.overridden, false)
    }

    func testACardIsUsedUnlessTheListHasANewerAction() throws {
        let bills = try built(["s3", "hr4"])
        XCTAssertEqual(bills["s3"]?.summary, "All of it.")
        XCTAssertEqual(bills["hr4"]?.summary, "")
        XCTAssertEqual(bills["hr4"]?.stage, "second")
    }

    func testOnlyTheBillsAskedForAreBuiltAndALaterCongressNamesItsOwn() throws {
        XCTAssertEqual(try built(["s3"]).keys.sorted(), ["s3"])
        let later = index.replacingOccurrences(of: #""congress":119"#, with: #""congress":120"#)
        let list = try JSONDecoder().decode(BillList.self, from: Data(later.utf8))
        let bill = try XCTUnwrap(OtherBills.build(ids: ["120-hr9"], lists: [list], cards: []).first)
        XCTAssertEqual(bill.id, "120-hr9")
        XCTAssertEqual(bill.congress, 120)
    }
}
