import Foundation

/// The scroll-in animation of a progress line as a pure function of time (the CSS in css/styles.css, "Scroll-in").
///
/// The line fills linearly over `meter.duration`; each station lights when the fill reaches it (`station.at`); the
/// waiting, stopped and final stations then fire a halo; the popup fades in after the line ends; and for a bill with an
/// outcome the line blends from purple to green or red while swelling. `frame(at:)` gives every value at time `t`
/// seconds after the line starts. Before 0 it is the armed look; after `playLength` it is the finished look.
public struct LineTimeline: Sendable {
    private let meter: MeterModel

    public init(meter: MeterModel) {
        self.meter = meter
    }

    private var duration: Double { max(meter.duration, 0.01) }

    /// When the line has settled and the idle pulse takes over.
    public var playLength: Double {
        let lastLanding = duration * (meter.stations.map(\.at).max() ?? 1)
        return max(duration, lastLanding) + 1.6
    }

    /// Which stations pulse while the bill waits: the waiting one, and the orange one of a veto that can still be
    /// overridden. A station that is final (green, or a final no) does not.
    public var pulses: [Bool] {
        meter.stations.map { $0.state == .wait || $0.state == .stalled || $0.state == .stop }
    }

    /// Drawn empty, stations unlit, popup hidden: a line waiting below the screen.
    public var armed: LineFrame { frame(at: -1) }

    /// Drawn complete.
    public var finished: LineFrame { frame(at: playLength + 100) }

    public func frame(at t: Double) -> LineFrame {
        let fill = clamp(t / duration)
        let shift = duration + 0.1
        let u = (t - shift) / 0.9
        let hasOutcome = meter.outcome != .none
        let sparkVisible = meter.reach > 0 && t >= 0 && t < duration
        return LineFrame(
            fill: fill,
            sparkPosition: fill,
            sparkOpacity: sparkVisible ? (fill <= 0.8 ? 1 : (1 - fill) / 0.2) : 0,
            toneMix: hasOutcome ? easeInOut(u) : 0,
            swell: hasOutcome ? swell(u) : 0,
            popup: easeOut((t - (duration + 0.3)) / 0.4),
            nodes: meter.stations.map { node($0, x: t - duration * $0.at) }
        )
    }

    // MARK: Pieces

    private func node(_ station: Station, x: Double) -> LineFrame.Node {
        switch station.state {
        case .pending, .goneStop:  // a dashed stop is just there: nothing lights or lands
            return LineFrame.Node(lit: 1, scale: 1, glow: 0, halo: Self.noHalo)
        case .done:
            let lit = light(x)
            return LineFrame.Node(lit: lit.lit, scale: lit.scale, glow: lit.glow, halo: station.final ? halo(x) : Self.noHalo)
        case .wait, .stalled, .stop, .stopDead:
            let landed = land(x)
            return LineFrame.Node(lit: landed.lit, scale: landed.scale, glow: landed.glow, halo: halo(x))
        }
    }

    /// A reached station lighting: 0.5 s, swelling to 1.55 and back, with a pale border at the peak.
    private func light(_ x: Double) -> (lit: Double, scale: Double, glow: Double) {
        let u = x / 0.5
        if x < 0 { return (0, 1, 0) }
        if u >= 1 { return (1, 1, 0) }
        if u < 0.4 {
            let e = easeOut(u / 0.4)
            return (e, 1 + 0.55 * e, e)
        }
        let e = easeOut((u - 0.4) / 0.6)
        return (1, 1.55 - 0.55 * e, 1 - e)
    }

    /// The waiting or stopped station landing: 0.7 s, swelling to 1.7 with a glow that then drains away.
    private func land(_ x: Double) -> (lit: Double, scale: Double, glow: Double) {
        let u = x / 0.7
        if x < 0 { return (0, 1, 0) }
        if u >= 1 { return (1, 1, 0) }
        if u < 0.35 {
            let e = easeOut(u / 0.35)
            return (e, 1 + 0.7 * e, e)
        }
        let v = clamp((u - 0.35) / 0.65)
        return (1, 1.7 - 0.7 * easeOut(v), 1 - v)
    }

    /// The big halo: a ring growing to 2.95 times its size over 1.3 s while fading over 1 s, and a second to 2.14
    /// times, 0.12 s later.
    private func halo(_ x: Double) -> [LineFrame.Ring] {
        [ring(x, growth: 1.95, peak: 0.9), ring(x - 0.12, growth: 1.14, peak: 0.7)]
    }

    private func ring(_ x: Double, growth: Double, peak: Double) -> LineFrame.Ring {
        guard x >= 0, x < 1.3 else { return LineFrame.Ring(scale: 1, opacity: 0) }
        return LineFrame.Ring(scale: 1 + growth * easeOut(x / 1.3), opacity: x < 1 ? peak * (1 - x) : 0)
    }

    private func swell(_ u: Double) -> Double {
        if u <= 0 || u >= 1 { return 0 }
        return u < 0.4 ? easeInOut(u / 0.4) : 1 - easeInOut((u - 0.4) / 0.6)
    }

    private static let noHalo = [LineFrame.Ring(scale: 1, opacity: 0), LineFrame.Ring(scale: 1, opacity: 0)]

    private func clamp(_ x: Double) -> Double { min(max(x, 0), 1) }

    /// A strong ease-out, standing in for the CSS `cubic-bezier(.2, .7, .2, 1)`.
    private func easeOut(_ x: Double) -> Double {
        let v = 1 - clamp(x)
        return 1 - v * v * v
    }

    private func easeInOut(_ x: Double) -> Double {
        let v = clamp(x)
        return v * v * (3 - 2 * v)
    }
}
