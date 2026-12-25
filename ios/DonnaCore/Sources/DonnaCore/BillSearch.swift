import Foundation

/// The site's search (prep(), query() and relevance() in js/app.js): what each bill can be found by, and how well a
/// bill answers what is typed.

/// Lowercase words with a space around each, so " tax " finds a whole word and " tax" the start of one.
/// Apostrophes close up ("women's" is "womens").
private func spaced(_ text: String) -> String {
    " " + text.lowercased().filter { $0 != "'" && $0 != "\u{2019}" }.split { !$0.isLetter && !$0.isNumber }.joined(separator: " ") + " "
}

private func has(_ text: String, _ part: String) -> Bool {
    text.range(of: part, options: .literal) != nil
}

private let amendsTitle = Text.regex(#"(?i)^(a bill )?to amend\b"#)
/// The title is a name: "... Act of 2025".
private let namedTitle = Text.regex(#"(?i)\bact\b,?( of| for fiscal years?)?( [0-9]{4}([-\x{2013}][0-9]{4})?)?( i+)?\.?$"#)

private let skippedInInitials: Set<Substring> = ["a", "an", "and", "for", "in", "of", "on", "the", "to"]

/// " ndaa " for "National Defense Authorization Act ...": the initials up to each "Act" in the title.
private func initials(_ words: String) -> String {
    var letters = "", found = " "
    for word in words.split(separator: " ") where !skippedInInitials.contains(word) {
        letters.append(word.prefix(1).description)
        if word == "act" { found += letters + " " }
    }
    return found
}

/// What is typed, worked out once for every bill it is held against.
struct SearchQuery {
    let text: String
    let code: String
    let isCode: Bool
    let whole: String
    let start: String
    let each: [String]
    let name: String
    let nameStart: String
    /// What a hand-kept common name stands for, spaced, or nil.
    let alias: String?

    init(_ text: String, commonNames: [String: String]) {
        self.text = text
        code = Rules.squash(text)
        isCode = code.range(of: "^[hs][a-z]*[0-9]+$", options: .regularExpression) != nil
        let words = spaced(text).trimmingCharacters(in: .whitespaces)
        whole = " \(words) "
        start = " \(words)"
        each = words.components(separatedBy: " ").map { $0.count == 1 ? " \($0) " : " " + $0 }  // "u.s." is not any u and any s
        name = "|\(words)|"
        nameStart = "|\(words)"
        alias = commonNames[words].map(spaced)
    }
}

/// What one bill can be found by, worked out once per snapshot.
struct SearchText: Sendable {
    private let code: String
    private let digits: String
    private let title: String
    private let words: String
    private let hay: String
    private let all: String
    /// 0 for "To amend ...", 2 for a title that is a name ("... Act of 2025"), 1 for the rest.
    private let kind: Int
    private let acronyms: String
    /// "|farm bill|farm act|", or "" with no nickname.
    private let names: String
    private let step: Int

    init(_ bill: Bill, nicknames: [String]) {
        code = Rules.squash(bill.number)
        digits = String(bill.number.drop { !$0.isNumber })
        title = bill.title.lowercased()
        words = spaced(bill.title)
        let more = [bill.summary, bill.longTitle].compactMap { $0 }.joined(separator: " ")  // what a match ranks lowest in
        hay = "\(bill.number) \(code) \(bill.title) \(more)".lowercased()
        all = words + spaced("\(bill.number) \(code) \(more)").dropFirst()
        kind = Text.matches(bill.title, amendsTitle) ? 0 : Text.matches(bill.title, namedTitle) ? 2 : 1
        acronyms = kind == 0 ? "" : initials(words)
        names = nicknames.isEmpty ? "" : "|" + nicknames.map { spaced($0).trimmingCharacters(in: .whitespaces) }.joined(separator: "|") + "|"
        step = Rules.stepOf(bill)
    }

    /// 0 is no match. Its own number comes first, then numbers that start that way. Then, in this order: how it
    /// matched (its title holds what a common name stands for; a name it goes by or whole words of its title; the
    /// start of words in the title; letters inside the title; only the summary or long title), named acts before other titles and
    /// "To amend ..." last, and the furthest along.
    func relevance(to want: SearchQuery) -> Int {
        if code == want.code || digits == want.code { return 100 }
        if want.isCode && code.hasPrefix(want.code) { return 99 }
        let typedWords = want.start.count > 1  // not only punctuation
        func hasEach(_ text: String) -> Bool { typedWords && want.each.allSatisfy { has(text, $0) } }
        let match: Int
        if let alias = want.alias, has(words, alias) {
            match = 5
        } else if typedWords && (has(words, want.whole) || has(acronyms, want.whole) || has(names, want.name)) {
            match = 4
        } else if hasEach(words) || (typedWords && has(names, want.nameStart)) {
            match = 3
        } else if has(title, want.text) {
            match = 2
        } else if has(hay, want.text) || (want.isCode && has(hay, want.code)) || hasEach(all)
                    || (want.alias.map { has(all, $0) } ?? false) {
            match = 1
        } else {
            return 0
        }
        return match * 15 + kind * 5 + step
    }
}
