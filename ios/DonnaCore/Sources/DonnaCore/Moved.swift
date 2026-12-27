import Foundation

/// "Recently moved": the bills the Senate, the House and the President each acted on, on the last day each acted
/// (movedRows() in js/app.js). The data job works the groups out (moved_groups in scripts/update_bills.py), so this
/// only draws them.

/// One group of `bills.json`'s `moved`: the day, and the bills in the order shown.
public struct MovedGroup: Codable, Equatable, Sendable {
    public var date: String
    public var ids: [String]

    public init(date: String, ids: [String]) {
        self.date = date
        self.ids = ids
    }
}

/// Who acted, in the order shown.
public enum MovedActor: String, CaseIterable, Identifiable, Sendable {
    case senate, house, president

    public var id: String { rawValue }

    public var title: String {
        switch self {
        case .senate: "Senate"
        case .house: "House"
        case .president: "President"
        }
    }
}

/// A bill's card in a group. A bill can be in two groups, so `key` names the card and not the bill.
public struct MovedCard: Equatable, Identifiable, Sendable {
    public var key: String
    public var bill: Bill

    public var id: String { key }
}

public struct MovedSection: Equatable, Identifiable, Sendable {
    public var actor: MovedActor
    /// Who held it in the sitting Congress.
    public var party: Party?
    public var date: String
    /// Every bill of the group, shown or not.
    public var count: Int
    public var cards: [MovedCard]
    public var hasMore: Bool

    public var id: MovedActor { actor }
}

extension Rules {
    /// Bills of a group drawn before "Show more", and how many that adds.
    public static let movedShown = 5
    public static let movedStep = 25

    /// The groups under a chamber filter, or nil for data from before them. `shown` is how many of each are drawn.
    /// `byCounts` reorders each group by this snapshot's news counts (the app's leave out Google News, the data job's
    /// order does not). `alreadyShown` are the bills with a card above the groups, so theirs here get their own key.
    public func movedSections(chamber: Chamber, shown: [MovedActor: Int], byCounts: Bool = false,
                              alreadyShown: Set<String> = []) -> [MovedSection]? {
        guard let moved = snapshot.tracker.moved else { return nil }
        var drawn = alreadyShown
        return MovedActor.allCases.compactMap { actor in
            guard let group = moved[actor.rawValue]?[chamber.rawValue] else { return nil }
            var cards: [MovedCard] = []
            let ids = byCounts ? orderedByCounts(group.ids) : group.ids
            let wanted = ids.prefix(shown[actor] ?? Rules.movedShown)
            for id in wanted {
                guard let bill = movedBill(id) else { continue }
                let again = !drawn.insert(id).inserted
                cards.append(MovedCard(key: again ? "\(id)~\(actor.rawValue)" : id, bill: bill))
            }
            return MovedSection(actor: actor, party: sittingParty(actor), date: group.date, count: group.ids.count,
                                cards: cards, hasMore: group.ids.count > wanted.count)
        }
    }

    /// moved_order in scripts/update_bills.py: the most counted, then the furthest along, then by type and number.
    private func orderedByCounts(_ ids: [String]) -> [String] {
        let counts = snapshot.buzz?.counts ?? [:]
        let types = ["hr", "s", "hjres", "sjres", "hconres", "sconres", "hres", "sres"]
        func key(_ id: String) -> [Int] {
            let bill = movedBill(id)
            let furthest = [bill?.stage == "law", bill?.vetoed == true,
                            bill?.presented == true || bill?.cleared == true, bill?.stage == "second"]
            let name = id.split(separator: "-").last.map(String.init) ?? id
            let type = String(name.prefix { $0.isLetter })
            return [-(counts[id] ?? 0)] + furthest.map { $0 ? 0 : 1 }
                + [types.firstIndex(of: type) ?? types.count, Int(name.dropFirst(type.count)) ?? 0]
        }
        return ids.map { ($0, key($0)) }.sorted { $0.1.lexicographicallyPrecedes($1.1) }.map(\.0)
    }
}
