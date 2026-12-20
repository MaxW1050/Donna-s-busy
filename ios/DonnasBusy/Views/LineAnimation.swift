import DonnaCore
import SwiftUI

/// Decides which frame of the scroll-in a line shows, given its phase. The frames themselves come from DonnaCore's
/// `LineTimeline`, which is tested on Linux.
struct LineAnimation {
    let timeline: LineTimeline
    let phase: LinePhase
    let reduceMotion: Bool
    /// Idle pulses stop while the line is off screen.
    var onScreen = true

    /// The frame to draw at `date`. With Reduce Motion everything is drawn finished.
    func frame(at date: Date) -> LineFrame {
        if reduceMotion { return timeline.finished }
        switch phase {
        case .armed:
            return timeline.armed
        case .playing(let start):
            return timeline.frame(at: date.timeIntervalSince(start))
        case .finished:
            return timeline.finished
        }
    }

    /// Which stations pulse: the waiting ones, once the line has settled. None with Reduce Motion.
    var pulses: [Bool] {
        let settled = !reduceMotion && onScreen && phase == .finished
        return timeline.pulses.map { $0 && settled }
    }

    /// The phase after a line becomes visible or leaves the screen (js/app.js `lineObserver`).
    /// A line that comes into view while the list moves down plays; one that arrives from above is drawn finished.
    /// One that leaves through the top stays finished; one that leaves through the bottom is armed again.
    static func phase(afterVisibility visible: Bool, current: LinePhase, scrollingDown: Bool, now: Date) -> LinePhase {
        if visible {
            guard current == .armed else { return current }
            return scrollingDown ? .playing(since: now) : .finished
        }
        return scrollingDown ? .finished : .armed
    }
}
