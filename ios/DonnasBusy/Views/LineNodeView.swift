import DonnaCore
import SwiftUI

/// One station on the progress line. The box is 26 points so the waiting station's halo has room.
struct LineNodeView: View {
    let station: Station
    /// The line's color: purple in progress, green once signed, red once finally failed.
    let tone: Color

    var body: some View {
        ZStack {
            if let ring {
                Circle()
                    .fill(ring.opacity(0.28))
                    .frame(width: 26, height: 26)
            }
            Circle()
                .fill(fill)
                .frame(width: 14, height: 14)
                .overlay {
                    Circle().strokeBorder(border, lineWidth: 3)
                }
        }
        .frame(width: 26, height: 26)
    }

    /// The color of the halo around a waiting or stopped-but-not-final station.
    private var ring: Color? {
        switch station.state {
        case .wait: Theme.law
        case .stop: Theme.session
        default: nil
        }
    }

    private var fill: Color {
        switch station.state {
        case .pending: Theme.surface
        case .done, .stopDead: tone
        case .wait, .stop: Theme.bg
        }
    }

    private var border: Color {
        switch station.state {
        case .pending: Theme.track
        case .done, .stopDead: tone
        case .wait: Theme.law
        case .stop: Theme.session
        }
    }
}
