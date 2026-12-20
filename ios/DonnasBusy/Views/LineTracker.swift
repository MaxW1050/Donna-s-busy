import SwiftUI

/// What the progress lines need to know about the list's scrolling: which way it last moved, and which lines are on
/// screen (like `scrollDir` and `onScreen` in js/app.js). A plain class, not observable: changes must not redraw anything.
@MainActor
final class LineTracker {
    /// True while the list last moved down the page (content moving up), which is when a line may play.
    var scrollingDown = true

    /// True once the user has dragged the list. Until then the direction is not trusted (the list may adjust its own
    /// offset when it first lays out) and lines that start on screen play.
    var hasScrolled = false

    private var onScreen: Set<String> = []

    func isOnScreen(_ key: String) -> Bool {
        onScreen.contains(key)
    }

    func enter(_ key: String) {
        onScreen.insert(key)
    }

    func leave(_ key: String) {
        onScreen.remove(key)
    }
}

extension EnvironmentValues {
    /// Nil outside the list, where lines are simply drawn finished.
    @Entry var lineTracker: LineTracker? = nil
}
