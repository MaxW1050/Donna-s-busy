import DonnaCore
import SwiftUI

/// The track, the colored fill up to where the bill has got, and the five stations. 32 points tall.
struct LineBarView: View {
    let meter: MeterModel
    let width: CGFloat

    private var tone: Color {
        switch meter.outcome {
        case .ok: Theme.ok
        case .bad: Theme.bad
        case .none: Theme.law
        }
    }

    var body: some View {
        let stationCount = CGFloat(meter.stations.count)
        ZStack(alignment: .topLeading) {
            Capsule()
                .fill(Theme.track)
                .frame(width: width * 0.8, height: 4)
                .offset(x: width * 0.1, y: 14)
            Capsule()
                .fill(tone)
                .frame(width: width * CGFloat(max(meter.reach, 0)) / stationCount, height: 4)
                .offset(x: width * 0.1, y: 14)
            ForEach(meter.stations.indices, id: \.self) { index in
                LineNodeView(station: meter.stations[index], tone: tone)
                    .offset(x: width * (CGFloat(index) + 0.5) / stationCount - 13, y: 3)
            }
        }
        .frame(width: width, height: 32, alignment: .topLeading)
    }
}
