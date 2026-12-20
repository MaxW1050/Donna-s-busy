import DonnaCore
import SwiftUI

/// One bill: number and chamber link, title, two-line summary, progress line, History and the latest update.
struct BillCardView: View {
    let bill: Bill
    let rules: Rules
    @Binding var activeTip: StationTipTarget?

    /// The station of this card's own line whose tooltip is showing, if any.
    private var activeStation: Int? {
        guard let activeTip, activeTip.cardID == bill.id, activeTip.billID == bill.id else { return nil }
        return activeTip.station
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Rectangle()
                .fill(Theme.ink)
                .frame(height: 2)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .firstTextBaseline, spacing: 12) {
                    Text(bill.number)
                        .font(Theme.font(24, .bold, relativeTo: .title2))
                        .tracking(-0.24)
                        .foregroundStyle(Theme.ink)
                    DashedLink(title: Rules.originLabel(bill), url: bill.congressUrl, size: 13, weight: .semibold)
                        .accessibilityLabel("\(bill.number) on Congress.gov")
                }
                Text(bill.title)
                    .font(Theme.font(22, .bold, relativeTo: .title3))
                    .tracking(-0.22)
                    .foregroundStyle(Theme.ink)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.top, 14)
                    .accessibilityAddTraits(.isHeader)
                RunsText(runs: rules.rich(bill.summary ?? ""), size: 16, textStyle: .callout)
                    .foregroundStyle(Theme.muted)
                    .lineSpacing(5.5)
                    .lineLimit(2)
                    .padding(.top, 10)
                ProgressLineView(
                    meter: rules.meter(bill, withPopup: true),
                    title: bill.number,
                    tip: activeStation.flatMap { rules.tip(billID: bill.id, station: $0) },
                    activeStation: activeStation,
                    onSelect: select
                )
                // Task 10: the companion row ("View companion" and the companion's line) goes here, under the line.
                HistoryView(latest: rules.latest(bill), history: rules.history(bill))
            }
            .padding(.top, 12)
            .padding(.bottom, 14)
        }
    }

    /// Tapping the showing station again hides its tooltip.
    private func select(_ station: Int) {
        let target = StationTipTarget(cardID: bill.id, billID: bill.id, station: station)
        activeTip = activeTip == target ? nil : target
    }
}
