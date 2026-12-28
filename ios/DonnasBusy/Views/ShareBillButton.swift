import DonnaCore
import SwiftUI

/// Shares a bill: its number, title and Congress.gov page. A bill with no secure page (SafeLink) has no button.
struct ShareBillButton: View {
    let bill: Bill

    var body: some View {
        if let url = SafeLink.url(bill.congressUrl) {
            ShareLink(item: url, subject: Text(bill.number), message: Text("\(bill.number): \(bill.title)")) {
                Image(systemName: "square.and.arrow.up")
                    .font(.body.weight(.semibold))
                    .foregroundStyle(Theme.law)
                    .frame(width: 44, height: 44, alignment: .topTrailing)
                    .contentShape(.rect)
            }
            // The 44-point tap area takes no more room than the number beside it.
            .padding(.bottom, -14)
            .accessibilityLabel("Share \(bill.number)")
        }
    }
}
