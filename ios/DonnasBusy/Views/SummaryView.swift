import DonnaCore
import SwiftUI

/// The card's description: two lines, with "More" opening all of it and a link to the bill on Congress.gov. A bill
/// with no description yet shows its official long title above the sponsor line.
struct SummaryView: View {
    let bill: Bill
    let rules: Rules
    let isOpen: Bool
    let onToggle: () -> Void

    /// The text's height as shown and in full. More is offered only when two lines cut it off.
    @State private var shownHeight: CGFloat = 0
    @State private var fullHeight: CGFloat = 0
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let summary = bill.summary ?? ""
        let longTitle = rules.longTitle(bill)
        VStack(alignment: .leading, spacing: 0) {
            if let longTitle {
                Text(longTitle)
                    .font(Theme.font(16, .regular, relativeTo: .callout))
                    .foregroundStyle(Theme.muted)
                    .lineSpacing(5.5)
                    .lineLimit(2)
                    .padding(.top, 10)
            }
            if Rules.isDescribed(bill) {
                description(summary)
            } else if !summary.isEmpty {
                text(summary)
                    .lineLimit(2)
                    .padding(.top, longTitle == nil ? 10 : 2)
            }
        }
    }

    private func text(_ summary: String, link: Source? = nil) -> some View {
        RunsText(runs: rules.rich(summary), size: 16, textStyle: .callout, link: link)
            .foregroundStyle(Theme.muted)
            .lineSpacing(5.5)
    }

    @ViewBuilder private func description(_ summary: String) -> some View {
        let link = bill.congressUrl.map { Source(label: "Congress.gov", url: $0) }
        text(summary, link: isOpen ? link : nil)
            .lineLimit(isOpen ? nil : 2)
            .fixedSize(horizontal: false, vertical: true)
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { shownHeight = $0 }
            .background(alignment: .topLeading) {
                text(summary)
                    .fixedSize(horizontal: false, vertical: true)
                    .hidden()
                    .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { fullHeight = $0 }
            }
            .padding(.top, 10)
        if isOpen || fullHeight > shownHeight + 1 {
            Button(action: onToggle) {
                Text(isOpen ? "Less" : "More")
                    .font(Theme.font(14, .semibold, relativeTo: .subheadline))
                    .foregroundStyle(Theme.ink)
                    .frame(minWidth: 44, minHeight: 44, alignment: .leading)
                    .contentShape(.rect)
            }
            .buttonStyle(.plain)
            // The 44 point tap area reaches into the empty room above the line. At the accessibility text sizes the
            // word itself fills the button, so it takes its own room.
            .padding(.bottom, typeSize.isAccessibilitySize ? 0 : -12)
            .accessibilityValue(isOpen ? "Expanded" : "Collapsed")
        }
    }
}
