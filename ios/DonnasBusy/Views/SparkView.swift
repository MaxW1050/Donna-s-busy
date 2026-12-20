import SwiftUI

/// The small glowing spark that rides the front of the line as it fills: 26 by 10 points, white-purple at the core.
struct SparkView: View {
    var body: some View {
        Ellipse()
            .fill(
                RadialGradient(
                    stops: [
                        .init(color: Theme.sparkCore, location: 0),
                        .init(color: Theme.law.opacity(0.7), location: 0.55),
                        .init(color: .clear, location: 1),
                    ],
                    center: .center,
                    startRadius: 0,
                    endRadius: 13
                )
            )
            .frame(width: 26, height: 10)
            .shadow(color: Theme.law.opacity(0.6), radius: 7)
            .allowsHitTesting(false)
    }
}
