import Foundation

/// Where a progress line is in its scroll-in.
enum LinePhase: Equatable {
    /// Waiting below the screen: drawn empty.
    case armed
    /// Playing since the given time.
    case playing(since: Date)
    /// Drawn complete.
    case finished

    var isPlaying: Bool {
        if case .playing = self { true } else { false }
    }
}
