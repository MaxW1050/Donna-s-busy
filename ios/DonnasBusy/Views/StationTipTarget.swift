import Foundation

/// The station whose tooltip is showing. Only one tooltip shows at a time, in the whole list.
struct StationTipTarget: Equatable {
    /// The card the line sits in.
    var cardID: String
    /// The bill the line draws: the card's own bill, or (later) its companion.
    var billID: String
    var station: Int
}
