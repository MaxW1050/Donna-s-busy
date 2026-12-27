import Foundation

/// The contents of `bills.json`.
public struct TrackerData: Codable, Equatable, Sendable {
    public var generatedAt: String?
    public var source: String?
    /// The Congresses search reads on the site, named before one of their bills is shown.
    public var congresses: [Int]?
    /// What the data job counted in each whole Congress: {"congress": 119, "law": 166, ...}.
    public var counts: [[String: Int]]?
    /// "Recently moved", as the data job groups it: who acted -> chamber filter -> the day and its bills.
    public var moved: [String: [String: MovedGroup]]?
    /// The cards of grouped bills that are not among `bills`.
    public var movedCards: [Bill]?
    public var bills: [Bill]

    public init(generatedAt: String? = nil, source: String? = nil, congresses: [Int]? = nil, counts: [[String: Int]]? = nil,
                moved: [String: [String: MovedGroup]]? = nil, movedCards: [Bill]? = nil,
                bills: [Bill]) {
        self.generatedAt = generatedAt
        self.source = source
        self.congresses = congresses
        self.counts = counts
        self.moved = moved
        self.movedCards = movedCards
        self.bills = bills
    }

    private enum CodingKeys: String, CodingKey { case generatedAt, source, congresses, counts, moved, movedCards, bills }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        generatedAt = try c.decodeIfPresent(String.self, forKey: .generatedAt)
        source = try c.decodeIfPresent(String.self, forKey: .source)
        congresses = try c.decodeIfPresent([Int].self, forKey: .congresses)
        counts = try c.decodeIfPresent([[String: Int]].self, forKey: .counts)
        moved = try c.decodeIfPresent([String: [String: MovedGroup]].self, forKey: .moved)
        movedCards = try c.decodeIfPresent([Bill].self, forKey: .movedCards)
        bills = try c.decodeIfPresent([Bill].self, forKey: .bills) ?? []
    }
}

/// One bill, or one companion ("twin") bill, which carries only part of these fields.
public struct Bill: Codable, Equatable, Sendable {
    public var id: String
    public var congress: Int?
    public var number: String
    public var origin: String
    public var title: String
    public var summary: String?
    /// The bill's official long title, saved for one with no description.
    public var longTitle: String?
    public var stage: String
    public var updated: String
    public var next: String?
    public var tips: [String: String]
    public var congressUrl: String?
    public var events: [Event]
    public var status: String?
    public var cleared: Bool?
    public var presented: Bool?
    /// The record shows the President's signature; a bill can wait days more for its law number.
    public var signed: Bool?
    /// The President's last day to sign or veto a bill on the desk ("2026-12-30").
    public var signBy: String?
    public var vetoed: Bool?
    /// A law that was vetoed on the way.
    public var overridden: Bool?
    public var vetoFinal: Bool?
    /// The window closed unsigned after Congress had adjourned for good: a veto that stands.
    public var pocketVetoed: Bool?
    public var rejected: Bool?
    /// The latest floor vote on the bill lost: what to say over the station it is waiting on.
    public var stalled: String?
    /// When the next vote is scheduled (ISO 8601 with offset); the page shows "Vote scheduled ...".
    public var voteAt: String?
    /// How a companion bill was found. Only present on a twin.
    public var how: String?

    private var twinBox: TwinBox?

    /// The companion bill in the other chamber, if the pipeline found one.
    public var twin: Bill? {
        get { twinBox?.bill }
        set { twinBox = newValue.map(TwinBox.init) }
    }

    public init(
        id: String,
        congress: Int? = nil,
        number: String,
        origin: String,
        title: String,
        summary: String? = nil,
        longTitle: String? = nil,
        stage: String,
        updated: String = "",
        next: String? = nil,
        tips: [String: String] = [:],
        congressUrl: String? = nil,
        events: [Event] = [],
        status: String? = nil,
        cleared: Bool? = nil,
        presented: Bool? = nil,
        signed: Bool? = nil,
        signBy: String? = nil,
        vetoed: Bool? = nil,
        overridden: Bool? = nil,
        vetoFinal: Bool? = nil,
        pocketVetoed: Bool? = nil,
        rejected: Bool? = nil,
        stalled: String? = nil,
        voteAt: String? = nil,
        how: String? = nil,
        twin: Bill? = nil
    ) {
        self.id = id
        self.congress = congress
        self.number = number
        self.origin = origin
        self.title = title
        self.summary = summary
        self.longTitle = longTitle
        self.stage = stage
        self.updated = updated
        self.next = next
        self.tips = tips
        self.congressUrl = congressUrl
        self.events = events
        self.status = status
        self.cleared = cleared
        self.presented = presented
        self.signed = signed
        self.signBy = signBy
        self.vetoed = vetoed
        self.overridden = overridden
        self.vetoFinal = vetoFinal
        self.pocketVetoed = pocketVetoed
        self.rejected = rejected
        self.stalled = stalled
        self.voteAt = voteAt
        self.how = how
        self.twinBox = twin.map(TwinBox.init)
    }

    private enum CodingKeys: String, CodingKey {
        case id, congress, number, origin, title, summary, longTitle, stage, updated, next, tips, congressUrl, events
        case status, cleared, presented, signed, signBy, vetoed, overridden, vetoFinal, pocketVetoed, rejected, stalled, voteAt, how, twin
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        congress = try c.decodeIfPresent(Int.self, forKey: .congress)
        number = try c.decode(String.self, forKey: .number)
        origin = try c.decodeIfPresent(String.self, forKey: .origin) ?? ""
        title = try c.decodeIfPresent(String.self, forKey: .title) ?? number
        summary = try c.decodeIfPresent(String.self, forKey: .summary)
        longTitle = try c.decodeIfPresent(String.self, forKey: .longTitle)
        stage = try c.decodeIfPresent(String.self, forKey: .stage) ?? "introduced"
        updated = try c.decodeIfPresent(String.self, forKey: .updated) ?? ""
        next = try c.decodeIfPresent(String.self, forKey: .next)
        tips = try c.decodeIfPresent([String: String].self, forKey: .tips) ?? [:]
        congressUrl = try c.decodeIfPresent(String.self, forKey: .congressUrl)
        events = try c.decodeIfPresent([Event].self, forKey: .events) ?? []
        status = try c.decodeIfPresent(String.self, forKey: .status)
        cleared = try c.decodeIfPresent(Bool.self, forKey: .cleared)
        presented = try c.decodeIfPresent(Bool.self, forKey: .presented)
        signed = try c.decodeIfPresent(Bool.self, forKey: .signed)
        signBy = try c.decodeIfPresent(String.self, forKey: .signBy)
        vetoed = try c.decodeIfPresent(Bool.self, forKey: .vetoed)
        overridden = try c.decodeIfPresent(Bool.self, forKey: .overridden)
        vetoFinal = try c.decodeIfPresent(Bool.self, forKey: .vetoFinal)
        pocketVetoed = try c.decodeIfPresent(Bool.self, forKey: .pocketVetoed)
        rejected = try c.decodeIfPresent(Bool.self, forKey: .rejected)
        stalled = try c.decodeIfPresent(String.self, forKey: .stalled)
        voteAt = try c.decodeIfPresent(String.self, forKey: .voteAt)
        how = try c.decodeIfPresent(String.self, forKey: .how)
        twinBox = try c.decodeIfPresent(Bill.self, forKey: .twin).map(TwinBox.init)
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(id, forKey: .id)
        try c.encodeIfPresent(congress, forKey: .congress)
        try c.encode(number, forKey: .number)
        try c.encode(origin, forKey: .origin)
        try c.encode(title, forKey: .title)
        try c.encodeIfPresent(summary, forKey: .summary)
        try c.encodeIfPresent(longTitle, forKey: .longTitle)
        try c.encode(stage, forKey: .stage)
        try c.encode(updated, forKey: .updated)
        try c.encodeIfPresent(next, forKey: .next)
        try c.encode(tips, forKey: .tips)
        try c.encodeIfPresent(congressUrl, forKey: .congressUrl)
        try c.encode(events, forKey: .events)
        try c.encodeIfPresent(status, forKey: .status)
        try c.encodeIfPresent(cleared, forKey: .cleared)
        try c.encodeIfPresent(presented, forKey: .presented)
        try c.encodeIfPresent(signed, forKey: .signed)
        try c.encodeIfPresent(signBy, forKey: .signBy)
        try c.encodeIfPresent(vetoed, forKey: .vetoed)
        try c.encodeIfPresent(overridden, forKey: .overridden)
        try c.encodeIfPresent(vetoFinal, forKey: .vetoFinal)
        try c.encodeIfPresent(pocketVetoed, forKey: .pocketVetoed)
        try c.encodeIfPresent(rejected, forKey: .rejected)
        try c.encodeIfPresent(stalled, forKey: .stalled)
        try c.encodeIfPresent(voteAt, forKey: .voteAt)
        try c.encodeIfPresent(how, forKey: .how)
        try c.encodeIfPresent(twin, forKey: .twin)
    }

    public static func == (lhs: Bill, rhs: Bill) -> Bool {
        lhs.id == rhs.id && lhs.congress == rhs.congress && lhs.number == rhs.number
            && lhs.origin == rhs.origin && lhs.title == rhs.title && lhs.summary == rhs.summary && lhs.longTitle == rhs.longTitle
            && lhs.stage == rhs.stage && lhs.updated == rhs.updated && lhs.next == rhs.next
            && lhs.tips == rhs.tips && lhs.congressUrl == rhs.congressUrl && lhs.events == rhs.events
            && lhs.status == rhs.status && lhs.cleared == rhs.cleared && lhs.presented == rhs.presented && lhs.signed == rhs.signed && lhs.signBy == rhs.signBy
            && lhs.vetoed == rhs.vetoed && lhs.overridden == rhs.overridden && lhs.vetoFinal == rhs.vetoFinal && lhs.pocketVetoed == rhs.pocketVetoed && lhs.rejected == rhs.rejected
            && lhs.stalled == rhs.stalled
            && lhs.voteAt == rhs.voteAt && lhs.how == rhs.how && lhs.twin == rhs.twin
    }
}

extension Bill: Identifiable {}

/// A class gives the recursive `twin: Bill?` the indirection a struct needs.
private final class TwinBox: Sendable {
    let bill: Bill
    init(_ bill: Bill) { self.bill = bill }
}

public struct Event: Codable, Equatable, Sendable {
    public var date: String
    public var text: String
    public var source: Source?

    public init(date: String, text: String, source: Source? = nil) {
        self.date = date
        self.text = text
        self.source = source
    }
}

public struct Source: Codable, Equatable, Sendable {
    public var label: String
    public var url: String

    public init(label: String, url: String) {
        self.label = label
        self.url = url
    }
}

/// The contents of `live.json`: the latest floor note per bill, and what the vote watcher adds (worker/).
public struct LiveData: Codable, Equatable, Sendable {
    public var bills: [String: LiveNote]
    public var checkedAt: String?
    public var houseNext: String?
    public var senateNext: String?
    public var results: [LiveResult]
    public var reports: [LiveReport]

    public init(bills: [String: LiveNote] = [:], checkedAt: String? = nil, houseNext: String? = nil, senateNext: String? = nil,
                results: [LiveResult] = [], reports: [LiveReport] = []) {
        self.bills = bills
        self.checkedAt = checkedAt
        self.houseNext = houseNext
        self.senateNext = senateNext
        self.results = results
        self.reports = reports
    }

    private enum CodingKeys: String, CodingKey { case bills, checkedAt, houseNext, senateNext, results, reports }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        bills = try c.decodeIfPresent([String: LiveNote].self, forKey: .bills) ?? [:]
        checkedAt = try c.decodeIfPresent(String.self, forKey: .checkedAt)
        houseNext = try c.decodeIfPresent(String.self, forKey: .houseNext)
        senateNext = try c.decodeIfPresent(String.self, forKey: .senateNext)
        results = try c.decodeIfPresent([LiveResult].self, forKey: .results) ?? []
        reports = try c.decodeIfPresent([LiveReport].self, forKey: .reports) ?? []
    }

    /// Whether this copy is older than `other`. A server can hand out an older copy for a while after a newer one.
    func isOlder(than other: LiveData?) -> Bool {
        guard let theirs = other?.checkedAt else { return false }
        return (checkedAt ?? "") < theirs
    }

    /// The published copy and the watcher's: the newer note wins for each bill, and the newer file says when a chamber
    /// meets. Only the watcher has results and reports.
    static func combined(published: LiveData, watcher: LiveData) -> LiveData {
        let newest = watcher.isOlder(than: published) ? published : watcher
        return LiveData(
            bills: published.bills.merging(watcher.bills) { old, new in (old.at ?? "") > (new.at ?? "") ? old : new },
            checkedAt: newest.checkedAt, houseNext: newest.houseNext, senateNext: newest.senateNext,
            results: watcher.results, reports: watcher.reports
        )
    }
}

/// A passage vote the official record shows and the bill's history may not yet.
public struct LiveResult: Codable, Equatable, Sendable {
    public var bill: String
    public var chamber: String
    public var passed: Bool
    public var note: String

    public init(bill: String, chamber: String, passed: Bool, note: String) {
        self.bill = bill
        self.chamber = chamber
        self.passed = passed
        self.note = note
    }
}

/// A result the news reports and the official record does not show yet.
public struct LiveReport: Codable, Equatable, Sendable {
    public var bill: String
    public var chamber: String
    public var outcome: String
    public var outlets: [String]
    public var at: String
    public var how: String?  // "62-33", "by voice vote" or "by unanimous consent"

    public init(bill: String, chamber: String, outcome: String, outlets: [String], at: String, how: String? = nil) {
        self.bill = bill
        self.chamber = chamber
        self.outcome = outcome
        self.outlets = outlets
        self.at = at
        self.how = how
    }
}

public struct LiveNote: Codable, Equatable, Sendable {
    public var at: String?
    public var chamber: String?
    public var note: String?

    public init(at: String? = nil, chamber: String? = nil, note: String? = nil) {
        self.at = at
        self.chamber = chamber
        self.note = note
    }
}

/// A news headline about a bill, with the article's address.
public struct Headline: Codable, Equatable, Sendable {
    public var title: String
    public var url: String
    public var source: String
    public var date: String

    public init(title: String, url: String, source: String, date: String) {
        self.title = title
        self.url = url
        self.source = source
        self.date = date
    }
}

/// The contents of `buzz.json`: news mentions per bill.
public struct BuzzData: Codable, Equatable, Sendable {
    public var counts: [String: Int]
    public var checkedAt: String?
    public var window: String?
    /// The newest linked headlines for each bill.
    public var headlines: [String: [Headline]]

    public init(counts: [String: Int] = [:], checkedAt: String? = nil, window: String? = nil,
                headlines: [String: [Headline]] = [:]) {
        self.headlines = headlines
        self.counts = counts
        self.checkedAt = checkedAt
        self.window = window
    }

    private enum CodingKeys: String, CodingKey { case counts, checkedAt, window, headlines }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        counts = try c.decodeIfPresent([String: Int].self, forKey: .counts) ?? [:]
        checkedAt = try c.decodeIfPresent(String.self, forKey: .checkedAt)
        window = try c.decodeIfPresent(String.self, forKey: .window)
        headlines = try c.decodeIfPresent([String: [Headline]].self, forKey: .headlines) ?? [:]
    }
}

/// The contents of `names.json`: the nicknames the data job collects.
public struct NamesData: Codable, Equatable, Sendable {
    public struct Entry: Codable, Equatable, Sendable {
        public var names: [String]
    }

    public var bills: [String: Entry]
}

/// Everything the app shows, from one download or the bundled copy.
public struct Snapshot: Codable, Equatable, Sendable {
    public var tracker: TrackerData
    public var live: LiveData?
    /// The website's headlines. The app never loads them; the parity tests do, to check the rules against the page.
    public var buzz: BuzzData?
    public var names: NamesData?
    /// The hand-kept `common_names.json`: a common name -> the words titles use for it.
    public var commonNames: [String: String]?

    public init(tracker: TrackerData, live: LiveData? = nil, buzz: BuzzData? = nil, names: NamesData? = nil,
                commonNames: [String: String]? = nil) {
        self.tracker = tracker
        self.live = live
        self.buzz = buzz
        self.names = names
        self.commonNames = commonNames
    }

    /// Decodes raw JSON files. `bills` must decode; all but `bills` become nil if absent or unreadable.
    public static func decode(bills: Data, live: Data?, buzz: Data? = nil, names: Data? = nil,
                              commonNames: Data? = nil) throws -> Snapshot {
        let decoder = JSONDecoder()
        return Snapshot(
            tracker: try decoder.decode(TrackerData.self, from: bills),
            live: live.flatMap { try? decoder.decode(LiveData.self, from: $0) },
            buzz: buzz.flatMap { try? decoder.decode(BuzzData.self, from: $0) },
            names: names.flatMap { try? decoder.decode(NamesData.self, from: $0) },
            commonNames: commonNames.flatMap { try? decoder.decode([String: String].self, from: $0) }
        )
    }
}
