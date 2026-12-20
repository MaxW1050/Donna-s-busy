import DonnaCore
import SwiftUI

/// A bill's progress line: five stations, the fill up to where it has got, labels, and the bubble over the
/// waiting station. Tapping a station with something to say asks the parent to show its tooltip.
/// This version is static; the scroll-in animation (Task 9) goes in `LineBarView` and `LineNodeView`.
struct ProgressLineView: View {
    let meter: MeterModel
    /// The bill's number, for VoiceOver ("H.R. 185 progress").
    let title: String
    /// The tooltip for `activeStation`, when one is showing on this line.
    let tip: [[Run]]?
    let activeStation: Int?
    let onSelect: (Int) -> Void

    /// A tooltip replaces the default popup while it shows.
    private var bubble: StationBubble? {
        if let activeStation, let tip {
            return StationBubble(station: activeStation, lines: tip)
        }
        if let popup = meter.popup {
            return StationBubble(station: popup.station, lines: [popup.runs])
        }
        return nil
    }

    private var spokenStatus: String {
        guard let popup = meter.popup else { return meter.stageName }
        return meter.stageName + ". " + popup.runs.map(\.text).joined()
    }

    var body: some View {
        VStack(spacing: 6) {
            LineTrackView(meter: meter, bubble: bubble)
                .accessibilityHidden(true)
            LineLabelsView(stations: meter.stations)
                .accessibilityHidden(true)
        }
        .overlay {
            StationHitsView(stations: meter.stations, onSelect: onSelect)
        }
        // Room above the line for the popup, as the site leaves.
        .padding(.top, meter.popup == nil ? 22 : 56)
        .accessibilityElement(children: .contain)
        .accessibilityLabel("\(title) progress")
        .accessibilityValue(spokenStatus)
    }
}
