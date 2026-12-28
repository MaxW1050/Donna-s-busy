import DonnaCore
import SwiftUI

/// The names under the stations. The reached one is bold, earlier ones are bright, the rest muted. When a line plays,
/// each reached station's label brightens as the line lights it.
struct LineLabelsView: View {
    let stations: [Station]
    /// The seconds the line takes to fill, so each label can brighten when the fill reaches it.
    let duration: Double
    /// False while the line is armed: reached labels are still muted.
    let lit: Bool
    /// True while the line plays: the labels brighten one after another instead of at once.
    let animates: Bool
    /// Labels after this station are not shown, but keep their space: a companion's line has no President label, and
    /// a superseded line ends at its dashed stop.
    let shownThrough: Int
    /// Set to publish this row's measurements under the line's key (see `LineMark`).
    let markKey: String?

    var body: some View {
        HStack(spacing: 0) {
            ForEach(stations.indices, id: \.self) { index in
                let station = stations[index]
                Text(station.label)
                    .font(Theme.font(13, station.labelCurrent ? .bold : .medium, relativeTo: .caption2))
                    .foregroundStyle(station.labelDone && lit ? Theme.ink : Theme.muted)
                    .animation(animates ? .easeOut(duration: 0.3).delay(duration * station.at) : nil, value: lit)
                    .lineLimit(1)
                    // Never under 11 points. Five labels share one row and already fill it at the default text size,
                    // so they grow no further; at the accessibility text sizes a long press shows one large.
                    .minimumScaleFactor(0.85)
                    .dynamicTypeSize(...DynamicTypeSize.large)
                    .accessibilityShowsLargeContentViewer()
                    .anchorPreference(key: LineMarksKey.self, value: .bounds) { anchor in
                        marks(for: index == 0 ? .firstLabel : nil, anchor)
                    }
                    .frame(maxWidth: .infinity)
                    .opacity(index > shownThrough ? 0 : 1)
            }
        }
        .anchorPreference(key: LineMarksKey.self, value: .bounds) { anchor in
            marks(for: .labels, anchor)
        }
    }

    private func marks(for part: LineMark.Part?, _ anchor: Anchor<CGRect>) -> [LineMark] {
        guard let markKey, let part else { return [] }
        return [LineMark(lineKey: markKey, part: part, bounds: anchor)]
    }
}
