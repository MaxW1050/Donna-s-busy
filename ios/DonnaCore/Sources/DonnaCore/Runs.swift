import Foundation

/// A piece of text with the styling the page gives it: a member's party color, bold, or the orange "In session".
public struct Run: Equatable, Hashable, Sendable {
    public var text: String
    public var party: Party?
    public var bold: Bool
    public var live: Bool

    public init(text: String, party: Party? = nil, bold: Bool = false, live: Bool = false) {
        self.text = text
        self.party = party
        self.bold = bold
        self.live = live
    }
}

/// Joins neighbouring runs with the same styling and drops empty ones, as the golden recorder does.
func merged(_ runs: [Run]) -> [Run] {
    var out: [Run] = []
    for run in runs where !run.text.isEmpty {
        if let last = out.last, last.party == run.party, last.bold == run.bold, last.live == run.live {
            out[out.count - 1].text += run.text
        } else {
            out.append(run)
        }
    }
    return out
}

/// Text helpers built on `NSRegularExpression`, because the page's rules use lookbehind and JavaScript-style
/// "first match only" replacement.
enum Text {
    static func regex(_ pattern: String) -> NSRegularExpression {
        do {
            return try NSRegularExpression(pattern: pattern)
        } catch {
            fatalError("Bad regular expression \(pattern): \(error)")
        }
    }

    static func fullRange(_ s: String) -> NSRange {
        NSRange(location: 0, length: (s as NSString).length)
    }

    static func matches(_ s: String, _ re: NSRegularExpression) -> Bool {
        re.firstMatch(in: s, range: fullRange(s)) != nil
    }

    /// `s.replace(/re/, template)` without the `g` flag: only the first match.
    static func replaceFirst(_ s: String, _ re: NSRegularExpression, _ template: String) -> String {
        guard let match = re.firstMatch(in: s, range: fullRange(s)) else { return s }
        let replacement = re.replacementString(for: match, in: s, offset: 0, template: template)
        return (s as NSString).replacingCharacters(in: match.range, with: replacement)
    }

    /// `s.replace(/re/g, template)`.
    static func replaceAll(_ s: String, _ re: NSRegularExpression, _ template: String) -> String {
        re.stringByReplacingMatches(in: s, range: fullRange(s), withTemplate: template)
    }

    /// `s.split(/re/)` for a regex without capture groups.
    static func split(_ s: String, _ re: NSRegularExpression) -> [String] {
        let ns = s as NSString
        var parts: [String] = []
        var start = 0
        for match in re.matches(in: s, range: fullRange(s)) {
            parts.append(ns.substring(with: NSRange(location: start, length: match.range.location - start)))
            start = match.range.location + match.range.length
        }
        parts.append(ns.substring(from: start))
        return parts
    }

    /// Text as the page shows it: U+202F (which the recorder normalizes) becomes a no-break space.
    static func normalized(_ s: String) -> String {
        s.contains("\u{202F}") ? s.replacing("\u{202F}", with: "\u{00A0}") : s
    }

    /// `s.replace(/\s+$/, "")`
    static func trimTrailingSpace(_ s: String) -> String {
        replaceFirst(s, regex(#"\s+\z"#), "")
    }
}
