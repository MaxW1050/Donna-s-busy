import DonnaCore
import SwiftUI

/// "On this page: 14 bills" and how many bills are at each stage.
struct TallyView: View {
    let tally: Tally

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 5) {
                Text("On this page:")
                    .font(Theme.font(17, .regular, relativeTo: .body))
                    .foregroundStyle(Theme.ink)
                Text("\(tally.total)")
                    .font(Theme.font(18, .heavy, relativeTo: .headline))
                    .foregroundStyle(Theme.total)
                Text("bills")
                    .font(Theme.font(17, .regular, relativeTo: .body))
                    .foregroundStyle(Theme.ink)
            }
            .accessibilityElement(children: .combine)
            FlowLayout(horizontalSpacing: 22, verticalSpacing: 4) {
                ForEach(tally.parts, id: \.key) { part in
                    HStack(alignment: .firstTextBaseline, spacing: 5) {
                        Text("\(part.count)")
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
        case "rejected": Theme.bad
        default: Theme.accent
        }
    }
}
