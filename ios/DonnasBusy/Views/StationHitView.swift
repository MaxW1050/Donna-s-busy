import DonnaCore
import SwiftUI

/// The tap area over one station and its label. Only a station with something to say is a button.
struct StationHitView: View {
    let station: Station
    let action: () -> Void

    var body: some View {
        if station.hasTip {
            Button(action: action) {
                Color.clear.contentShape(.rect)
            }
            .buttonStyle(.plain)
            .accessibilityLabel(station.a11y)
            .accessibilityHint("Shows what happened here")
        } else {
            Color.clear
                .accessibilityElement()
                .accessibilityLabel(station.a11y)
        }
    }
}
