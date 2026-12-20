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
    /// A companion's line has no President station: its connector leaves from that column instead.
    let hidesLastStation: Bool

    private var visibleStationIndices: Range<Int> {
        0..<(hidesLastStation ? max(meter.stations.count - 1, 0) : meter.stations.count)
    }

    var body: some View {
        let stationCount = CGFloat(meter.stations.count)
        let tone = Theme.tone(for: meter.outcome, mix: frame.toneMix)
        let fullFill = width * CGFloat(max(meter.reach, 0)) / stationCount
        ZStack(alignment: .topLeading) {
            Capsule()
                .fill(Theme.track)
                .frame(width: width * 0.8, height: 4)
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
