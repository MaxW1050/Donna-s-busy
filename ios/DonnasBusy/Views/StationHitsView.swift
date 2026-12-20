import DonnaCore
import SwiftUI

/// Five equal tap areas laid over the line and its labels.
struct StationHitsView: View {
    let stations: [Station]
    /// A companion's line has no President station to tap.
    let hidesLast: Bool
    let onSelect: (Int) -> Void

    var body: some View {
        HStack(spacing: 0) {
            ForEach(stations.indices, id: \.self) { index in
                if hidesLast && index == stations.count - 1 {
                    Color.clear.accessibilityHidden(true)
                } else {
                    StationHitView(station: stations[index]) {
                        onSelect(index)
                    }
                }
            }
        }
    }
}
