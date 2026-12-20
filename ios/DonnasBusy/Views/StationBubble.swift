import DonnaCore

/// What a bubble over a station says: a tooltip or the waiting station's popup.
struct StationBubble: Equatable {
    var station: Int
    var lines: [[Run]]
}
