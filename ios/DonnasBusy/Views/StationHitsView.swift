import DonnaCore
import SwiftUI

/// Five equal tap areas laid over the line and its labels.
struct StationHitsView: View {
    let stations: [Station]
    /// Stations after this one have nothing to tap: a companion's line has no President station, and a superseded
    /// line ends at its dashed stop.
    let shownThrough: Int
    let onSelect: (Int) -> Void

    var body: some View {
        HStack(spacing: 0) {
            ForEach(stations.indices, id: \.self) { index in
                if index > shownThrough {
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
