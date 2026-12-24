import DonnaCore
import SwiftUI

/// The line plus its bubble. The bubble sits above the station it is about, but is slid sideways so it never
/// leaves the line's width, and its arrow stays over the station.
struct LineTrackView: View {
    let meter: MeterModel
    let bubble: StationBubble?
    let frame: LineFrame
    let pulses: [Bool]
    let reduceMotion: Bool
    /// The last station drawn (see `LineBarView`).
    let shownThrough: Int
    /// 0 to 1: how far the bubble has faded and slid in. A tapped tooltip is always 1; the popup fades in after the line.
    let bubbleReveal: Double

    var body: some View {
        GeometryReader { proxy in
            let width = proxy.size.width
            LineBarView(meter: meter, width: width, frame: frame, pulses: pulses, reduceMotion: reduceMotion, shownThrough: shownThrough)
                .overlay(alignment: .topLeading) {
                    if let bubble {
                        let fraction = (CGFloat(bubble.station) + 0.5) / CGFloat(max(meter.stations.count, 1))
                        // The desk popup holds two facts, one to a line, so it is wider, as on the site.
                        let twoFacts = bubble.lines.joined().contains { $0.text.contains("\n") }
                        BubbleLayout(anchorFraction: fraction, maxWidth: twoFacts ? 240 : 180) {
                            StationTip(lines: bubble.lines, muted: bubble.muted)
                            BubblePointer()
                                .fill(Theme.tipBackground)
                                .overlay {
                                    BubblePointer().stroke(Theme.tipBorder, lineWidth: 1)
                                }
                                .frame(width: 12, height: 7)
                        }
                        .opacity(bubbleReveal)
                        .offset(y: 6 * (1 - bubbleReveal))
                        .allowsHitTesting(false)
                    }
                }
        }
        .frame(height: 32)
    }
}

/// Places a bubble (first subview) and its arrow (second) above the line. The bubble is centred over the station but
/// kept inside the line's width; the arrow always sits over the station itself.
private struct BubbleLayout: Layout {
    /// How far along the line's width the station's centre is, 0 to 1.
    let anchorFraction: CGFloat
    let maxWidth: CGFloat

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        CGSize(width: proposal.width ?? 0, height: proposal.height ?? 0)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard subviews.count == 2 else { return }
        let width = bounds.width
        let anchor = width * anchorFraction
        let tipWidth = min(maxWidth, max(width - 16, 80))
        let tipSize = subviews[0].sizeThatFits(ProposedViewSize(width: tipWidth, height: nil))
        let tipX = min(max(anchor - tipSize.width / 2, 0), max(width - tipSize.width, 0))
        subviews[0].place(
            at: CGPoint(x: bounds.minX + tipX, y: bounds.minY - tipSize.height - 6),
            anchor: .topLeading,
            proposal: ProposedViewSize(tipSize)
        )
        subviews[1].place(
            at: CGPoint(x: bounds.minX + anchor - 6, y: bounds.minY - 7),
            anchor: .topLeading,
            proposal: ProposedViewSize(width: 12, height: 7)
        )
    }
}
