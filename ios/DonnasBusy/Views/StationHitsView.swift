import DonnaCore
import SwiftUI

/// Five equal tap areas laid over the line and its labels.
struct StationHitsView: View {
    let stations: [Station]
    let onSelect: (Int) -> Void

    var body: some View {
        HStack(spacing: 0) {
            ForEach(stations.indices, id: \.self) { index in
                StationHitView(station: stations[index]) {
                    onSelect(index)
                }
            }
        }
    }
}
