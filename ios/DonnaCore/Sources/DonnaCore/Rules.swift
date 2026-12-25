import Foundation

public enum StationState: Equatable, Sendable {
    /// `goneStop` is the dashed stop that ends a superseded bill's line: the first station it never reached.
    /// `stalled` is a waiting station whose latest floor vote lost: an orange ring instead of a purple one.
    case pending, done, wait, stalled, stop, stopDead, goneStop
}

public struct Station: Equatable, Sendable {
    public var state: StationState
    public var final: Bool
    public var label: String
    public var labelDone: Bool
    public var labelCurrent: Bool
    public var hasTip: Bool
    public var a11y: String
    /// How far along the line (0...1) the line has to be drawn before this station lights up.
    public var at: Double
}

public struct Popup: Equatable, Sendable {
    public var station: Int
    public var runs: [Run]
}

public enum Outcome: Equatable, Sendable {
    /// `veto` is a veto Congress can still override: the whole line turns orange, as it is not final yet.
    case none, ok, bad, veto
}

/// Everything needed to draw one bill's progress line (`meter()` in js/app.js).
public struct MeterModel: Equatable, Sendable {
    public var step: Int
    public var reach: Int
    public var percent: Int
    public var outcome: Outcome
    public var stageName: String
    public var stations: [Station]
    public var popup: Popup?
    /// Seconds the scroll-in fill takes.
    public var duration: Double
    /// True once the bill's partner has become law: the line is grey and ends at its dashed stop.
    public var gone: Bool
    /// The last station drawn. Always the President station, except on a superseded line, which ends at its dashed stop.
    public var lastStation: Int
    /// A partner's line whose President station is replaced by the line that joins it to its bill's. True only while
    /// both bills are active: otherwise nothing joins, and the partner's line keeps its own President station.
    public var joinsPartner: Bool

    /// The stations the line actually draws (`stations` always holds all five).
    public var drawnStations: ArraySlice<Station> {
        stations.prefix(lastStation + 1)
    }
}

/// A dated line of text with an optional source link: one entry of a bill's history, or its latest update.
/// `date` is already formatted for display ("Dec 3, 2026").
public struct HistoryItem: Equatable, Sendable {
    public var date: String
    public var runs: [Run]
    public var source: Source?
    /// Reported by the news and not yet in the official record: shown in orange.
    public var unofficial = false
}

public struct TallyPart: Equatable, Sendable {
    public var key: String
    public var count: Int
    public var label: String
}

public struct Tally: Equatable, Sendable {
    public var total: Int
    /// The counts cover every bill in Congress, not just those the app has loaded.
    public var whole: Bool
    public var parts: [TallyPart]
}

/// The page's display rules, ported from js/app.js. Build one per snapshot and clock reading.
public struct Rules: Sendable {
    public let snapshot: Snapshot
    public let now: Date

    private let byID: [String: Bill]
    /// The bill each bill is paired with: a tracked bill's own twin, and the tracked bill for a twin with no card.
    private let partners: [String: Bill]
    private let trackedIDs: Set<String>
    private let otherByID: [String: Bill]
    private let members: [Member]
    private let searchTexts: [SearchText]
    private let yearPatterns: YearPatterns

    private struct Member: Sendable {
        let regex: NSRegularExpression
        let party: Party
        let name: String
    }

    /// The stage an official vote in this chamber would move the bill to, or nil if the bill is not waiting on it.
    private static func waitingStage(_ bill: Bill, chamber: String) -> String? {
        let station = chamber.lowercased() == bill.origin ? "first" : "second"
        let ready = station == "first" ? bill.stage == "introduced" || bill.stage == "committee" : bill.stage == "first"
        return ready && bill.vetoed != true && bill.rejected != true ? station : nil
    }

    /// An official passage vote moves the line without waiting for Congress.gov. News never does.
    private static func applying(_ results: [LiveResult], to bill: Bill) -> Bill {
        var bill = bill
        for result in results where result.passed && result.bill == bill.id {
            guard let station = waitingStage(bill, chamber: result.chamber) else { continue }
            bill.stage = station
            bill.stalled = nil  // it passed, so the vote it had lost no longer stands in its way
            bill.tips[station] = result.note
        }
        return bill
    }

    /// Numbers start over each Congress; an entry without one is of the first Congress tracked.
    static let firstCongress = 119

    private static func congress(of bill: Bill) -> Int {
        bill.congress ?? firstCongress
    }

    static func ordinal(_ n: Int) -> String {
        let suffix = n % 100 > 10 && n % 100 < 14 ? "th" : [1: "st", 2: "nd", 3: "rd"][n % 10] ?? "th"
        return "\(n)\(suffix)"
    }

    /// The Congresses whose bills are shown, oldest first. With more than one, each card has to name its own.
    private let shownCongresses: [Int]

    /// `others` are bills not on the page, shown under "Recently moved": they are looked up, never listed or searched.
    public init(snapshot original: Snapshot, others: [Bill] = [], now: Date) {
        var snapshot = original
        // A companion is always of the same Congress as its bill.
        func paired(_ bill: Bill) -> Bill {
            var bill = bill
            if var twin = bill.twin {
                twin.congress = Rules.congress(of: bill)
                bill.twin = twin
            }
            return bill
        }
        snapshot.tracker.bills = snapshot.tracker.bills.map(paired)
        // A copy read earlier of a bill that is on the page by now would be older than the page's.
        let onPage = Set(snapshot.tracker.bills.map(\.id))
        let others = others.filter { !onPage.contains($0.id) }.map(paired)
        if let results = snapshot.live?.results, !results.isEmpty {
            snapshot.tracker.bills = snapshot.tracker.bills.map { Rules.applying(results, to: $0) }
        }
        self.snapshot = snapshot
        self.now = now
        let bills = snapshot.tracker.bills
        let everyBill = bills + others
        let congresses = Set(everyBill.map(Rules.congress(of:)) + (snapshot.tracker.congresses ?? [])).sorted()
        shownCongresses = congresses.isEmpty ? [Rules.firstCongress] : congresses

        var map: [String: Bill] = [:]
        for bill in everyBill { map[bill.id] = bill }
        for bill in everyBill {
            if let twin = bill.twin, map[twin.id] == nil { map[twin.id] = twin }
        }
        byID = map
        otherByID = Dictionary(others.map { ($0.id, $0) }, uniquingKeysWith: { _, last in last })
        var pairs: [String: Bill] = [:]
        for bill in everyBill { if let twin = bill.twin { pairs[bill.id] = twin } }
        for bill in everyBill { if let twin = bill.twin, pairs[twin.id] == nil { pairs[twin.id] = bill } }
        partners = pairs
        trackedIDs = Set(bills.map(\.id))

        // Every "Rep. Name (R-ST)" in the data (bills and their twins) teaches a member's party.
        var party: [String: Party] = [:]
        var corpus: [String] = []
        for bill in everyBill {
            Rules.collectStrings(bill, into: &corpus)
            if let twin = bill.twin { Rules.collectStrings(twin, into: &corpus) }
        }
        let text = corpus.joined(separator: "\"")
        for match in Patterns.who.matches(in: text, range: Text.fullRange(text)) {
            let ns = text as NSString
            let name = ns.substring(with: match.range(at: 1))
            if let p = Party(rawValue: ns.substring(with: match.range(at: 2)).lowercased()) { party[name] = p }
        }
        members = party.keys.sorted { $0.count != $1.count ? $0.count > $1.count : $0 < $1 }.map { name in
            Member(
                regex: Text.regex(#"\b(Rep\.|Sen\.|Del\.) "# + NSRegularExpression.escapedPattern(for: name)),
                party: party[name] ?? .r,
                name: name
            )
        }

        let nicknames = snapshot.names?.bills ?? [:]
        searchTexts = bills.map { SearchText($0, nicknames: nicknames[$0.id]?.names ?? []) }

        yearPatterns = YearPatterns.forYear(String(Rules.easternCalendar.component(.year, from: now)))
    }

    private static func collectStrings(_ bill: Bill, into out: inout [String]) {
        out.append(bill.number)
        out.append(bill.title)
        if let s = bill.summary { out.append(s) }
        if let s = bill.next { out.append(s) }
        if let s = bill.status { out.append(s) }
        out.append(contentsOf: bill.tips.values)
        out.append(contentsOf: bill.events.map(\.text))
    }

    // MARK: Lookups

    public func bill(id: String) -> Bill? { byID[id] }

    public func isTracked(_ id: String) -> Bool { trackedIDs.contains(id) }

    /// A bill of a "Recently moved" group: the page's own, or one from the full list.
    func movedBill(_ id: String) -> Bill? {
        trackedIDs.contains(id) ? byID[id] : otherByID[id]
    }

    /// Who held a chamber or the presidency in the newest Congress the site reads.
    func sittingParty(_ actor: MovedActor) -> Party? {
        let congress = max(Rules.firstCongress, snapshot.tracker.congresses?.max() ?? 0)
        return Rules.controlParty(actor.title, congress: congress)
    }

    /// A bill is superseded once its partner has been presented to the President or has become law. Both chambers have
    /// then passed identical text, so there is nothing left to vote on, and a veto would be fought on the vetoed bill,
    /// not its twin. Its line is drawn grey and ends at the first station it never reached. Nothing in the data says a
    /// chamber has quietly given up on a bill, so that is never guessed. A bill that is itself on the President's desk
    /// is never grey.
    public func isSuperseded(_ bill: Bill) -> Bool {
        guard let partner = partners[bill.id] else { return false }
        return (partner.stage == "law" || partner.presented == true)
            && bill.stage != "law" && bill.presented != true && bill.rejected != true && bill.vetoed != true
    }

    private static func endYear(_ congress: Int) -> Int {
        1789 + 2 * congress
    }

    private func hasEnded(_ bill: Bill) -> Bool {
        hasEnded(congress: Rules.congress(of: bill))
    }

    /// A Congress ends at noon Eastern on January 3 of the year its successor begins.
    private func hasEnded(congress: Int) -> Bool {
        let end = DateComponents(year: Rules.endYear(congress), month: 1, day: 3, hour: 12)
        return Rules.easternCalendar.date(from: end).map { now >= $0 } ?? false
    }

    /// A simple resolution is finished once its own chamber agrees to it: there is nothing further for it to become.
    private func isAgreedResolution(_ bill: Bill) -> Bool {
        (bill.number.hasPrefix("H.Res.") || bill.number.hasPrefix("S.Res."))
            && bill.stage != "introduced" && bill.stage != "committee"
    }

    /// Its Congress ended with the bill still in Congress. One that is cleared for or on the President's desk can still
    /// be signed, and one voted down or vetoed already says how it ended. Grey, like a superseded bill.
    public func isExpired(_ bill: Bill) -> Bool {
        hasEnded(bill) && bill.stage != "law" && bill.cleared != true && bill.presented != true
            && bill.rejected != true && bill.vetoed != true && !isAgreedResolution(bill) && !isSuperseded(bill)
    }

    private func expiredText(_ bill: Bill) -> String {
        "Expired when the \(Rules.ordinal(Rules.congress(of: bill))) Congress ended"
    }

    /// "119th Congress" once bills of two Congresses are shown together, otherwise nil.
    public func congressLabel(_ bill: Bill) -> String? {
        shownCongresses.count > 1 ? "\(Rules.ordinal(Rules.congress(of: bill))) Congress" : nil
    }

    /// When each Congress shown ends, or ended, and what that does to its bills.
    public var congressEnds: String {
        shownCongresses.map { congress in
            let name = "The \(Rules.ordinal(congress)) Congress", day = "January 3, \(Rules.endYear(congress))."
            return hasEnded(congress: congress) ? "\(name) ended on \(day) Its bills still in Congress then expired."
                : "\(name) ends on \(day) Bills still in Congress then expire."
        }.joined(separator: " ")
    }

    /// Still in play: not signed, not voted down, not vetoed, and not grey.
    private func isActive(_ bill: Bill) -> Bool {
        bill.stage != "law" && bill.rejected != true && bill.vetoed != true && !isAdopted(bill) && !isSuperseded(bill) && !isExpired(bill)
    }

    /// Whether a partner's line is joined to its bill's President station by a rising line: only while both bills are
    /// active. Otherwise nothing joins, and the partner's line keeps its own President station.
    public func joinsPartner(_ twin: Bill) -> Bool {
        guard let partner = partners[twin.id] else { return false }
        return isActive(twin) && isActive(partner)
    }

    private func supersededText(_ bill: Bill) -> String {
        guard let partner = partners[bill.id] else { return "" }
        let what = partner.stage == "law" ? " became law, "
            : partner.pocketVetoed == true ? " was pocket vetoed, " : " was presented to the President, "
        return "Superseded.\n" + partner.number + what + Rules.formatDate(partner.updated)
    }

    /// True once the companion has reached the President: signed, or waiting there and no longer being prepared.
    public func twinReachedPresident(_ twin: Bill) -> Bool {
        twin.stage == "law" || (twin.stage == "second" && !preparing(twin) && twin.vetoed != true && twin.rejected != true && !isExpired(twin))
    }

    public static func originLabel(_ bill: Bill) -> String {
        bill.origin == "house" ? "House bill" : "Senate bill"
    }

    // MARK: Description and news

    /// Whether Congress.gov has written a description: otherwise there is nothing, or only the sponsor line.
    public static func isDescribed(_ bill: Bill) -> Bool {
        let summary = bill.summary ?? ""
        return !summary.isEmpty && !summary.hasPrefix("Sponsored by ")
    }

    private static func bare(_ text: String) -> String {
        String(text.lowercased().filter { $0.isASCII && ($0.isLetter || $0.isNumber) })
    }

    /// The official long title, shown in place of a missing description unless it only repeats the heading.
    public func longTitle(_ bill: Bill) -> String? {
        guard !Rules.isDescribed(bill), let long = bill.longTitle, !long.isEmpty,
              Rules.bare(long) != Rules.bare(bill.title) else { return nil }
        return long
    }

    /// Up to three headlines for a bill that counts under Media buzz.
    public func headlines(_ bill: Bill) -> [Headline] {
        guard let buzz = snapshot.buzz, (buzz.counts[bill.id] ?? 0) > 0 else { return [] }
        let linked = (buzz.headlines[bill.id] ?? []).filter { $0.url.hasPrefix("https://") || $0.url.hasPrefix("http://") }
        return Array(linked.prefix(3))
    }

    // MARK: Text with member colors

    /// Splits text into runs, coloring each known member's name (never the "Rep." title).
    public func rich(_ text: String) -> [Run] {
        var segments = [Run(text: Text.normalized(text))]
        for member in members {
            var next: [Run] = []
            for segment in segments {
                guard segment.party == nil, !segment.bold else { next.append(segment); continue }
                let ns = segment.text as NSString
                var cursor = 0
                for match in member.regex.matches(in: segment.text, range: Text.fullRange(segment.text)) {
                    let titleRange = match.range(at: 1)
                    next.append(Run(text: ns.substring(with: NSRange(location: cursor, length: titleRange.location + titleRange.length - cursor)) + " "))
                    next.append(Run(text: member.name, party: member.party))
                    cursor = match.range.location + match.range.length
                }
                next.append(Run(text: ns.substring(from: cursor)))
            }
            segments = next
        }
        return merged(segments)
    }

    // MARK: Dates

    static let eastern = TimeZone(identifier: "America/New_York") ?? .gmt
    private static let months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    /// "2026-12-03" becomes "Dec 3, 2026".
    public static func formatDate(_ iso: String) -> String {
        let parts = iso.split(separator: "-", omittingEmptySubsequences: false)
        guard parts.count == 3, parts[0].count == 4,
              let year = Int(parts[0]), let month = Int(parts[1]), let day = Int(parts[2]),
              (1...12).contains(month), (1...31).contains(day)
        else { return "Invalid Date" }
        return "\(months[month - 1]) \(day), \(year)"
    }

    /// The calendar day in Eastern time, as "2026-12-30".
    static func easternDay(_ date: Date) -> String {
        let parts = easternCalendar.dateComponents([.year, .month, .day], from: date)
        return String(format: "%04d-%02d-%02d", parts.year ?? 0, parts.month ?? 0, parts.day ?? 0)
    }

    /// Reads a date the way JavaScript's `new Date(string)` would for the shapes the pipelines write.
    static func parseDate(_ text: String) -> Date? {
        if let date = internetFormatter.date(from: text) { return date }
        if let date = fractionalFormatter.date(from: text) { return date }
        return localFormatters.lazy.compactMap { $0.date(from: text) }.first
    }

    // Formatters are expensive to make, so they are made once. They are only used to read, which is safe from any thread.
    private static let internetFormatter: ISO8601DateFormatter = {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime]
        return formatter
    }()

    private static let fractionalFormatter: ISO8601DateFormatter = {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return formatter
    }()

    /// Dates with no offset: Eastern time, except a bare date, which JavaScript reads as UTC.
    private static let localFormatters: [DateFormatter] = [
        ("yyyy-MM-dd'T'HH:mm:ss", eastern), ("yyyy-MM-dd'T'HH:mm", eastern), ("yyyy-MM-dd", TimeZone.gmt),
    ].map { format, zone in
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = zone
        formatter.dateFormat = format
        return formatter
    }

    static let easternCalendar: Calendar = {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = eastern
        return calendar
    }()

    /// "Dec 18, 2 PM ET", with no-break spaces so it stays on one line.
    static func etText(_ date: Date) -> String {
        let c = easternCalendar.dateComponents([.month, .day, .hour, .minute], from: date)
        let hour = c.hour ?? 0
        let clock = (hour % 12 == 0 ? 12 : hour % 12).formatted(.number.grouping(.never))
        let minute = c.minute ?? 0
        let time = minute == 0 ? clock : "\(clock):\(minute < 10 ? "0" : "")\(minute)"
        let text = "\(months[(c.month ?? 1) - 1]) \(c.day ?? 1), \(time) \(hour < 12 ? "AM" : "PM") ET"
        return text.replacing(" ", with: "\u{00A0}")
    }

    // MARK: Stages and tooltips

    private enum Patterns {
        static let who = Text.regex(#"\b(?:Rep|Sen|Del)\.\s+([A-Z][A-Za-z.'\u2019 -]*?)\s+\(([RD])-[A-Z]{2}\)"#)
        static let glue = Text.regex(#"\b([A-Z][a-z]{2}) (\d{1,2})\b"#)
        static let signed = Text.regex(#"signed the bill\. It became "#)
        static let sentenceBreak = Text.regex(#"(?<=\.)\s+(?=[A-Z])"#)
        static let trailingDot = Text.regex(#"\.\z"#)
        static let committee = Text.regex(#"^Committee voted to report the bill"#)
        static let theBill = Text.regex(#" the bill"#)
        static let amendment = Text.regex(#" with(?:out)? (?:an? )?amendment"#)
        static let chamberAmendment = Text.regex(#" the (Senate|House) amendment"#)
        static let tally = Text.regex(#", (\d+-\d+)"#)
        static let introducedBy = Text.regex(#"^Introduced in the (?:House|Senate) by "#)
        static let member = Text.regex(#"^(Rep|Sen|Del)\."#)
        static let skipped = Text.regex(#"^Skipped\.\s*"#)
        static let chamberWord = Text.regex(#"^(House|Senate)\b([\s\S]*)$"#)
        static let tipWord = Text.regex(#"^(House|Senate|President)\b([\s\S]*)$"#)
    }

    static func stepOf(_ bill: Bill) -> Int {
        (Stage(key: bill.stage)?.rawValue).map { $0 + 1 } ?? 0
    }

    private func percentValue(_ bill: Bill) -> Double {
        Double(Rules.stepOf(bill)) / Double(Stage.allCases.count) * 100
    }

    /// A concurrent resolution never goes to the President: once both chambers have passed it, it is finished.
    private func isConcurrent(_ bill: Bill) -> Bool {
        bill.number.hasPrefix("H.Con.Res.") || bill.number.hasPrefix("S.Con.Res.")
    }

    private func isAdopted(_ bill: Bill) -> Bool {
        isConcurrent(bill) && bill.cleared == true
    }

    private func preparing(_ bill: Bill) -> Bool {
        bill.cleared == true && bill.presented != true && !isConcurrent(bill)
    }

    private func stageLabel(_ key: String, origin: String, cleared: Bool) -> String {
        let first = origin == "house" ? "House" : "Senate"
        let second = origin == "house" ? "Senate" : "House"
        return switch key {
        case "introduced": "Introduced"
        case "committee": "Reported by committee"
        case "first": "Passed the \(first)"
        case "second": cleared ? "Cleared for the President" : "Passed the \(second)"
        default: "Became law"
        }
    }

    private func tickLabel(_ stage: Stage, origin: String) -> String {
        switch stage {
        case .first: origin == "house" ? "House" : "Senate"
        case .second: origin == "house" ? "Senate" : "House"
        default: stage.name
        }
    }

    /// The chamber whose vote this station is: stations 2 and 3 only.
    private func chamber(of bill: Bill, station: Int) -> String? {
        switch station {
        case 2: bill.origin
        case 3: bill.origin == "house" ? "senate" : "house"
        default: nil
        }
    }

    private func tipText(_ bill: Bill, _ i: Int) -> String {
        guard let stage = Stage(rawValue: i) else { return "" }
        if isSuperseded(bill), i == Rules.stepOf(bill) { return supersededText(bill) }  // the dashed stop says why the line ends
        if i == Rules.stepOf(bill), isExpired(bill) { return expiredText(bill) }
        if let own = bill.tips[stage.key], !own.isEmpty { return own }
        if i >= Rules.stepOf(bill) { return "" }
        // A chamber that has voted but is not in the bill's history yet takes its note from the floor feed.
        let live = snapshot.live?.bills[bill.id]
        if let note = live?.note, !note.isEmpty, let chamber = chamber(of: bill, station: i),
           live?.chamber?.lowercased() == chamber {
            return note
        }
        return "Completed"
    }

    private func glue(_ s: String) -> String {
        Text.replaceAll(s, Patterns.glue, "$1\u{00A0}$2")
    }

    private func concise(_ text: String) -> String {
        let shortened = Text.replaceFirst(text, Patterns.signed, "signed ")
        let lines = Text.split(shortened, Patterns.sentenceBreak).map { sentence in
            var s = Text.replaceFirst(sentence, Patterns.trailingDot, "")
            s = Text.replaceFirst(s, Patterns.committee, "Committee reported")
            s = Text.replaceFirst(s, Patterns.theBill, "")
            s = Text.replaceFirst(s, Patterns.amendment, "")
            s = Text.replaceFirst(s, Patterns.chamberAmendment, " $1 amendment")
            s = Text.replaceFirst(s, Patterns.tally, " $1")
            return Text.replaceFirst(s, yearPatterns.atEnd, "")
        }
        return glue(lines.joined(separator: "\n"))
    }

    /// What the tooltip says; `plain` text is not split into lines or shortened.
    private func tipView(_ bill: Bill, _ i: Int) -> (text: String, plain: Bool) {
        var t = tipText(bill, i)
        if i == Stage.introduced.rawValue {
            t = Text.replaceFirst(t, Patterns.introducedBy, "By ")
            if Text.matches(t, Patterns.member) { t = "By " + t }
            return (Text.replaceFirst(t, yearPatterns.beforeDot, ""), true)
        }
        if Text.matches(t, Patterns.skipped) { return (Text.replaceFirst(t, Patterns.skipped, ""), true) }
        return (concise(t), false)
    }

    /// The party that held the House, Senate or presidency in the bill's own Congress.
    private func controlParty(_ word: String, _ bill: Bill) -> Party? {
        Rules.controlParty(word, congress: Rules.congress(of: bill))
    }

    private static func controlParty(_ word: String, congress: Int) -> Party? {
        guard let control = Control.byCongress[congress] else { return nil }
        return switch word {
        case "House": control.house
        case "Senate": control.senate
        default: control.president
        }
    }

    /// The tooltip for one station of a bill, as lines of runs; nil when the station has nothing to say.
    /// A companion that is also tracked uses the tracked bill's full record.
    public func tip(billID: String, station: Int) -> [[Run]]? {
        guard let bill = byID[billID], Stage(rawValue: station) != nil, !tipText(bill, station).isEmpty else { return nil }
        let view = tipView(bill, station)
        if view.plain { return [rich(view.text)] }
        return view.text.components(separatedBy: "\n").map { line in
            let ns = line as NSString
            guard let m = Patterns.tipWord.firstMatch(in: line, range: Text.fullRange(line)) else { return rich(line) }
            let word = ns.substring(with: m.range(at: 1))
            return merged([Run(text: word, party: controlParty(word, bill), bold: true)] + rich(ns.substring(with: m.range(at: 2))))
        }
    }

    // MARK: Popup

    private static let inSession = "In session"
    private static let sessionLength: TimeInterval = 12 * 3600

    /// On the desk: when it was presented and the last day to sign or veto it. After that day the record decides the
    /// outcome, so none is named here, unless the news reports a signing or veto the record does not show yet.
    private func deskText(_ bill: Bill, law: String) -> String {
        if let said = reports(bill).first(where: { $0.chamber == "President" }) {
            return concise(law) + "\n" + glue(said.outcome.prefix(1).uppercased() + said.outcome.dropFirst() + ", per news reports")
        }
        guard let signBy = bill.signBy, !signBy.isEmpty else { return concise(law) }
        let monthDay = String(Rules.formatDate(signBy).prefix { $0 != "," })
        return Rules.easternDay(now) > signBy ? glue("Window ended \(monthDay). Awaiting the record")
            : concise(law) + "\n" + glue("Sign by \(monthDay)")
    }

    private func popText(_ bill: Bill, _ i: Int) -> String {
        if preparing(bill) { return "Being prepared for the President" }
        if bill.presented == true, let law = bill.tips["law"], !law.isEmpty, bill.stage != "law" { return deskText(bill, law: law) }
        if let note = snapshot.live?.bills[bill.id]?.note, !note.isEmpty {
            return glue(note.prefix(1).uppercased() + note.dropFirst())
        }
        var next: (iso: String, date: Date)?
        let chamberNext = switch chamber(of: bill, station: i) {
        case "house": snapshot.live?.houseNext
        case "senate": snapshot.live?.senateNext
        default: String?.none
        }
        if let iso = chamberNext, !iso.isEmpty, let date = Rules.parseDate(iso) { next = (iso, date) }
        let age = next.map { now.timeIntervalSince($0.date) }
        if let age, age >= 0, age < Rules.sessionLength { return Rules.inSession }
        if let voteAt = bill.voteAt, let date = Rules.parseDate(voteAt) { return "Vote scheduled " + Rules.etText(date) }
        if let age, age < 0, let next { return "Next session " + Rules.etText(next.date) }
        return ""
    }

    private func popRuns(_ text: String, _ bill: Bill) -> [Run] {
        if text == Rules.inSession { return [Run(text: text, bold: true, live: true)] }
        if text.hasSuffix("per news reports"), let split = text.lastIndex(of: "\n") {
            let start = text.index(after: split)  // the news's line is orange, like its History note
            return [Run(text: String(text[..<start])), Run(text: String(text[start...]), live: true)]
        }
        let ns = text as NSString
        if let m = Patterns.chamberWord.firstMatch(in: text, range: Text.fullRange(text)) {
            let word = ns.substring(with: m.range(at: 1))
            return merged([Run(text: word, party: controlParty(word, bill), bold: true), Run(text: ns.substring(with: m.range(at: 2)))])
        }
        return merged([Run(text: text)])
    }

    // MARK: Meter

    /// `isCompanion` is a partner's line under a bill's card: it shows the same popup as a bill's own line, except over
    /// the President station of a joined line, where the line joining the two bills rises.
    public func meter(_ bill: Bill, withPopup: Bool, isCompanion: Bool = false) -> MeterModel {
        let count = Stage.allCases.count
        let step = Rules.stepOf(bill)
        let expired = isExpired(bill)
        let gone = expired || isSuperseded(bill)  // drawn grey
        let joins = isCompanion && joinsPartner(bill)
        let stopped = bill.vetoed == true || bill.rejected == true
        let dead = bill.rejected == true || bill.vetoFinal == true || (bill.vetoed == true && hasEnded(bill))
        let waiting = step < count && !stopped && !gone && !isAdopted(bill) && !(hasEnded(bill) && isAgreedResolution(bill))
        let stalled = waiting && bill.cleared != true && bill.presented != true ? bill.stalled ?? "" : ""
        // Orange for a bill that is held up but can still move: an open veto, or its latest floor vote lost.
        let outcome: Outcome = dead ? .bad : bill.stage == "law" ? .ok : bill.vetoed == true || !stalled.isEmpty ? .veto : .none
        let stageName = (bill.vetoed == true ? (bill.pocketVetoed == true ? "Pocket vetoed" : "Vetoed") + " by the President"
            : bill.rejected == true ? "Rejected"
            : stageLabel(bill.stage, origin: bill.origin, cleared: bill.cleared == true && !isConcurrent(bill))) + (expired ? ", expired" : gone ? ", superseded" : "")
            + (stalled.isEmpty ? "" : ". " + stalled)
        let reach = gone ? step - 1 : preparing(bill) && waiting ? step - 1 : waiting || stopped ? step : step - 1
        let duration = (max(0.2, 0.125 * Double(reach)) * 100).rounded() / 100

        let stations = Stage.allCases.map { stage in
            let i = stage.rawValue
            let state: StationState = if i == step && stopped {
                dead ? .stopDead : .stop
            } else if i == step && gone {
                .goneStop
            } else if i == step && waiting {
                stalled.isEmpty ? .wait : .stalled
            } else if i < step {
                .done
            } else {
                .pending
            }
            let label = tickLabel(stage, origin: bill.origin)
            let tip = tipText(bill, i)
            let a11y = label + (tip.isEmpty ? "" : ": " + tipView(bill, i).text.replacing("\n", with: " "))
            return Station(
                state: state,
                final: i == count - 1 && outcome == .ok,
                label: label,
                labelDone: i < step,
                labelCurrent: i == step - 1,
                hasTip: i < step || !tip.isEmpty,
                a11y: Text.normalized(a11y),
                at: (Double(i) / Double(max(reach, 1)) * 1000).rounded() / 1000
            )
        }

        var popup: Popup?
        if withPopup, expired {
            popup = Popup(station: step, runs: popRuns(expiredText(bill), bill))  // over the dashed stop
        } else if withPopup, waiting, !(joins && step >= count - 1) {
            let text = stalled.isEmpty ? popText(bill, step) : stalled.replacing(" (", with: "\n(")
            if !text.isEmpty { popup = Popup(station: step, runs: popRuns(text, bill)) }
        }
        return MeterModel(
            step: min(step, count),
            reach: reach,
            percent: Int(percentValue(bill).rounded()),
            outcome: outcome,
            stageName: stageName,
            stations: stations,
            popup: popup,
            duration: duration,
            gone: gone,
            lastStation: gone ? step : count - 1,
            joinsPartner: joins
        )
    }

    // MARK: Latest update and history

    private func item(date: String, text: String, source: Source?) -> HistoryItem {
        var runs = rich(text)
        if source != nil {
            // the page puts a space before the link; the recorder trims it again
            runs = merged(runs + [Run(text: " ")])
            if let last = runs.last { runs[runs.count - 1].text = Text.trimTrailingSpace(last.text) }
            runs = runs.filter { !$0.text.isEmpty }
        }
        return HistoryItem(date: Rules.formatDate(date), runs: runs, source: source)
    }

    /// The index of the event the latest update is drawn from: the last one whose text and date match.
    private func latestIndex(_ bill: Bill) -> Int? {
        guard let status = bill.status, !status.isEmpty else { return nil }
        return bill.events.lastIndex { $0.text == status && $0.date == bill.updated }
    }

    public func latest(_ bill: Bill) -> HistoryItem? {
        guard let status = bill.status, !status.isEmpty else { return nil }
        let source = latestIndex(bill).flatMap { bill.events[$0].source }
        return item(date: bill.updated, text: status, source: source)
    }

    /// Whether `history(_:)` has anything in it, without building it.
    public func hasHistory(_ bill: Bill) -> Bool {
        bill.events.count - (latestIndex(bill) == nil ? 0 : 1) > 0 || !reports(bill).isEmpty
    }

    /// What the news reports for this bill, while the bill still waits on that chamber, or for a signing or veto until
    /// the record shows either.
    private func reports(_ bill: Bill) -> [LiveReport] {
        // The bill as the rules hold it, so an official result already applied hides the report.
        let current = byID[bill.id] ?? bill
        return (snapshot.live?.reports ?? []).filter { report in
            report.bill == bill.id && (report.chamber == "President"
                ? current.presented == true && current.signed != true && current.stage != "law" && current.vetoed != true
                : Rules.waitingStage(current, chamber: report.chamber) != nil)
        }
    }

    private func unofficial(_ report: LiveReport) -> HistoryItem {
        let names = report.outlets.count < 3 ? report.outlets.joined(separator: " and ")
            : report.outlets.prefix(2).joined(separator: ", ") + " and more"  // two outlets named at most
        let verb = report.outlets.count > 1 ? " report the " : " reports the "
        let text = names + verb + report.chamber + " " + report.outcome + " this bill" + (report.how.map { " " + $0 } ?? "") + ". Not yet official."
        let day = Rules.parseDate(report.at).map(Rules.easternDay) ?? ""
        return HistoryItem(date: Rules.formatDate(day), runs: [Run(text: text)], source: nil, unofficial: true)
    }

    /// What the news reports, then every event except the one shown as the latest update, newest first.
    public func history(_ bill: Bill) -> [HistoryItem] {
        let skip = latestIndex(bill)
        return reports(bill).map(unofficial) + bill.events.enumerated().reversed().compactMap { index, event in
            index == skip ? nil : item(date: event.date, text: event.text, source: event.source)
        }
    }

    // MARK: List

    /// Running totals: a bill is in every count it got to ("passed both chambers" includes the laws), and in one for
    /// how it ended, if it has. They cover the whole Congress where the data carries its counts, else the loaded bills.
    public func tally() -> Tally {
        let whole = wholeCounts()
        var counts = whole?.counts ?? [:]
        for bill in whole == nil ? snapshot.tracker.bills : [] {
            let cleared = bill.cleared == true
            let reach = bill.stage == "law" || bill.vetoed == true || (cleared && !isConcurrent(bill)) ? 3 : bill.stage == "second" || cleared ? 2 : bill.stage == "first" ? 1 : 0
            for key in ["first", "second", "cleared"].prefix(reach) { counts[key, default: 0] += 1 }
            if bill.overridden == true { counts["vetoed", default: 0] += 1 }
            if let end = bill.stage == "law" ? "law" : bill.vetoed == true ? "vetoed" : bill.rejected == true ? "rejected" : isExpired(bill) ? "expired" : nil {
                counts[end, default: 0] += 1
            }
        }
        let labels = [
            "first": "passed at least one chamber", "second": "passed both chambers", "cleared": "sent or cleared to the President",
            "law": "became law", "vetoed": "vetoed by the President", "rejected": "voted down", "expired": "expired",
        ]
        let order = ["first", "second", "cleared", "law", "vetoed", "rejected", "expired"]
        let parts = order.compactMap { key -> TallyPart? in
            guard let count = counts[key], count != 0 else { return nil }
            return TallyPart(key: key, count: count, label: labels[key] ?? key)
        }
        return Tally(total: whole?.total ?? snapshot.tracker.bills.count, whole: whole != nil, parts: parts)
    }

    /// The counts for the whole Congress, from what the data job counted (each bill once, by where it is now), or nil
    /// from older data. The same sums as wholeCounts() in js/app.js.
    private func wholeCounts() -> (total: Int, counts: [String: Int])? {
        let sets = snapshot.tracker.counts ?? []
        if sets.isEmpty || !sets.allSatisfy({ $0["introduced"] != nil }) { return nil }
        var counts: [String: Int] = [:]
        var total = 0
        for set in sets {
            let n = { (key: String) in set[key] ?? 0 }
            let cleared = n("law") + n("desk") - n("concurrent") + n("vetoed"), second = cleared + n("concurrent") + n("second")
            counts["first", default: 0] += second + n("first") + n("rejectedAfterPassing")
            counts["second", default: 0] += second
            counts["cleared", default: 0] += cleared
            for key in ["law", "vetoed", "rejected"] { counts[key, default: 0] += n(key) }
            counts["vetoed", default: 0] += n("overridden")  // laws now, vetoed on the way
            // Once its Congress has ended, what had not finished has expired: not a cleared bill or an agreed resolution.
            if hasEnded(congress: n("congress")) {
                counts["expired", default: 0] += n("second") + n("first") - n("agreed") + n("committee") + n("introduced")
            }
            total += second + n("first") + n("committee") + n("introduced") + n("rejected")
        }
        return (total, counts)
    }

    /// The bills the list shows, sorted (stable). Media buzz is only the bills with headlines; Recently moved is the 25
    /// newest that moved past introduction (topped up with introductions), then filtered by chamber. A search looks
    /// through every bill and is ordered by how well each matches, newest first among equals, whatever the sort.
    public func bills(query: String, chamber: Chamber, sort: BillSort) -> [Bill] {
        let q = query.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let buzz = snapshot.buzz?.counts ?? [:]
        let want = SearchQuery(q, commonNames: snapshot.commonNames ?? [:])
        var listed: Set<Int>?
        if q.isEmpty && sort == .updated {
            let newest = snapshot.tracker.bills.enumerated().sorted { a, b in
                let early = (a.element.stage == "introduced", b.element.stage == "introduced")
                if early.0 != early.1 { return early.1 }
                return a.element.updated == b.element.updated ? a.offset < b.offset : a.element.updated > b.element.updated
            }
            listed = Set(newest.prefix(25).map(\.offset))
        }
        let rows: [(offset: Int, bill: Bill, score: Int)] = snapshot.tracker.bills.enumerated().compactMap { index, bill in
            if let listed, !listed.contains(index) { return nil }
            if q.isEmpty && sort == .buzz && (buzz[bill.id] ?? 0) == 0 { return nil }
            guard chamber == .all || bill.origin == chamber.rawValue else { return nil }
            let score = q.isEmpty ? 0 : searchTexts[index].relevance(to: want)
            return q.isEmpty || score > 0 ? (index, bill, score) : nil
        }
        let sorted = rows.sorted { a, b in
            let newest = b.bill.updated == a.bill.updated ? 0 : (b.bill.updated < a.bill.updated ? -1 : 1)
            let order: Int = if !q.isEmpty {
                a.score != b.score ? b.score - a.score : newest
            } else {
                switch sort {
                case .buzz:
                    (buzz[b.bill.id] ?? 0) != (buzz[a.bill.id] ?? 0)
                        ? (buzz[b.bill.id] ?? 0) - (buzz[a.bill.id] ?? 0)
                        : compare(percentValue(b.bill), percentValue(a.bill))
                case .updated:
                    (a.bill.stage == "introduced") != (b.bill.stage == "introduced")
                        ? (a.bill.stage == "introduced" ? 1 : -1) : newest
                }
            }
            return order != 0 ? order < 0 : a.offset < b.offset
        }
        return sorted.map(\.bill)
    }

    /// "H.R. 2347" and "hr 2347" read alike.
    static func squash(_ text: String) -> String {
        text.lowercased().filter { $0 != "." && !$0.isWhitespace }
    }

    private func compare(_ a: Double, _ b: Double) -> Int {
        a == b ? 0 : (a < b ? -1 : 1)
    }
}
