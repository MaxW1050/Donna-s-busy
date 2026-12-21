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
            let anchor = width * (CGFloat(bubble?.station ?? 0) + 0.5) / CGFloat(max(meter.stations.count, 1))
            LineBarView(meter: meter, width: width, frame: frame, pulses: pulses, reduceMotion: reduceMotion, shownThrough: shownThrough)
                .overlay(alignment: .topLeading) {
                    if let bubble {
                        StationTip(lines: bubble.lines)
                            .frame(maxWidth: min(180, max(width - 16, 80)))
                            .alignmentGuide(.leading) { dimensions in
                                -min(max(anchor - dimensions.width / 2, 0), max(width - dimensions.width, 0))
                            }
                            .alignmentGuide(.top) { dimensions in dimensions.height + 6 }
                            .opacity(bubbleReveal)
                            .offset(y: 6 * (1 - bubbleReveal))
                            .allowsHitTesting(false)
                    }
                }
                .overlay(alignment: .topLeading) {
                    if bubble != nil {
                        BubblePointer()
                            .fill(Theme.tipBackground)
                            .overlay {
                                BubblePointer().stroke(Theme.tipBorder, lineWidth: 1)
                            }
                            .frame(width: 12, height: 7)
                            .alignmentGuide(.leading) { _ in -(anchor - 6) }
                            .alignmentGuide(.top) { _ in 7 }
                            .opacity(bubbleReveal)
                            .offset(y: 6 * (1 - bubbleReveal))
                            .allowsHitTesting(false)
                    }
                }
        }
        .frame(height: 32)
    }
}
