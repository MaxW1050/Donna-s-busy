import DonnaCore
import SwiftUI

/// The names under the stations. The reached one is bold, earlier ones are bright, the rest muted.
struct LineLabelsView: View {
    let stations: [Station]

    var body: some View {
        HStack(spacing: 0) {
            ForEach(stations.indices, id: \.self) { index in
                let station = stations[index]
                Text(station.label)
                    .font(Theme.font(11, station.labelCurrent ? .bold : .medium, relativeTo: .caption2))
                    .foregroundStyle(station.labelDone ? Theme.ink : Theme.muted)
                    .lineLimit(1)
                    .minimumScaleFactor(0.6)
                    .frame(maxWidth: .infinity)
            }
        }
    }
}
