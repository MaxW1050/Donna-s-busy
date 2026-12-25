import DonnaCore
import SwiftUI

/// A bill's companion in the other chamber: the toggle row under the card's line and, when open, the companion's own
/// line below it. (The connector between the two lines is drawn by `CompanionLayoutView` over the whole card.)
struct CompanionView: View {
    /// The card's own key: the bill's id, with a suffix on its second card.
    let cardKey: String
    let twin: Bill
    let rules: Rules
    let metrics: CompanionMetrics
    let isOpen: Bool
    let onToggle: () -> Void
    let onShowCard: (String) -> Void
    @Binding var activeTip: StationTipTarget?

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    /// The station of the companion's line whose tooltip is showing, if any.
    private var activeStation: Int? {
        guard let activeTip, activeTip.cardID == cardKey, activeTip.billID == twin.id else { return nil }
        return activeTip.station
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            CompanionRow(
                twin: twin,
                isOpen: isOpen,
                isTracked: rules.isTracked(twin.id),
                metrics: metrics,
                onToggle: toggle,
                onShowCard: showCard
            )
            if isOpen {
                // The tooltips come from the tracked bill's full record when the companion has one; the line itself
                // is drawn from the slim companion, as the site does.
                ProgressLineView(
                    meter: rules.meter(twin, withPopup: true, isCompanion: true),
                    title: twin.number,
                    trackerKey: "t:" + cardKey,
                    tip: activeStation.flatMap { rules.tip(billID: twin.id, station: $0) },
                    activeStation: activeStation,
                    onSelect: select,
                    isCompanion: true,
                    publishesMarks: true
                )
            }
        }
    }

    private func toggle() {
        withAnimation(reduceMotion ? nil : .easeOut(duration: 0.2)) {
            onToggle()
        }
    }

    private func showCard() {
        onShowCard(twin.id)
    }

    private func select(_ station: Int) {
        let target = StationTipTarget(cardID: cardKey, billID: twin.id, station: station)
        activeTip = activeTip == target ? nil : target
    }
}
