import DonnaCore
import SwiftUI

/// The bill's number and its "House bill" / "Senate bill" link: side by side, or stacked when the text is too large.
struct BillTopRow: View {
    let bill: Bill
    /// "119th Congress", once two Congresses are shown together.
    var congress: String?

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                number
                originLink
                congressLabel
            }
            VStack(alignment: .leading, spacing: 2) {
                number
                originLink
                congressLabel
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private var number: some View {
        Text(bill.number)
            .font(Theme.font(24, .bold, relativeTo: .title2))
            .tracking(-0.24)
            .foregroundStyle(Theme.ink)
    }

    @ViewBuilder private var congressLabel: some View {
        if let congress {
            Text(congress)
                .font(Theme.font(13, .semibold, relativeTo: .footnote))
                .foregroundStyle(Theme.muted)
        }
    }

    private var originLink: some View {
        DashedLink(title: Rules.originLabel(bill), url: bill.congressUrl, size: 13, weight: .semibold)
            .accessibilityLabel("\(bill.number) on Congress.gov")
    }
}
