import DonnaCore
import SwiftUI

/// The dark rounded bubble the site uses for a station's tooltip and for the popup over the waiting station.
struct StationTip: View {
    let lines: [[Run]]
    var muted = false

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            ForEach(lines.indices, id: \.self) { index in
                RunsText(runs: lines[index], size: 13, textStyle: .footnote)
            }
        }
        .lineSpacing(2.5)
        .foregroundStyle(muted ? Theme.muted : .white)
        .multilineTextAlignment(.leading)
        .fixedSize(horizontal: false, vertical: true)
        .padding(.horizontal, 10)
        .padding(.vertical, 6)
        .background(Theme.tipBackground, in: .rect(cornerRadius: 8))
        .overlay {
            RoundedRectangle(cornerRadius: 8).strokeBorder(Theme.tipBorder, lineWidth: 1)
        }
        .shadow(color: .black.opacity(0.25), radius: 10, y: 6)
    }
}
