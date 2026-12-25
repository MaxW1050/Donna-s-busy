import SwiftUI

/// A small picture of a bill's line in one color, for the info sheet: a filled station, the line, and the last
/// station as the list draws it (filled, a ring, or a dashed stop).
struct MiniLine: View {
    enum End {
        case filled, ring, dashed
    }

    let color: Color
    var end = End.filled

    var body: some View {
        HStack(spacing: 0) {
            Circle().fill(color).frame(width: 12, height: 12)
            Rectangle().fill(color).frame(width: 34, height: 3)
            switch end {
            case .filled:
                Circle().fill(color).frame(width: 12, height: 12)
            case .ring:
                Circle().strokeBorder(color, lineWidth: 3).frame(width: 14, height: 14)
            case .dashed:
                Circle().strokeBorder(color, style: StrokeStyle(lineWidth: 2, dash: [3, 2])).frame(width: 14, height: 14)
            }
        }
        .accessibilityHidden(true)
    }
}
