import DonnaCore
import SwiftUI

/// One bill: number and chamber link, title, description, progress line, History and the latest update.
struct BillCardView: View {
    let bill: Bill
    /// Names this card: the bill's id, with a suffix on its second card (two "Recently moved" groups).
    let key: String
    let rules: Rules
    @Binding var activeTip: StationTipTarget?
    /// The keys of the cards whose History is open. The list owns it, so it survives the card scrolling away.
    @Binding var openHistories: Set<String>
    /// The keys of the cards whose companion line is open.
    @Binding var openCompanions: Set<String>
    /// The keys of the cards whose whole description is open.
    @Binding var openSummaries: Set<String>
    /// Scroll to another bill's card (clearing the search and filter first if they hide it).
    let onShowCard: (String) -> Void

    @State private var metrics = CompanionMetrics()
    @Environment(\.dynamicTypeSize) private var typeSize

    /// The station of this card's own line whose tooltip is showing, if any.
    private var activeStation: Int? {
        guard let activeTip, activeTip.cardID == key, activeTip.billID == bill.id else { return nil }
        return activeTip.station
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Rectangle()
                .fill(Theme.ink)
                .frame(height: 2)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .top, spacing: 8) {
                    BillTopRow(bill: bill, congress: rules.congressLabel(bill))
                    ShareBillButton(bill: bill)
                }
                Text(bill.title)
                    .font(Theme.font(22, .bold, relativeTo: .title3))
                    .tracking(-0.22)
                    .foregroundStyle(Theme.ink)
                    // Three lines, except at the accessibility text sizes, where that would cut most names short.
                    .lineLimit(typeSize.isAccessibilitySize ? nil : 3)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.top, 14)
                    .accessibilityAddTraits(.isHeader)
                SummaryView(
                    bill: bill,
                    rules: rules,
                    isOpen: openSummaries.contains(key),
                    onToggle: toggleSummary
                )
                ProgressLineView(
                    meter: rules.meter(bill, withPopup: true),
                    title: bill.number,
                    trackerKey: key,
                    tip: activeStation.flatMap { rules.tip(billID: bill.id, station: $0) },
                    activeStation: activeStation,
                    onSelect: select,
                    publishesMarks: bill.twin != nil
                )
                if let twin = bill.twin {
                    CompanionView(
                        cardKey: key,
                        twin: twin,
                        rules: rules,
                        metrics: metrics,
                        isOpen: openCompanions.contains(key),
                        onToggle: toggleCompanion,
                        onShowCard: onShowCard,
                        activeTip: $activeTip
                    )
                }
                HistoryView(
                    latest: rules.latest(bill),
                    hasHistory: rules.hasHistory(bill),
                    history: { rules.history(bill) },
                    isOpen: openHistories.contains(key),
                    onToggle: toggleHistory
                )
            }
            .padding(.top, 12)
            .padding(.bottom, 14)
            .overlayPreferenceValue(LineMarksKey.self) { marks in
                if let twin = bill.twin {
                    CompanionLayoutView(
                        marks: marks,
                        mainKey: key,
                        companionKey: "t:" + key,
                        showsConnector: openCompanions.contains(key) && rules.joinsPartner(twin),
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
        if openCompanions.remove(key) == nil {
            openCompanions.insert(key)
        }
    }

    private func toggleHistory() {
        if openHistories.remove(key) == nil {
            openHistories.insert(key)
        }
    }

    private func toggleSummary() {
        if openSummaries.remove(key) == nil {
            openSummaries.insert(key)
        }
    }

    /// Tapping the showing station again hides its tooltip.
    private func select(_ station: Int) {
        let target = StationTipTarget(cardID: key, billID: bill.id, station: station)
        activeTip = activeTip == target ? nil : target
    }
}
