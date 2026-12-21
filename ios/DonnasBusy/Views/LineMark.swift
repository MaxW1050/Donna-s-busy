import SwiftUI

/// A measured part of a progress line, published up the view tree so a card can place the companion's connector.
struct LineMark {
    enum Part {
        /// The 32 point track with its stations.
        case track
        /// The row of station names.
        case labels
        /// The first station's name ("Introduced"), where the companion row lines up.
        case firstLabel
    }

    /// Which line it belongs to: the bill's id, or "t:" and the companion's id.
    let lineKey: String
    let part: Part
    let bounds: Anchor<CGRect>
}
