import DonnaCore
import SwiftUI

/// "21,046 bills introduced" (or "14 bills loaded" from older data) and how many bills got to each stage.
struct TallyView: View {
    let tally: Tally

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 5) {
                Text(tally.total.formatted())
                    .font(Theme.font(18, .heavy, relativeTo: .headline))
                    .foregroundStyle(Theme.total)
                Text(tally.whole ? "bills introduced" : "bills loaded")
                    .font(Theme.font(17, .regular, relativeTo: .body))
                    .foregroundStyle(Theme.ink)
            }
            .accessibilityElement(children: .combine)
            FlowLayout(horizontalSpacing: 22, verticalSpacing: 4) {
                ForEach(tally.parts, id: \.key) { part in
                    HStack(alignment: .firstTextBaseline, spacing: 5) {
                        Text(part.count.formatted())
                            .font(Theme.font(18, .heavy, relativeTo: .headline))
                            .foregroundStyle(color(for: part.key))
                        Text(part.label)
                            .font(Theme.font(15, .regular, relativeTo: .subheadline))
                            .foregroundStyle(Theme.muted)
                    }
                    .accessibilityElement(children: .combine)
                }
            }
        }
    }

    private func color(for key: String) -> Color {
        switch key {
        case "law": Theme.ok
        case "vetoed", "rejected": Theme.bad
        default: Theme.accent
        }
    }
}
