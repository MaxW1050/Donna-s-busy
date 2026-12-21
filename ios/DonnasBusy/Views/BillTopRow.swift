import DonnaCore
import SwiftUI

/// The bill's number and its "House bill" / "Senate bill" link: side by side, or stacked when the text is too large.
struct BillTopRow: View {
    let bill: Bill

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                number
                originLink
            }
            VStack(alignment: .leading, spacing: 2) {
                number
                originLink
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

    private var originLink: some View {
        DashedLink(title: Rules.originLabel(bill), url: bill.congressUrl, size: 13, weight: .semibold)
            .accessibilityLabel("\(bill.number) on Congress.gov")
    }
}
