import Foundation
import XCTest
@testable import DonnaCore

/// Cases the golden data does not contain.
final class RulesTests: XCTestCase {
    private let now = Date(timeIntervalSince1970: 1_766_260_800)  // 2025-12-20T20:00:00Z

    private func nbsp(_ s: String) -> String { s.replacing(" ", with: "\u{00A0}") }

    /// A House bill that passed the House and waits on the Senate.
    private func waiting(_ configure: (inout Bill) -> Void = { _ in }) -> Bill {
        var bill = Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "A bill", stage: "first")
        configure(&bill)
        return bill
    }

    private func rules(_ bill: Bill, live: LiveData? = nil) -> Rules {
        Rules(snapshot: Snapshot(tracker: TrackerData(bills: [bill]), live: live), now: now)
    }

    func testInSessionWhenChamberConvenedTwoHoursAgo() {
        let bill = waiting()
        let convened = ISO8601DateFormatter().string(from: now.addingTimeInterval(-2 * 3600))
        let model = rules(bill, live: LiveData(senateNext: convened)).meter(bill, withPopup: true)
        XCTAssertEqual(model.popup, Popup(station: 3, runs: [Run(text: "In session", bold: true, live: true)]))
    }

    func testNoLongerInSessionAfterTwelveHours() {
        let bill = waiting()
        let convened = ISO8601DateFormatter().string(from: now.addingTimeInterval(-13 * 3600))
        XCTAssertNil(rules(bill, live: LiveData(senateNext: convened)).meter(bill, withPopup: true).popup)
    }

    func testOtherChambersSessionIsNotUsed() {
        let bill = waiting()
        let soon = ISO8601DateFormatter().string(from: now.addingTimeInterval(3600))
        XCTAssertNil(rules(bill, live: LiveData(houseNext: soon)).meter(bill, withPopup: true).popup)
    }

    func testVoteScheduledFromVoteAt() {
        let bill = waiting { $0.voteAt = "2026-12-18T14:00:00-05:00" }
        let model = rules(bill).meter(bill, withPopup: true)
        XCTAssertEqual(model.popup?.runs, [Run(text: "Vote scheduled " + nbsp("Dec 18, 2 PM ET"))])
    }

    func testVoteAtBeatsNextSessionButNotInSession() {
        let bill = waiting { $0.voteAt = "2026-12-22T14:30:00-05:00" }
        let soon = ISO8601DateFormatter().string(from: now.addingTimeInterval(3600))
        let model = rules(bill, live: LiveData(senateNext: soon)).meter(bill, withPopup: true)
        XCTAssertEqual(model.popup?.runs, [Run(text: "Vote scheduled " + nbsp("Dec 22, 2:30 PM ET"))])
    }

    func testNextSessionText() {
        let bill = waiting()
        let model = rules(bill, live: LiveData(senateNext: "2026-12-21T10:00:00-05:00")).meter(bill, withPopup: true)
        XCTAssertEqual(model.popup?.runs, [Run(text: "Next session " + nbsp("Dec 21, 10 AM ET"))])
    }

    func testNoPopupWhenNextSessionUnknown() {
        let bill = waiting()
        XCTAssertNil(rules(bill).meter(bill, withPopup: true).popup)
        XCTAssertNil(rules(bill, live: LiveData(houseNext: "", senateNext: "")).meter(bill, withPopup: true).popup)
    }

    func testNoPopupWhenAskedNotTo() {
        let bill = waiting { $0.voteAt = "2026-12-18T14:00:00-05:00" }
        XCTAssertNil(rules(bill).meter(bill, withPopup: false).popup)
    }

    func testPopupColorsAChamberName() {
        let bill = waiting()
        let live = LiveData(bills: ["hr1": LiveNote(chamber: "Senate", note: "senate cloture agreed 92-7, Dec 17")])
        let runs = rules(bill, live: live).meter(bill, withPopup: true).popup?.runs
        XCTAssertEqual(runs?.first, Run(text: "Senate", party: .r, bold: true))
        let capitalized = rules(bill, live: LiveData(bills: ["hr1": LiveNote(note: "passed 88-9, Dec 18")]))
            .meter(bill, withPopup: true).popup?.runs
        XCTAssertEqual(capitalized, [Run(text: "Passed 88-9, Dec\u{00A0}18")])
    }

    func testVetoedBillStopsWithOrangeRingAndAnOrangeLine() {
        let bill = waiting { $0.stage = "second"; $0.vetoed = true; $0.tips = ["law": "President vetoed the bill, Dec 10, 2026."] }
        let model = rules(bill).meter(bill, withPopup: true)
        XCTAssertEqual(model.stations[4].state, .stop)
        XCTAssertEqual(model.stations[3].state, .done)
        XCTAssertEqual(model.outcome, .veto, "an unresolved veto turns the whole line orange")
        XCTAssertEqual(model.stageName, "Vetoed by the President")
        XCTAssertEqual(model.reach, 4)
        XCTAssertNil(model.popup)
        XCTAssertFalse(model.stations[4].final)
    }

    func testFinalVetoIsDead() {
        let bill = waiting { $0.stage = "second"; $0.vetoed = true; $0.vetoFinal = true }
        let model = rules(bill).meter(bill, withPopup: true)
        XCTAssertEqual(model.stations[4].state, .stopDead)
        XCTAssertEqual(model.outcome, .bad)
        XCTAssertEqual(model.stageName, "Vetoed by the President")
    }

    func testRejectedBillIsDeadAtTheStationItFailed() {
        let bill = waiting { $0.rejected = true }
        let model = rules(bill).meter(bill, withPopup: true)
        XCTAssertEqual(model.stations[3].state, .stopDead)
        XCTAssertEqual(model.outcome, .bad)
        XCTAssertEqual(model.stageName, "Rejected")
    }

    func testStalledBillTurnsOrangeAndSaysWhichVoteItLost() {
        let bill = waiting { $0.stalled = "Blocked in Senate, 49-50 (needed 60)" }
        let model = rules(bill).meter(bill, withPopup: true)
        XCTAssertEqual(model.stations[3].state, .stalled)
        XCTAssertEqual(model.outcome, .veto)  // the whole line is orange, as for an open veto
        XCTAssertEqual(model.popup?.runs, [Run(text: "Blocked in Senate, 49-50\n(needed 60)")])
        XCTAssertTrue(model.stageName.hasSuffix(". Blocked in Senate, 49-50 (needed 60)"))
    }

    func testClearedBillBeingPreparedStopsTheLineShort() {
        let bill = waiting { $0.stage = "second"; $0.cleared = true }
        let model = rules(bill).meter(bill, withPopup: true)
        XCTAssertEqual(model.reach, 3)
        XCTAssertEqual(model.stageName, "Cleared for the President")
        XCTAssertEqual(model.popup?.runs, [Run(text: "Being prepared for the President")])
        XCTAssertEqual(model.stations[4].state, .wait)
    }

    func testConcurrentResolutionBothChambersPassedIsNotHeadedToThePresident() {
        let bill = waiting { $0.number = "H.Con.Res. 1"; $0.stage = "second"; $0.cleared = true }
        let model = rules(bill).meter(bill, withPopup: true)
        XCTAssertEqual(model.stageName, "Passed the Senate")
        XCTAssertNil(model.popup)
        XCTAssertNotEqual(model.stations[4].state, .wait)
        XCTAssertEqual(model.reach, 3)
    }

    func testSignedBillIsGreen() {
        let bill = waiting { $0.stage = "law" }
        let model = rules(bill).meter(bill, withPopup: true)
        XCTAssertEqual(model.outcome, .ok)
        XCTAssertTrue(model.stations[4].final)
        XCTAssertEqual(model.percent, 100)
        XCTAssertEqual(model.duration, 0.5)
    }

    func testFormatDate() {
        XCTAssertEqual(Rules.formatDate("2026-12-03"), "Dec 3, 2026")
        XCTAssertEqual(Rules.formatDate("2027-09-30"), "Sep 30, 2027")
        XCTAssertEqual(Rules.formatDate(""), "Invalid Date")
    }

    func testConciseDropsTheCurrentYearOnly() {
        let bill = waiting { $0.tips = ["first": "House passed the bill with an amendment, 376-43, Dec 11, 2025.", "committee": "Reported, Mar 3, 2024."] }
        let rules = rules(bill)
        XCTAssertEqual(rules.tip(billID: "hr1", station: 2)?.first?.map(\.text).joined(), "House passed 376-43, Dec\u{00A0}11")
        XCTAssertEqual(rules.tip(billID: "hr1", station: 1)?.first?.map(\.text).joined(), "Reported, Mar\u{00A0}3, 2024")
    }

    func testPartyColorsComeFromTheWholeData() {
        let a = waiting { $0.summary = "Sponsored by Rep. Jane Doe (D-CA)." }
        var b = Bill(id: "s1", number: "S. 1", origin: "senate", title: "T", stage: "introduced")
        b.twin = Bill(id: "hr9", number: "H.R. 9", origin: "house", title: "T", stage: "introduced", tips: ["introduced": "Sen. Al Roe (R-TX), Jan 1."])
        let rules = Rules(snapshot: Snapshot(tracker: TrackerData(bills: [a, b])), now: now)
        XCTAssertEqual(rules.rich("Rep. Jane Doe and Sen. Al Roe"), [
            Run(text: "Rep. "), Run(text: "Jane Doe", party: .d), Run(text: " and Sen. "), Run(text: "Al Roe", party: .r),
        ])
        XCTAssertEqual(rules.bill(id: "hr9")?.number, "H.R. 9")
        XCTAssertFalse(rules.isTracked("hr9"))
        XCTAssertTrue(rules.isTracked("s1"))
    }

    func testPartyColorsFollowTheBillsOwnCongress() {
        for (congress, party) in [(nil, Party.r), (120, Party.d)] as [(Int?, Party)] {
            var bill = waiting { $0.tips = ["first": "House passed, Jan 5.", "law": "President signed, Jan 9."] }
            bill.congress = congress
            bill.stage = "law"
            XCTAssertEqual(rules(bill).tip(billID: "hr1", station: 2)?.first?.first, Run(text: "House", party: party, bold: true))
            XCTAssertEqual(rules(bill).tip(billID: "hr1", station: 4)?.first?.first, Run(text: "President", party: .r, bold: true))
        }
    }

    func testACongressWithNoRecordedMajorityGetsNoPartyColor() {
        var bill = waiting { $0.tips = ["first": "House passed, Jan 5."] }
        bill.congress = 121
        XCTAssertEqual(rules(bill).tip(billID: "hr1", station: 2)?.first?.first, Run(text: "House", bold: true))
    }

    func testASecondCongressIsNamedBeforeOneOfItsBillsIsShown() throws {
        let json = #"{"congresses":[120,119],"bills":[]}"#
        var tracker = try JSONDecoder().decode(TrackerData.self, from: Data(json.utf8))
        tracker.bills = [waiting()]
        let rules = Rules(snapshot: Snapshot(tracker: tracker), now: now)
        XCTAssertTrue(rules.congressEnds.contains("120th Congress"))
        XCTAssertEqual(rules.congressLabel(waiting()), "119th Congress")
    }

    func testSortsAreStable() {
        let bills = ["a", "b", "c", "d"].map { Bill(id: $0, number: $0, origin: "house", title: $0, stage: "committee", updated: "2026-01-01") }
        let rules = Rules(snapshot: Snapshot(tracker: TrackerData(bills: bills), buzz: BuzzData(counts: ["c": 2])), now: now)
        XCTAssertEqual(rules.bills(query: "", chamber: .all, sort: .buzz).map(\.id), ["c"])  // only bills in the news
        XCTAssertEqual(rules.bills(query: "", chamber: .all, sort: .updated).map(\.id), ["a", "b", "c", "d"])
        XCTAssertEqual(rules.bills(query: " H.R ", chamber: .senate, sort: .buzz), [])
    }

    // MARK: A bill whose partner became law

    /// A House bill that passed the House, paired with a Senate bill that was signed on Nov 23.
    private func supersededBill() -> Bill {
        waiting { $0.twin = Bill(id: "s1", number: "S. 1", origin: "senate", title: "A bill", stage: "law", updated: "2025-11-23") }
    }

    func testBillWhoseTwinBecameLawEndsAtADashedStop() {
        let bill = supersededBill()
        let model = rules(bill).meter(bill, withPopup: true)
        XCTAssertTrue(model.gone)
        XCTAssertEqual(model.lastStation, 3)  // passed the House, so the Senate is the first station it never reached
        XCTAssertEqual(model.stations[3].state, .goneStop)
        XCTAssertEqual(model.drawnStations.count, 4)
        XCTAssertEqual(model.reach, 2)
        XCTAssertNil(model.popup, "a superseded line shows no next-session popup")
    }

    func testTheDashedStopSaysWhichBillBecameLaw() throws {
        let bill = supersededBill()
        let lines = try XCTUnwrap(rules(bill).tip(billID: bill.id, station: 3))
        XCTAssertEqual(
            lines.map { $0.map(\.text).joined().replacing("\u{00A0}", with: " ") },
            ["Superseded", "S. 1 became law, Nov 23"]
        )
    }

    func testABillWhosePartnerIsOnThePresidentsDeskIsSuperseded() throws {
        let bill = waiting { $0.twin = Bill(id: "s1", number: "S. 1", origin: "senate", title: "A bill", stage: "second", updated: "2025-12-18", presented: true) }
        let r = rules(bill)
        let model = r.meter(bill, withPopup: true)
        XCTAssertTrue(model.gone)
        XCTAssertEqual(model.lastStation, 3)
        let lines = try XCTUnwrap(r.tip(billID: bill.id, station: 3))
        XCTAssertEqual(
            lines.map { $0.map(\.text).joined().replacing("\u{00A0}", with: " ") },
            ["Superseded", "S. 1 was presented to the President, Dec 18"]
        )
    }

    func testAPartnerThatIsNeitherPresentedNorLawLeavesTheBillAlone() {
        let bill = waiting { $0.twin = Bill(id: "s1", number: "S. 1", origin: "senate", title: "A bill", stage: "second") }
        let model = rules(bill).meter(bill, withPopup: true)
        XCTAssertFalse(model.gone)
        XCTAssertEqual(model.lastStation, 4)
    }

    func testABillThatIsItselfPresentedIsNeverGrey() {
        let bill = waiting { $0.stage = "second"; $0.presented = true; $0.twin = Bill(id: "s1", number: "S. 1", origin: "senate", title: "A bill", stage: "second", presented: true) }
        XCTAssertFalse(rules(bill).isSuperseded(bill))
    }

    func testTheSignedBillItselfStaysNormalAndItsTwinGoesGrey() throws {
        var signed = Bill(id: "hr8", number: "H.R. 8", origin: "house", title: "A bill", stage: "law", updated: "2025-11-23")
        let twin = Bill(id: "s7", number: "S. 7", origin: "senate", title: "A bill", stage: "introduced")
        signed.twin = twin
        let r = rules(signed)
        XCTAssertFalse(r.isSuperseded(signed))
        XCTAssertTrue(r.isSuperseded(twin), "the twin has no card, but its partner is the tracked bill")
        let model = r.meter(twin, withPopup: true, isCompanion: true)
        XCTAssertEqual(model.lastStation, 1)
        XCTAssertEqual(model.stations[1].state, .goneStop)
    }

    func testAPartnerLineShowsTheNextSessionPopup() {
        let bill = waiting()
        let soon = ISO8601DateFormatter().string(from: now.addingTimeInterval(3600))
        let model = rules(bill, live: LiveData(senateNext: soon)).meter(bill, withPopup: true, isCompanion: true)
        XCTAssertEqual(model.popup?.station, 3)
    }

    func testAPartnerLineHasNoPopupOverThePresidentStation() {
        // Both bills are on the President's desk, so both are active and the partner's line joins.
        let tips = ["law": "Presented to the President, Dec 18, 2025."]
        let twin = Bill(id: "s2", number: "S. 2", origin: "senate", title: "A bill", stage: "second", tips: tips, presented: true)
        let bill = waiting { $0.stage = "second"; $0.presented = true; $0.tips = tips; $0.twin = twin }
        let r = rules(bill)
        XCTAssertNotNil(r.meter(bill, withPopup: true).popup)
        XCTAssertNil(r.meter(twin, withPopup: true, isCompanion: true).popup)
    }

    func testAPartnerLineWithNoJoiningLineKeepsItsPresidentStation() throws {
        // H.R. 1 is superseded (its twin was presented), so S. 2's line does not join it.
        let twin = Bill(id: "s2", number: "S. 2", origin: "senate", title: "A bill", stage: "second",
                        tips: ["law": "Presented to the President, Dec 18, 2025."], presented: true)
        let bill = waiting { $0.twin = twin }
        let r = rules(bill)
        XCTAssertTrue(r.isSuperseded(bill))
        let model = r.meter(twin, withPopup: true, isCompanion: true)
        XCTAssertFalse(model.joinsPartner)
        XCTAssertEqual(model.popup?.station, 4, "its own President station shows the popup")
    }

    func testAPartnerLineThatJoinsItsBillHidesItsPresidentStation() {
        let twin = Bill(id: "s2", number: "S. 2", origin: "senate", title: "A bill", stage: "second")
        let bill = waiting { $0.twin = twin }
        let r = rules(bill)
        XCTAssertFalse(r.isSuperseded(bill))
        XCTAssertTrue(r.meter(twin, withPopup: true, isCompanion: true).joinsPartner)
    }

    func testTheLinesJoinOnlyWhileBothBillsAreActive() {
        for (rejected, vetoed) in [(true, false), (false, true)] {
            let deadTwin = Bill(id: "s2", number: "S. 2", origin: "senate", title: "A bill", stage: "committee", vetoed: vetoed, rejected: rejected)
            let bill = waiting { $0.twin = deadTwin }
            XCTAssertFalse(rules(bill).joinsPartner(deadTwin), "a dead twin does not join")

            let liveTwin = Bill(id: "s2", number: "S. 2", origin: "senate", title: "A bill", stage: "committee")
            let deadBill = waiting { $0.twin = liveTwin; $0.vetoed = vetoed; $0.rejected = rejected }
            XCTAssertFalse(rules(deadBill).joinsPartner(liveTwin), "a dead bill's partner does not join it")
        }
    }

    func testAnOfficialPassageMovesTheLineAndNewsDoesNot() {
        let bill = Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "A bill", stage: "committee")
        let report = LiveReport(bill: "hr1", chamber: "House", outcome: "passed", outlets: ["AP"], at: "2026-12-20T19:59:00Z")
        let reported = rules(bill, live: LiveData(reports: [report]))
        XCTAssertEqual(reported.meter(reported.snapshot.tracker.bills[0], withPopup: true).step, 2)
        XCTAssertTrue(reported.hasHistory(bill))
        XCTAssertEqual(reported.history(bill).map { $0.runs.map(\.text).joined() }, ["AP reports the House passed this bill. Not yet official."])
        XCTAssertEqual(reported.history(bill).first?.unofficial, true)

        let result = LiveResult(bill: "hr1", chamber: "House", passed: true, note: "House passed 300-100, Dec 20")
        let official = rules(bill, live: LiveData(results: [result], reports: [report]))
        XCTAssertEqual(official.meter(official.snapshot.tracker.bills[0], withPopup: true).step, 3)
        XCTAssertFalse(official.hasHistory(official.snapshot.tracker.bills[0]), "the report is gone once the line has moved")

        let failed = rules(bill, live: LiveData(results: [LiveResult(bill: "hr1", chamber: "House", passed: false, note: "n")]))
        XCTAssertEqual(failed.snapshot.tracker.bills[0].stage, "committee")
    }

    func testAReportNamesTwoOutletsAndThenSaysAndMore() {
        let bill = Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "A bill", stage: "committee")
        let report = LiveReport(bill: "hr1", chamber: "House", outcome: "passed", outlets: ["AP", "The Hill", "Roll Call"], at: "2026-12-20T19:59:00Z")
        let reported = rules(bill, live: LiveData(reports: [report]))
        XCTAssertEqual(reported.history(bill).map { $0.runs.map(\.text).joined() }, ["AP, The Hill and more report the House passed this bill. Not yet official."])
    }

    func testAReportSaysHowTheVoteWasTaken() {
        let bill = Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "A bill", stage: "committee")
        let report = LiveReport(bill: "hr1", chamber: "House", outcome: "passed", outlets: ["AP"], at: "2026-12-20T19:59:00Z", how: "by voice vote")
        let reported = rules(bill, live: LiveData(reports: [report]))
        XCTAssertEqual(reported.history(bill).map { $0.runs.map(\.text).joined() }, ["AP reports the House passed this bill by voice vote. Not yet official."])
    }

    func testAReportedSigningChangesThePopupAndHistoryOnlyForABillOnTheDesk() {
        let report = LiveReport(bill: "hr1", chamber: "President", outcome: "signed", outlets: ["AP", "UPI"], at: "2026-12-20T19:59:00Z")
        let bill = Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "A bill", stage: "second", presented: true)
        let reported = rules(bill, live: LiveData(reports: [report]))
        XCTAssertEqual(reported.history(bill).map { $0.runs.map(\.text).joined() }, ["AP and UPI report the President signed this bill. Not yet official."])
        XCTAssertEqual(reported.meter(bill, withPopup: true).step, rules(bill).meter(bill, withPopup: true).step)

        let desk = Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "A bill", stage: "second",
                        tips: ["law": "Presented to the President, Dec 18."], presented: true, signBy: "2026-12-30")
        var lost = desk
        lost.stalled = "Senate cloture rejected 50-45 (Dec 10)"
        let both = rules(lost, live: LiveData(reports: [report])).meter(lost, withPopup: true)
        XCTAssertEqual(both.popup?.runs.filter(\.live).map(\.text), ["Signed, per news reports"])
        XCTAssertFalse(both.stations.contains { $0.state == .stalled })

        for outcome in ["signed", "vetoed"] {
            let said = LiveReport(bill: "hr1", chamber: "President", outcome: outcome, outlets: ["AP"], at: "2026-12-20T19:59:00Z")
            let popup = rules(desk, live: LiveData(reports: [said])).meter(desk, withPopup: true).popup
            let text = popup?.runs.map(\.text).joined().replacingOccurrences(of: "\u{a0}", with: " ")
            XCTAssertEqual(popup?.runs.filter(\.live).map(\.text), ["\(outcome.capitalized), per news reports"])
            XCTAssertEqual(popup?.runs.contains(where: \.bold), false)
            XCTAssertEqual(text, "Presented to the President, Dec 18\n\(outcome.capitalized), per news reports")
        }

        for settled in [Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "A bill", stage: "second"),
                        Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "A bill", stage: "law", presented: true),
                        Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "A bill", stage: "second", presented: true, signed: true),
                        Bill(id: "hr1", number: "H.R. 1", origin: "house", title: "A bill", stage: "second", presented: true, vetoed: true)] {
            XCTAssertFalse(rules(settled, live: LiveData(reports: [report])).hasHistory(settled))
        }
    }
}
