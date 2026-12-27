import DonnaCore
import SwiftUI

/// Over a "Recently moved" group: who acted, in the color of the party that holds it, when, and how many bills.
struct MovedHeaderView: View {
    let section: MovedSection
    let isFirst: Bool

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(section.actor.title)
                    .font(Theme.font(24, .heavy, relativeTo: .title2))
                    .tracking(-0.24)
                    .foregroundStyle(section.party.map(Theme.color(for:)) ?? Theme.ink)
                Text(Rules.formatDate(section.date))
                    .font(Theme.font(15, .semibold, relativeTo: .subheadline))
                    .foregroundStyle(Theme.muted)
            }
            Spacer(minLength: 0)
            Text(section.count == 1 ? "1 bill" : "\(section.count.formatted()) bills")
                .font(Theme.font(15, .semibold, relativeTo: .subheadline))
                .foregroundStyle(Theme.muted)
        }
        .monospacedDigit()
        .padding(.top, isFirst ? 0 : 24)
        .padding(.bottom, 10)
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
    }
}
