import SwiftUI

/// The idle pulse of a waiting station: a thin ring that grows to 2.4 times its size while fading out over 2.4 seconds,
/// and starts again at once (the site's two rings, half a cycle apart, make exactly this).
struct PulseRingView: View {
    let color: Color

    @State private var grown = false

    var body: some View {
        Circle()
            .strokeBorder(color, lineWidth: 2)
            .frame(width: 20, height: 20)
            .scaleEffect(grown ? 2.4 : 1)
            .opacity(grown ? 0 : 0.6)
            .onAppear {
                withAnimation(.easeOut(duration: 2.4).repeatForever(autoreverses: false)) {
                    grown = true
                }
            }
            .accessibilityHidden(true)
    }
}
