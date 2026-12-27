import DonnaCore
import SwiftUI

/// Shares a bill: its number, title and Congress.gov page.
struct ShareBillButton: View {
    let bill: Bill

    var body: some View {
        if let address = bill.congressUrl, let url = URL(string: address) {
            ShareLink(item: url, subject: Text(bill.number), message: Text("\(bill.number): \(bill.title)")) {
                Image(systemName: "square.and.arrow.up")
                    .font(.title3)
                    .foregroundStyle(Theme.law)
                    .frame(width: 44, height: 44, alignment: .topTrailing)
                    .contentShape(.rect)
            }
            .accessibilityLabel("Share \(bill.number)")
        }
    }
}
