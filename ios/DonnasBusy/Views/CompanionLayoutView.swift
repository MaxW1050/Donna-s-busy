import SwiftUI

/// Laid over a card that has a companion. It measures the card's line and, when the companion is open, draws the
/// connector: a 4 point line from the companion's line, at the President column, up to the card's own President
/// station, broken around the "President" label. It also publishes where the companion row should start.
struct CompanionLayoutView: View {
    let marks: [LineMark]
    let mainKey: String
    let companionKey: String
    let showsConnector: Bool
    /// The companion has reached the President: the connector is purple, not grey.
    let reached: Bool

    var body: some View {
        GeometryReader { proxy in
            let track = rect(.track, mainKey, in: proxy)
            ZStack {
                if showsConnector, let track,
                   let labels = rect(.labels, mainKey, in: proxy),
                   let companion = rect(.track, companionKey, in: proxy) {
                    connector(track: track, labels: labels, companion: companion)
                        .stroke(reached ? Theme.law : Theme.track, style: StrokeStyle(lineWidth: 4, lineCap: .round))
                }
                Color.clear
                    .preference(key: CompanionMetricsKey.self, value: metrics(track: track, in: proxy))
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }

    private func rect(_ part: LineMark.Part, _ key: String, in proxy: GeometryProxy) -> CGRect? {
        marks.first { $0.part == part && $0.lineKey == key }.map { proxy[$0.bounds] }
    }

    private func metrics(track: CGRect?, in proxy: GeometryProxy) -> CompanionMetrics {
        guard let track, let first = rect(.firstLabel, mainKey, in: proxy) else { return CompanionMetrics() }
        return CompanionMetrics(inset: first.minX, trackWidth: track.width)
    }

    /// Down from the card's President station to just above its label, then from just below the label to the
    /// companion's line (the site's `layoutTwin`: station edge 9 points from the line's center, gap 6 each side).
    private func connector(track: CGRect, labels: CGRect, companion: CGRect) -> Path {
        let x = track.minX + track.width * 0.9
        let stationEdge = track.midY + 9
        let above = labels.minY - 6
        let below = labels.maxY + 6
        var path = Path()
        if above > stationEdge {
            path.move(to: CGPoint(x: x, y: stationEdge))
            path.addLine(to: CGPoint(x: x, y: above))
        }
        path.move(to: CGPoint(x: x, y: below))
        path.addLine(to: CGPoint(x: x, y: companion.midY))
        return path
    }
}
