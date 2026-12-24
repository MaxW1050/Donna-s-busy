import DonnaCore

/// What a bubble over a station says: a tooltip or the waiting station's popup.
struct StationBubble: Equatable {
    var station: Int
    var lines: [[Run]]
    /// An expired line's popup is as quiet as the line.
    var muted = false
}
