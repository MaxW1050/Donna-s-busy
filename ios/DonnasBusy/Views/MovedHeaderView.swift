import DonnaCore
import SwiftUI

/// Over a "Recently moved" group: who acted, in the color of the party that holds it, when, and how many bills.
struct MovedHeaderView: View {
    let section: MovedSection
    let isFirst: Bool

    /// One row, or stacked when the text is too large to fit one.
    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                actorName
                date
                Spacer(minLength: 12)
                count
            }
            VStack(alignment: .leading, spacing: 2) {
                actorName
                date
                count
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .monospacedDigit()
        .padding(.top, isFirst ? 0 : 24)
        .padding(.bottom, 10)
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
    }

    private var actorName: some View {
        Text(section.actor.title)
            .font(Theme.font(24, .heavy, relativeTo: .title2))
            .tracking(-0.24)
            .foregroundStyle(section.party.map(Theme.color(for:)) ?? Theme.ink)
    }

    private var date: some View {
        Text(Rules.formatDate(section.date))
            .font(Theme.font(15, .semibold, relativeTo: .subheadline))
            .foregroundStyle(Theme.muted)
    }

    private var count: some View {
        Text(section.count == 1 ? "1 bill" : "\(section.count.formatted()) bills")
            .font(Theme.font(15, .semibold, relativeTo: .subheadline))
            .foregroundStyle(Theme.muted)
    }
}
