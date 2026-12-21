import DonnaCore
import SwiftUI

/// The track, the colored fill up to where the bill has got, the spark, and the five stations. 32 points tall.
struct LineBarView: View {
    let meter: MeterModel
    let width: CGFloat
    let frame: LineFrame
    /// Which stations pulse now (see `LineAnimation.pulsesIdle`).
    let pulses: [Bool]
    let reduceMotion: Bool
    /// The last station drawn. A companion's line has no President station (its connector leaves from that column
    /// instead), and a superseded line ends at its dashed stop.
    let shownThrough: Int

    private var visibleStationIndices: Range<Int> {
        0..<max(min(shownThrough + 1, meter.stations.count), 0)
    }

    var body: some View {
        let stationCount = CGFloat(meter.stations.count)
        let tone = meter.gone ? Theme.gone : Theme.tone(for: meter.outcome, mix: frame.toneMix)
        let fullFill = width * CGFloat(max(meter.reach, 0)) / stationCount
        // The grey track of a superseded line ends at its dashed stop.
        let trackWidth = meter.gone ? width * ((CGFloat(meter.lastStation) + 0.5) / stationCount - 0.1) : width * 0.8
        ZStack(alignment: .topLeading) {
            Capsule()
                .fill(Theme.track)
                .frame(width: trackWidth, height: 4)
                .offset(x: width * 0.1, y: 14)
            Capsule()
                .fill(tone)
                .frame(width: fullFill * frame.fill, height: 4)
                .scaleEffect(x: 1, y: 1 + 0.6 * frame.swell, anchor: .center)
                .shadow(color: tone.opacity(frame.swell), radius: 4)
                .offset(x: width * 0.1, y: 14)
            if frame.sparkOpacity > 0 {
                SparkView()
                    .opacity(frame.sparkOpacity)
                    .offset(x: width * 0.1 + fullFill * frame.sparkPosition - 13, y: 11)
            }
            ForEach(visibleStationIndices, id: \.self) { index in
                LineNodeView(
                    station: meter.stations[index],
                    tone: tone,
                    node: frame.nodes[index],
                    pulses: pulses[index],
                    showsStaticRing: reduceMotion
                )
                .offset(x: width * (CGFloat(index) + 0.5) / stationCount - 13, y: 3)
            }
        }
        .frame(width: width, height: 32, alignment: .topLeading)
    }
}
