import Foundation
import XCTest
@testable import DonnaCore

final class LineTimelineTests: XCTestCase {
    private var rules: Rules!

    override func setUpWithError() throws {
        let snapshot = try Snapshot.decode(bills: Fixture.data("bills"), live: Fixture.data("live"), buzz: Fixture.data("buzz"))
        rules = Rules(snapshot: snapshot, now: try XCTUnwrap(ISO8601DateFormatter().date(from: "2026-12-20T20:00:00Z")))
    }

    private func timeline(_ id: String) throws -> (LineTimeline, MeterModel) {
        let bill = try XCTUnwrap(rules.bill(id: id))
        let meter = rules.meter(bill, withPopup: true)
        return (LineTimeline(meter: meter), meter)
    }

    func testArmedLineIsEmptyAndUnlit() throws {
        let (timeline, meter) = try timeline("hr9640")
        let armed = timeline.armed
        XCTAssertEqual(armed.fill, 0)
        XCTAssertEqual(armed.sparkOpacity, 0)
        XCTAssertEqual(armed.popup, 0)
        XCTAssertEqual(armed.toneMix, 0)
        XCTAssertEqual(armed.labels, Array(repeating: 0, count: meter.stations.count))
        XCTAssertTrue(armed.nodes.allSatisfy { $0.halo.allSatisfy { $0.opacity == 0 } })
        for (station, node) in zip(meter.stations, armed.nodes) where station.state != .pending {
            XCTAssertEqual(node.lit, 0, "\(station.label) should be unlit")
        }
    }

    func testFinishedLineIsComplete() throws {
        for bill in rules.snapshot.tracker.bills {
            let meter = rules.meter(bill, withPopup: true)
            let done = LineTimeline(meter: meter).finished
            XCTAssertEqual(done.fill, 1, bill.id)
            XCTAssertEqual(done.popup, 1, bill.id)
            XCTAssertEqual(done.swell, 0, bill.id)
            XCTAssertEqual(done.sparkOpacity, 0, bill.id)
            XCTAssertEqual(done.toneMix, meter.outcome == .none ? 0 : 1, bill.id)
            XCTAssertTrue(done.labels.allSatisfy { $0 == 1 }, bill.id)
            XCTAssertTrue(done.nodes.allSatisfy { $0.lit == 1 && $0.scale == 1 && $0.glow == 0 }, bill.id)
            XCTAssertTrue(done.nodes.allSatisfy { $0.halo.allSatisfy { $0.opacity == 0 && $0.scale == 1 } }, bill.id)
        }
    }

    func testFillGrowsLinearlyOverTheDuration() throws {
        let (timeline, meter) = try timeline("hr9640")
        XCTAssertEqual(timeline.frame(at: meter.duration / 2).fill, 0.5, accuracy: 1e-9)
        XCTAssertEqual(timeline.frame(at: meter.duration).fill, 1, accuracy: 1e-9)
        var last = -1.0
        for step in 0...40 {
            let fill = timeline.frame(at: Double(step) * 0.05).fill
            XCTAssertGreaterThanOrEqual(fill, last)
            last = fill
        }
    }

    func testStationsLightWhenTheFillReachesThem() throws {
        let (timeline, meter) = try timeline("hr9640")  // passed the House, waiting on the Senate: reach 3
        for (index, station) in meter.stations.enumerated() where station.state == .done {
            let landing = meter.duration * station.at
            XCTAssertEqual(timeline.frame(at: landing - 0.001).nodes[index].lit, 0, "station \(index) before")
            XCTAssertEqual(timeline.frame(at: landing + 0.5).nodes[index].lit, 1, "station \(index) after")
            XCTAssertGreaterThan(timeline.frame(at: landing + 0.2).nodes[index].scale, 1.3, "station \(index) swells")
        }
        let waiting = try XCTUnwrap(meter.stations.firstIndex { $0.state == .wait })
        let landing = meter.duration * meter.stations[waiting].at
        XCTAssertEqual(landing, meter.duration, accuracy: 1e-9)
        XCTAssertGreaterThan(timeline.frame(at: landing + 0.245).nodes[waiting].scale, 1.65)
        XCTAssertGreaterThan(timeline.frame(at: landing + 0.5).nodes[waiting].halo[0].scale, 2)
        XCTAssertGreaterThan(timeline.frame(at: landing + 0.5).nodes[waiting].halo[0].opacity, 0.3)
        XCTAssertEqual(timeline.frame(at: landing + 1.4).nodes[waiting].halo[0].opacity, 0)
    }

    func testHaloOnlyForWaitingStoppedAndFinalStations() throws {
        for bill in rules.snapshot.tracker.bills {
            let meter = rules.meter(bill, withPopup: true)
            let timeline = LineTimeline(meter: meter)
            for (index, station) in meter.stations.enumerated() {
                let peak = (0...30).map { timeline.frame(at: meter.duration * station.at + Double($0) * 0.05).nodes[index].halo[0].opacity }.max() ?? 0
                let expects = station.state == .wait || station.state == .stop || station.state == .stopDead || station.final
                XCTAssertEqual(peak > 0, expects, "\(bill.id) station \(index) \(station.state)")
            }
        }
    }

    func testOnlyWaitingAndOverridableVetoStationsPulse() throws {
        for bill in rules.snapshot.tracker.bills {
            let meter = rules.meter(bill, withPopup: true)
            let pulses = LineTimeline(meter: meter).pulses
            for (station, pulse) in zip(meter.stations, pulses) {
                XCTAssertEqual(pulse, station.state == .wait || station.state == .stop, bill.id)
            }
        }
        let (_, rejected) = try timeline("sjres49")
        XCTAssertEqual(rejected.stations.filter { $0.state == .stopDead }.count, 1)
    }

    func testPopupFadesInAfterTheLineEnds() throws {
        let (timeline, meter) = try timeline("hr9640")
        XCTAssertEqual(timeline.frame(at: meter.duration + 0.29).popup, 0)
        XCTAssertGreaterThan(timeline.frame(at: meter.duration + 0.5).popup, 0.5)
        XCTAssertEqual(timeline.frame(at: meter.duration + 0.7).popup, 1, accuracy: 1e-9)
    }

    func testSignedBillShiftsToGreenWithASwell() throws {
        let (timeline, meter) = try timeline("hr2347")
        XCTAssertEqual(meter.outcome, .ok)
        XCTAssertEqual(timeline.frame(at: meter.duration).toneMix, 0)
        let shift = meter.duration + 0.1
        XCTAssertEqual(timeline.frame(at: shift + 0.9).toneMix, 1, accuracy: 1e-9)
        XCTAssertEqual(timeline.frame(at: shift + 0.36).swell, 1, accuracy: 1e-9)
        XCTAssertEqual(timeline.frame(at: shift + 0.9).swell, 0)
        let final = try XCTUnwrap(meter.stations.firstIndex { $0.final })
        XCTAssertGreaterThan(timeline.frame(at: meter.duration + 0.5).nodes[final].halo[0].opacity, 0.3)
    }

    func testSparkRidesTheFrontAndFades() throws {
        let (timeline, meter) = try timeline("hr9640")
        XCTAssertEqual(timeline.frame(at: -0.1).sparkOpacity, 0)
        XCTAssertEqual(timeline.frame(at: meter.duration * 0.5).sparkOpacity, 1)
        XCTAssertEqual(timeline.frame(at: meter.duration * 0.5).sparkPosition, 0.5, accuracy: 1e-9)
        XCTAssertEqual(timeline.frame(at: meter.duration * 0.9).sparkOpacity, 0.5, accuracy: 1e-9)
        XCTAssertEqual(timeline.frame(at: meter.duration + 0.01).sparkOpacity, 0)
    }

    func testPlayLengthCoversTheWholeAnimation() throws {
        for bill in rules.snapshot.tracker.bills {
            let meter = rules.meter(bill, withPopup: true)
            let timeline = LineTimeline(meter: meter)
            XCTAssertEqual(timeline.frame(at: timeline.playLength), timeline.finished, bill.id)
        }
    }
}
