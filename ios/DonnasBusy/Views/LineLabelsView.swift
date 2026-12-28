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

    /// The size the text setting asks for.
    @ScaledMetric(relativeTo: .caption2) private var preferredSize: CGFloat = 13

    /// The smallest a label is ever drawn.
    private static let smallest: CGFloat = 11
    /// The size of the extra-extra-extra-large setting. Past it, a long press shows a label large.
    private static let largest: CGFloat = 20

    /// The sizes to try, biggest first.
    private var sizes: [CGFloat] {
        Array(stride(from: min(preferredSize, Self.largest).rounded(.down), through: Self.smallest, by: -1))
    }

    /// The biggest size, up to the text setting's, at which all five names fit their columns. Every bill's line has
    /// the same five names, so every line on a screen gets the same size.
    var body: some View {
        ViewThatFits(in: .horizontal) {
            ForEach(sizes, id: \.self) { size in
                row(size: size)
            }
        }
        .anchorPreference(key: LineMarksKey.self, value: .bounds) { anchor in
            marks(for: .labels, anchor)
        }
    }

    private func row(size: CGFloat) -> some View {
        EqualColumns {
            ForEach(stations.indices, id: \.self) { index in
                let station = stations[index]
                ZStack {
                    // Room for the bold form, so the size does not depend on which name is the bold one.
                    Text(station.label)
                        .font(Theme.font(fixedSize: size, .bold))
                        .lineLimit(1)
                        .hidden()
                    Text(station.label)
                        .font(Theme.font(fixedSize: size, station.labelCurrent ? .bold : .medium))
                        .foregroundStyle(station.labelDone && lit ? Theme.ink : Theme.muted)
                        .animation(animates ? .easeOut(duration: 0.3).delay(duration * station.at) : nil, value: lit)
                        .lineLimit(1)
                        .allowsTightening(true)
                        .accessibilityShowsLargeContentViewer()
                        .anchorPreference(key: LineMarksKey.self, value: .bounds) { anchor in
                            marks(for: index == 0 ? .firstLabel : nil, anchor)
                        }
                }
                .opacity(index > shownThrough ? 0 : 1)
            }
        }
    }

    private func marks(for part: LineMark.Part?, _ anchor: Anchor<CGRect>) -> [LineMark] {
        guard let markKey, let part else { return [] }
        return [LineMark(lineKey: markKey, part: part, bounds: anchor)]
    }
}
