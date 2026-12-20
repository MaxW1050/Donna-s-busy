import SwiftUI

/// What the companion row needs to know about the card's own line.
struct CompanionMetrics: Equatable {
    /// How far in the "Introduced" label starts, so the row lines up with it.
    var inset: CGFloat = 0
    /// The width of the card's line.
    var trackWidth: CGFloat = 0
}
