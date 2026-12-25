import DonnaCore
import SwiftUI

/// One station on the progress line. The box is 26 points so the glow and the halo have room.
struct LineNodeView: View {
    let station: Station
    /// The line's color right now: purple in progress, blending to green or red.
    let tone: Color
    /// How far through its lighting or landing the station is.
    let node: LineFrame.Node
    /// Whether the idle pulse runs.
    let pulses: Bool
    /// With Reduce Motion a waiting station shows a still ring instead of pulsing.
    let showsStaticRing: Bool

    var body: some View {
        ZStack {
            if hasRing, node.glow > 0 {
                Circle()
                    .fill(ringColor.opacity(0.35 * node.glow))
                    .frame(width: 26, height: 26)
            }
            ForEach(node.halo.indices, id: \.self) { index in
                if node.halo[index].opacity > 0 {
                    Circle()
                        .strokeBorder(ringColor, lineWidth: 2)
                        .frame(width: 20, height: 20)
                        .scaleEffect(node.halo[index].scale)
                        .opacity(node.halo[index].opacity)
                }
            }
            if pulses {
                PulseRingView(color: ringColor)
            } else if showsStaticRing && (station.state == .wait || station.state == .stalled || station.state == .stop) {
                Circle()
                    .strokeBorder(ringColor, lineWidth: 2)
                    .frame(width: 20, height: 20)
                    .scaleEffect(1.7)
                    .opacity(0.35)
            }
            stationBody
                .scaleEffect(node.scale)
                .shadow(color: hasRing ? ringColor.opacity(node.glow) : .clear, radius: 9)
        }
        .frame(width: 26, height: 26)
    }

    /// The 14 point station itself: unlit underneath, the finished look fading in over it.
    private var stationBody: some View {
        ZStack {
            Circle()
                .fill(Theme.surface)
                .overlay { Circle().strokeBorder(Theme.track, lineWidth: 3) }
            if station.state == .goneStop {
                // The first station a superseded bill never reached: a dashed outline, nothing lit.
                Circle()
                    .fill(Theme.bg)
                    .overlay { Circle().strokeBorder(Theme.muted, style: StrokeStyle(lineWidth: 2, dash: [3, 2])) }
            } else if station.state != .pending {
                Circle()
                    .fill(finalFill)
                    .overlay { Circle().strokeBorder(finalBorder, lineWidth: 3) }
                    .opacity(node.lit)
            }
            Circle()
                .strokeBorder(Theme.lightBorder, lineWidth: 3)
                .opacity(station.state == .done ? node.glow : 0)
        }
        .frame(width: 14, height: 14)
    }

    /// Waiting and stopped stations have a colored ring; a final no is drawn solid.
    private var hasRing: Bool {
        station.state == .wait || station.state == .stalled || station.state == .stop || station.state == .stopDead
    }

    /// The ring color of the glow, the halo and the pulse. The halo of a final station follows the line's color as it shifts.
    private var ringColor: Color {
        switch station.state {
        case .wait: Theme.law
        case .stalled, .stop: Theme.session
        default: tone
        }
    }

    private var finalFill: Color {
        switch station.state {
        case .pending, .goneStop: Theme.surface
        case .done, .stopDead: tone
        case .wait, .stalled, .stop: Theme.bg
        }
    }

    private var finalBorder: Color {
        switch station.state {
        case .pending, .goneStop: Theme.track
        case .done, .stopDead: tone
        case .wait: Theme.law
        case .stalled, .stop: Theme.session
        }
    }
}
