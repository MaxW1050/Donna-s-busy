import DonnaCore
import SwiftUI

/// The row under a card's line: the "View companion" toggle and the companion's number. It starts under the
/// "Introduced" label and stops before the connector's column.
struct CompanionRow: View {
    let twin: Bill
    let isOpen: Bool
    /// The companion has a card of its own, so its number takes you there.
    let isTracked: Bool
    let metrics: CompanionMetrics
    let onToggle: () -> Void
    let onShowCard: () -> Void

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 6) {
                toggle
                number
            }
            VStack(alignment: .leading, spacing: 0) {
                toggle
                number
            }
        }
        .padding(.leading, metrics.inset)
        .padding(.trailing, metrics.trackWidth * 0.1 + 12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.top, 10)
    }

    private var toggle: some View {
        Button(action: onToggle) {
            HStack(spacing: 6) {
                Image(systemName: "play.fill")
                    .font(.caption2)
                    .rotationEffect(.degrees(isOpen ? 90 : 0))
                    .accessibilityHidden(true)
                Text(isOpen ? "Hide companion" : "View companion")
                    .font(Theme.font(12, .semibold, relativeTo: .caption))
            }
            .foregroundStyle(Theme.law)
            .expandedTapArea()
        }
        .buttonStyle(.plain)
        .accessibilityLabel("\(isOpen ? "Hide" : "View") companion \(twin.number)")
        .accessibilityValue(isOpen ? "Expanded" : "Collapsed")
        .accessibilityInputLabels(["View companion", "Hide companion"])
    }

    @ViewBuilder
    private var number: some View {
        let label = Text(twin.number)
            .font(Theme.font(12, .bold, relativeTo: .caption))
            .foregroundStyle(Theme.ink)
        if isTracked {
            Button(action: onShowCard) {
                // The site draws a link to a card with the dashed underline.
                label.underline(pattern: .dash, color: Theme.muted.opacity(0.4))
                    .expandedTapArea()
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Go to \(twin.number)")
        } else {
            label
        }
    }
}
