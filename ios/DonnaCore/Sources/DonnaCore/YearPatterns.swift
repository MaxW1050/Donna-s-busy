import Foundation

/// The two patterns that drop the current year from a date ("Dec 11, 2026" becomes "Dec 11"). They depend on the
/// year, so they are compiled once per year and shared.
final class YearPatterns: @unchecked Sendable {
    /// ", 2026" at the very end of a sentence.
    let atEnd: NSRegularExpression
    /// ", 2026" right before a full stop.
    let beforeDot: NSRegularExpression

    private init(year: String) {
        atEnd = Text.regex(", \(year)\\z")
        beforeDot = Text.regex(", \(year)(?=\\.)")
    }

    private static let lock = NSLock()
    nonisolated(unsafe) private static var cache: [String: YearPatterns] = [:]

    static func forYear(_ year: String) -> YearPatterns {
        lock.lock()
        defer { lock.unlock() }
        if let known = cache[year] { return known }
        let made = YearPatterns(year: year)
        cache[year] = made
        return made
    }
}
