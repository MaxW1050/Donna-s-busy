import DonnaCore
import SwiftUI

/// The "History" toggle, the latest update under it, and, when open, the older entries below that.
/// History sits above the latest update so that opening it never moves the latest update.
struct HistoryView: View {
    let latest: HistoryItem?
    let hasHistory: Bool
    /// Builds the older entries; called only while History is open.
    let history: () -> [HistoryItem]
    let isOpen: Bool
    let onToggle: () -> Void

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if hasHistory {
                Button(action: toggle) {
                    HStack(spacing: 6) {
                        Image(systemName: "play.fill")
                            .font(.caption2)
                            .rotationEffect(.degrees(isOpen ? 90 : 0))
                            .accessibilityHidden(true)
                        Text("History")
                            .font(Theme.font(14, .semibold, relativeTo: .subheadline))
                    }
                    .foregroundStyle(Theme.law)
                    .frame(minHeight: 44, alignment: .leading)
                    .contentShape(.rect)
                }
                .buttonStyle(.plain)
                .accessibilityValue(isOpen ? "Expanded" : "Collapsed")
                .padding(.top, 4)
            }
            if let latest {
                HistoryEntryView(item: latest)
                    .padding(.top, hasHistory ? 0 : 14)
            }
            if isOpen {
                let items = history()
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(items.indices, id: \.self) { index in
                        HistoryEntryView(item: items[index])
                    }
                }
                .padding(.top, 8)
            }
        }
    }

    private func toggle() {
        withAnimation(reduceMotion ? nil : .easeOut(duration: 0.2)) {
            onToggle()
        }
    }
}
