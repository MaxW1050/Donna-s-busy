import Foundation
import XCTest
@testable import DonnaCore

/// The expected values recorded from the real web page by ios/tools/make_golden.mjs.
private struct Golden: Decodable {
    struct GRun: Decodable { var text: String; var party: String?; var bold: Bool; var live: Bool }
    struct GItem: Decodable { var unofficial: Bool?; var date: String; var runs: [GRun]; var source: Source? }
    struct GStation: Decodable {
        var state: String; var final: Bool; var label: String; var labelDone: Bool; var labelCurrent: Bool
        var hasTip: Bool; var a11y: String; var at: Double; var tip: [[GRun]]?
    }
    struct GPopup: Decodable { var station: Int; var runs: [GRun] }
    struct GMeter: Decodable {
        var step: Int; var reach: Int; var percent: Int?; var outcome: String; var stageName: String
        var duration: Double; var stations: [GStation]; var popup: GPopup?
    }
    struct GTwin: Decodable { var number: String; var linked: Bool; var reached: Bool; var meter: GMeter }
    struct GHeader: Decodable { var number: String; var originLabel: String; var url: String; var title: String; var summary: [GRun]; var longTitle: String?; var congress: String? }
    struct GNews: Decodable { var label: String; var title: String; var url: String }
    struct GBill: Decodable {
        var news: [GNews]
        var id: String; var header: GHeader; var meter: GMeter; var twin: GTwin?; var latest: GItem?; var history: [GItem]
    }
    struct GStep: Decodable { var name: String; var desc: String }
    struct GPart: Decodable { var key: String; var count: Int; var label: String }
    struct GTally: Decodable { var total: Int; var whole: Bool; var parts: [GPart] }
    struct GSearch: Decodable { var q: String; var chamber: String; var ids: [String] }

    var now: String
    var steps: [GStep]
    var tally: GTally
    var congresses: String
    var congressEnds: String
    var order: [String: [String]]
    var searches: [GSearch]
    var bills: [GBill]
}

final class ParityTests: XCTestCase {
    private struct Case {
        var name: String
        var golden: Golden
        var snapshot: Snapshot
        var rules: Rules
    }

    private var cases: [Case] = []
    private var caseName = ""
    private var golden: Golden!
    private var snapshot: Snapshot!
    private var rules: Rules!

    /// The page's usual state, and the rarer ones (vetoes, rejected bills, a scheduled vote, a chamber in session).
    override func setUpWithError() throws {
        cases = try [
            try load(name: "main", golden: "golden", folder: nil),
            try load(name: "edge", golden: "golden-edge", folder: "edge"),
            try load(name: "expired", golden: "golden-expired", folder: "expired"),
        ]
    }

    private func load(name: String, golden goldenName: String, folder: String?) throws -> Case {
        let golden = try JSONDecoder().decode(Golden.self, from: Fixture.data(goldenName))
        let snapshot = try Snapshot.decode(
            bills: Fixture.data("bills", folder: folder),
            live: Fixture.data("live", folder: folder),
            buzz: Fixture.data("buzz", folder: folder),
            names: folder == nil ? Fixture.data("names") : nil,
            commonNames: folder == nil ? Fixture.data("common_names") : nil
        )
        let now = try XCTUnwrap(ISO8601DateFormatter().date(from: golden.now))
        return Case(name: name, golden: golden, snapshot: snapshot, rules: Rules(snapshot: snapshot, now: now))
    }

    /// Runs a check against every golden file, with the case's name in any failure message.
    private func eachCase(_ body: () throws -> Void) throws {
        for current in cases {
            caseName = current.name
            golden = current.golden
            snapshot = current.snapshot
            rules = current.rules
            try body()
        }
    }

    private func runs(_ g: [Golden.GRun]) -> [Run] {
        g.map { Run(text: $0.text, party: $0.party.flatMap(Party.init(rawValue:)), bold: $0.bold, live: $0.live) }
    }

    private func check<T: Equatable>(_ actual: T, _ expected: T, _ what: String, file: StaticString = #filePath, line: UInt = #line) {
        if actual != expected {
            XCTFail("[\(caseName)] \(what)\n  swift: \(actual)\n  page:  \(expected)", file: file, line: line)
        }
    }

    func testThePageNamesTheSameCongresses() throws {
        try eachCase {
            check(rules.congressNames, golden.congresses, "congresses")
            check(rules.congressEnds, golden.congressEnds, "congress ends")
        }
    }

    private func state(_ s: StationState) -> String {
        switch s {
        case .pending: "pending"
        case .done: "done"
        case .wait: "wait"
        case .stalled: "stalled"
        case .stop: "stop"
        case .stopDead: "stopDead"
        case .goneStop: "goneStop"
        }
    }

    private func outcome(_ o: Outcome) -> String {
        switch o {
        case .none: ""
        case .ok: "ok"
        case .bad: "bad"
        case .veto: "veto"
        }
    }

    private func compare(_ model: MeterModel, tipsFor id: String, to g: Golden.GMeter, _ name: String) {
        check(model.step, g.step, "\(name): step")
        check(model.reach, g.reach, "\(name): reach")
        check(model.percent, g.percent ?? -1, "\(name): percent")
        check(outcome(model.outcome), g.outcome, "\(name): outcome")
        check(model.stageName, g.stageName, "\(name): stageName")
        check(model.duration, g.duration, "\(name): duration")
        check(model.popup?.station, g.popup?.station, "\(name): popup station")
        check(model.popup?.runs, g.popup.map { runs($0.runs) }, "\(name): popup runs")
        // The page draws only the stations up to the line's end; a superseded line ends at its dashed stop.
        check(model.drawnStations.count, g.stations.count, "\(name): station count")
        for (i, (s, e)) in zip(model.drawnStations, g.stations).enumerated() {
            let at = "\(name): station \(i)"
            check(state(s.state), e.state, "\(at) state")
            check(s.final, e.final, "\(at) final")
            check(s.label, e.label, "\(at) label")
            check(s.labelDone, e.labelDone, "\(at) labelDone")
            check(s.labelCurrent, e.labelCurrent, "\(at) labelCurrent")
            check(s.hasTip, e.hasTip, "\(at) hasTip")
            check(s.a11y, e.a11y, "\(at) a11y")
            check(s.at, e.at, "\(at) at")
            check(rules.tip(billID: id, station: i), e.tip.map { $0.map(runs) }, "\(at) tip")
        }
    }

    private func compare(_ item: HistoryItem?, to g: Golden.GItem?, _ name: String) {
        check(item?.date, g?.date, "\(name): date")
        check(item?.runs, g.map { runs($0.runs) }, "\(name): runs")
        check(item?.source, g?.source, "\(name): source")
    }

    func testGoldenCoversEveryBill() throws {
        try eachCase {
            XCTAssertEqual(golden.bills.map(\.id).sorted(), snapshot.tracker.bills.map(\.id).sorted())
            XCTAssertGreaterThan(golden.bills.count, 10)
            let tips = golden.bills.flatMap(\.meter.stations).count { $0.tip != nil }
            XCTAssertGreaterThan(tips, 20, "the golden file should exercise tooltips")
            let colored = golden.bills.flatMap(\.header.summary).count { $0.party != nil }
            XCTAssertGreaterThan(colored, 5, "the golden file should exercise party colors")
            if caseName == "main" {
                XCTAssertTrue(golden.bills.contains { $0.header.longTitle != nil }, "a bill with no description")
                XCTAssertTrue(golden.bills.contains { $0.news.count == 3 }, "a bill with headlines")
            }
            XCTAssertEqual(golden.bills.count { $0.twin != nil }, snapshot.tracker.bills.count { $0.twin != nil })
        }
    }

    func testHeadersMatch() throws {
        try eachCase {
            for g in golden.bills {
                let bill = try XCTUnwrap(rules.bill(id: g.id))
                check(bill.number, g.header.number, "\(g.id): header number")
                check(Rules.originLabel(bill), g.header.originLabel, "\(g.id): origin label")
                check(bill.congressUrl, g.header.url, "\(g.id): url")
                check(rules.congressLabel(bill), g.header.congress, "\(g.id): Congress label")
                check(bill.title, g.header.title, "\(g.id): title")
                check(rules.rich(bill.summary ?? ""), runs(g.header.summary), "\(g.id): summary runs")
                check(rules.longTitle(bill), g.header.longTitle, "\(g.id): long title")
                let news = rules.headlines(bill)
                check(news.map { "\($0.source), \(Rules.formatDate($0.date))" }, g.news.map(\.label), "\(g.id): news labels")
                check(news.map(\.title), g.news.map(\.title), "\(g.id): headlines")
                check(news.map(\.url), g.news.map(\.url), "\(g.id): headline links")
            }
        }
    }

    func testMetersAndTipsMatch() throws {
        try eachCase {
            for g in golden.bills {
                let bill = try XCTUnwrap(rules.bill(id: g.id))
                compare(rules.meter(bill, withPopup: true), tipsFor: g.id, to: g.meter, "\(g.id) meter")
            }
        }
    }

    func testTwinsMatch() throws {
        try eachCase {
            for g in golden.bills {
                let bill = try XCTUnwrap(rules.bill(id: g.id))
                guard let expected = g.twin else {
                    XCTAssertNil(bill.twin, "\(g.id): the page shows no companion")
                    continue
                }
                let twin = try XCTUnwrap(bill.twin, "\(g.id): the page shows a companion")
                check(twin.number, expected.number, "\(g.id) twin: number")
                check(rules.isTracked(twin.id), expected.linked, "\(g.id) twin: linked")
                // The site draws no connector at all unless the two lines join.
                check(rules.joinsPartner(twin) && rules.twinReachedPresident(twin), expected.reached, "\(g.id) twin: reached")
                compare(rules.meter(twin, withPopup: true, isCompanion: true), tipsFor: twin.id, to: expected.meter, "\(g.id) twin meter")
            }
        }
    }

    func testLatestAndHistoryMatch() throws {
        try eachCase {
            for g in golden.bills {
                let bill = try XCTUnwrap(rules.bill(id: g.id))
                compare(rules.latest(bill), to: g.latest, "\(g.id) latest")
                let history = rules.history(bill)
                check(rules.hasHistory(bill), !history.isEmpty, "\(g.id): hasHistory")
                check(history.count, g.history.count, "\(g.id): history count")
                for (i, (item, expected)) in zip(history, g.history).enumerated() {
                    compare(item, to: expected, "\(g.id) history \(i)")
                    check(item.unofficial, expected.unofficial ?? false, "\(g.id) history \(i) unofficial")
                }
            }
        }
    }

    func testEdgeGoldenExercisesTheRarerStates() throws {
        let edge = try XCTUnwrap(cases.first { $0.name == "edge" }).golden
        let states = Set(edge.bills.flatMap(\.meter.stations).map(\.state))
        XCTAssertTrue(states.isSuperset(of: ["stop", "stopDead", "wait", "stalled"]))
        let popups = edge.bills.compactMap { $0.meter.popup?.runs.map(\.text).joined() }
        XCTAssertTrue(popups.contains("In session"))
        XCTAssertTrue(popups.contains { $0.hasPrefix("Vote scheduled") })
        XCTAssertTrue(popups.contains { $0.contains("\nSign by") })
        XCTAssertTrue(popups.contains { $0.hasPrefix("Window ended") })
        XCTAssertTrue(popups.contains { $0.hasSuffix("\nSigned, not yet official") })
        XCTAssertTrue(edge.bills.contains { $0.meter.stageName == "Vetoed by the President" && $0.meter.outcome == "veto" })
        XCTAssertTrue(edge.bills.contains { $0.meter.stageName == "Rejected" })
        XCTAssertTrue(edge.bills.contains { $0.meter.stageName == "Pocket vetoed by the President" && $0.meter.outcome == "bad" })
    }

    func testExpiredGoldenExercisesTheNextCongress() throws {
        let expired = try XCTUnwrap(cases.first { $0.name == "expired" }).golden
        XCTAssertTrue(expired.bills.contains { $0.meter.stageName.hasSuffix(", expired") && $0.meter.popup != nil })
        XCTAssertTrue(expired.bills.contains { $0.header.congress == "120th Congress" })
        XCTAssertTrue(expired.tally.parts.contains { $0.key == "expired" })
    }

    func testStepsMatch() throws {
        try eachCase {
            check(Stage.allCases.map(\.name), golden.steps.map(\.name), "step names")
            check(Stage.allCases.map(\.desc), golden.steps.map(\.desc), "step descriptions")
        }
    }

    func testTallyMatches() throws {
        try eachCase {
            let tally = rules.tally()
            check(tally.total, golden.tally.total, "tally total")
            check(tally.whole, golden.tally.whole, "tally covers the whole Congress")
            check(tally.parts.map(\.key), golden.tally.parts.map(\.key), "tally keys")
            check(tally.parts.map(\.count), golden.tally.parts.map(\.count), "tally counts")
            check(tally.parts.map(\.label), golden.tally.parts.map(\.label), "tally labels")
        }
    }

    func testOrderMatches() throws {
        try eachCase {
            for sort in BillSort.allCases {
                let expected = try XCTUnwrap(golden.order[sort.rawValue], "golden has no order for \(sort.rawValue)")
                check(rules.bills(query: "", chamber: .all, sort: sort).map(\.id), expected, "order \(sort.rawValue)")
            }
        }
    }

    func testSearchesMatch() throws {
        try eachCase {
            for s in golden.searches {
                let chamber = try XCTUnwrap(Chamber(rawValue: s.chamber))
                check(rules.bills(query: s.q, chamber: chamber, sort: .buzz).map(\.id), s.ids, "search \"\(s.q)\" in \(s.chamber)")
            }
        }
    }
}
