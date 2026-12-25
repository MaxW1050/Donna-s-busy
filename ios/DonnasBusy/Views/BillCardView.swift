import DonnaCore
import SwiftUI

/// One bill: number and chamber link, title, description, progress line, History, the latest update and its headlines.
struct BillCardView: View {
    let bill: Bill
    let rules: Rules
    @Binding var activeTip: StationTipTarget?
    /// The ids of the bills whose History is open. The list owns it, so it survives the card scrolling away.
    @Binding var openHistories: Set<String>
    /// The ids of the bills whose companion line is open.
    @Binding var openCompanions: Set<String>
    /// The ids of the bills whose whole description is open.
    @Binding var openSummaries: Set<String>
    /// Scroll to another bill's card (clearing the search and filter first if they hide it).
    let onShowCard: (String) -> Void

    @State private var metrics = CompanionMetrics()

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
                BillTopRow(bill: bill, congress: rules.congressLabel(bill))
                Text(bill.title)
                    .font(Theme.font(22, .bold, relativeTo: .title3))
                    .tracking(-0.22)
                    .foregroundStyle(Theme.ink)
                    .lineLimit(3)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.top, 14)
                    .accessibilityAddTraits(.isHeader)
                SummaryView(
                    bill: bill,
                    rules: rules,
                    isOpen: openSummaries.contains(bill.id),
                    onToggle: toggleSummary
                )
                ProgressLineView(
                    meter: rules.meter(bill, withPopup: true),
                    title: bill.number,
                    trackerKey: bill.id,
                    tip: activeStation.flatMap { rules.tip(billID: bill.id, station: $0) },
                    activeStation: activeStation,
                    onSelect: select,
                    publishesMarks: bill.twin != nil
                )
                if let twin = bill.twin {
                    CompanionView(
                        bill: bill,
                        twin: twin,
                        rules: rules,
                        metrics: metrics,
                        isOpen: openCompanions.contains(bill.id),
                        onToggle: toggleCompanion,
                        onShowCard: onShowCard,
                        activeTip: $activeTip
                    )
                }
                HistoryView(
                    latest: rules.latest(bill),
                    hasHistory: rules.hasHistory(bill),
                    history: { rules.history(bill) },
                    isOpen: openHistories.contains(bill.id),
                    onToggle: toggleHistory
                )
                NewsView(headlines: rules.headlines(bill))
            }
            .padding(.top, 12)
            .padding(.bottom, 14)
            .overlayPreferenceValue(LineMarksKey.self) { marks in
                if let twin = bill.twin {
                    CompanionLayoutView(
                        marks: marks,
                        mainKey: bill.id,
                        companionKey: "t:" + twin.id,
                        showsConnector: openCompanions.contains(bill.id) && rules.joinsPartner(twin),
                        reached: rules.twinReachedPresident(twin)
                    )
                }
            }
            .onPreferenceChange(CompanionMetricsKey.self) { newValue in
                metrics = newValue
            }
        }
    }

    private func toggleCompanion() {
        if openCompanions.remove(bill.id) == nil {
            openCompanions.insert(bill.id)
        }
    }

    private func toggleHistory() {
        if openHistories.remove(bill.id) == nil {
            openHistories.insert(bill.id)
        }
    }

    private func toggleSummary() {
        if openSummaries.remove(bill.id) == nil {
            openSummaries.insert(bill.id)
        }
    }

    /// Tapping the showing station again hides its tooltip.
    private func select(_ station: Int) {
        let target = StationTipTarget(cardID: bill.id, billID: bill.id, station: station)
        activeTip = activeTip == target ? nil : target
    }
}
