import Foundation
import XCTest
@testable import DonnaCore

enum Fixture {
    /// A fixture file; `folder` is a subfolder of Fixtures ("edge" holds the rarer states).
    static func data(_ name: String, folder: String? = nil) throws -> Data {
        let directory = folder.map { "Fixtures/" + $0 } ?? "Fixtures"
        let url = try XCTUnwrap(Bundle.module.url(forResource: name, withExtension: "json", subdirectory: directory))
        return try Data(contentsOf: url)
    }
}

final class DecodingTests: XCTestCase {
    private let decoder = JSONDecoder()

    func testBillsFixtureDecodes() throws {
        let tracker = try decoder.decode(TrackerData.self, from: Fixture.data("bills"))
        XCTAssertFalse(tracker.bills.isEmpty)
        XCTAssertEqual(tracker.source, "Congress.gov API")
        XCTAssertNotNil(tracker.generatedAt)
        let law = try XCTUnwrap(tracker.bills.first { $0.id == "hr2347" })
        XCTAssertEqual(law.number, "H.R. 2347")
        XCTAssertEqual(law.stage, "law")
        XCTAssertEqual(law.tips["law"], "President signed the bill. It became Public Law 119-155, Dec 3, 2026.")
        XCTAssertEqual(law.events.first?.source?.label, "Congress.gov")
    }

    func testEveryFixtureBillAndTwinDecodes() throws {
        let tracker = try decoder.decode(TrackerData.self, from: Fixture.data("bills"))
        let raw = try XCTUnwrap(JSONSerialization.jsonObject(with: Fixture.data("bills")) as? [String: Any])
        let rawBills = try XCTUnwrap(raw["bills"] as? [[String: Any]])
        XCTAssertEqual(tracker.bills.count, rawBills.count)
        let rawTwins = rawBills.count { $0["twin"] != nil }
        XCTAssertEqual(tracker.bills.count { $0.twin != nil }, rawTwins)
        XCTAssertGreaterThan(rawTwins, 0)
    }

    func testLiveFixtureDecodes() throws {
        let live = try decoder.decode(LiveData.self, from: Fixture.data("live"))
        let note = try XCTUnwrap(live.bills["hr11270"])
        XCTAssertEqual(note.chamber, "Senate")
        XCTAssertEqual(note.note, "Senate passed 88-9, Dec 18")
        XCTAssertEqual(note.at, "2026-12-18T00:00")
        XCTAssertEqual(live.senateNext, "2026-12-21T10:00:00-05:00")
        XCTAssertEqual(live.houseNext, "")
        XCTAssertNotNil(live.checkedAt)
    }

    func testBuzzFixtureDecodes() throws {
        let buzz = try decoder.decode(BuzzData.self, from: Fixture.data("buzz"))
        XCTAssertEqual(buzz.counts["hr185"], 37)
        XCTAssertEqual(buzz.window, "7d")
        XCTAssertNotNil(buzz.checkedAt)
    }

    func testTwinDecodesAsBill() throws {
        let tracker = try decoder.decode(TrackerData.self, from: Fixture.data("bills"))
        let bill = try XCTUnwrap(tracker.bills.first { $0.twin != nil })
        let twin = try XCTUnwrap(bill.twin)
        XCTAssertFalse(twin.id.isEmpty)
        XCTAssertFalse(twin.number.isEmpty)
        XCTAssertNotNil(twin.how)
        XCTAssertTrue(twin.events.isEmpty)
        XCTAssertNil(twin.summary)
        XCTAssertNil(twin.twin)
    }

    func testUnknownKeysAreIgnored() throws {
        let json = """
        {"generatedAt":"x","newField":{"a":1},"bills":[
          {"id":"hr1","number":"H.R. 1","origin":"house","title":"T","stage":"introduced","brandNew":[1,2],
           "events":[{"date":"2026-01-01","text":"Hi","extra":true,"source":{"label":"L","url":"u","more":1}}]}]}
        """
        let tracker = try decoder.decode(TrackerData.self, from: Data(json.utf8))
        XCTAssertEqual(tracker.bills.count, 1)
        XCTAssertEqual(tracker.bills[0].events.count, 1)
        let live = try decoder.decode(LiveData.self, from: Data(#"{"bills":{"a":{"note":"n","zzz":1}},"zzz":2}"#.utf8))
        XCTAssertEqual(live.bills["a"]?.note, "n")
        let buzz = try decoder.decode(BuzzData.self, from: Data(#"{"counts":{"a":1},"zzz":2}"#.utf8))
        XCTAssertEqual(buzz.counts["a"], 1)
    }

    func testMissingOptionalKeysDecode() throws {
        let json = #"{"bills":[{"id":"s1","number":"S. 1","origin":"senate","title":"T","stage":"law"}]}"#
        let tracker = try decoder.decode(TrackerData.self, from: Data(json.utf8))
        let bill = tracker.bills[0]
        XCTAssertNil(tracker.generatedAt)
        XCTAssertNil(tracker.source)
        XCTAssertEqual(bill.events, [])
        XCTAssertEqual(bill.tips, [:])
        XCTAssertNil(bill.summary)
        XCTAssertNil(bill.next)
        XCTAssertNil(bill.status)
        XCTAssertNil(bill.congress)
        XCTAssertNil(bill.cleared)
        XCTAssertNil(bill.presented)
        XCTAssertNil(bill.vetoed)
        XCTAssertNil(bill.vetoFinal)
        XCTAssertNil(bill.rejected)
        XCTAssertNil(bill.twin)
        let live = try decoder.decode(LiveData.self, from: Data("{}".utf8))
        XCTAssertEqual(live.bills, [:])
        XCTAssertNil(live.checkedAt)
        let buzz = try decoder.decode(BuzzData.self, from: Data("{}".utf8))
        XCTAssertEqual(buzz.counts, [:])
        let note = try decoder.decode(LiveNote.self, from: Data("{}".utf8))
        XCTAssertNil(note.note)
    }

    func testBillRoundTripsWithTwin() throws {
        let tracker = try decoder.decode(TrackerData.self, from: Fixture.data("bills"))
        let again = try decoder.decode(TrackerData.self, from: JSONEncoder().encode(tracker))
        XCTAssertEqual(again, tracker)
    }
}
