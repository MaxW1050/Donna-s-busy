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
    /// The ids of the bills that should be shown but are not on the page: the full list has them.
    public var missing: [String]
    public var hasMore: Bool

    public var id: MovedActor { actor }
}

extension Rules {
    /// Bills of a group drawn before "Show more", and how many that adds.
    public static let movedShown = 5
    public static let movedStep = 25

    /// Every bill of every group that only the full list has, under any filter and however many are drawn, so that
    /// one download answers them all.
    public var untrackedMovedIDs: Set<String> {
        Set((snapshot.tracker.moved ?? [:]).values.flatMap { $0.values.flatMap(\.ids) }.filter { !isTracked($0) })
    }

    /// The groups under a chamber filter, or nil for data from before them. `shown` is how many of each are drawn.
    public func movedSections(chamber: Chamber, shown: [MovedActor: Int]) -> [MovedSection]? {
        guard let moved = snapshot.tracker.moved else { return nil }
        var drawn: Set<String> = []
        return MovedActor.allCases.compactMap { actor in
            guard let group = moved[actor.rawValue]?[chamber.rawValue] else { return nil }
            var cards: [MovedCard] = []
            var missing: [String] = []
            let wanted = group.ids.prefix(shown[actor] ?? Rules.movedShown)
            for id in wanted {
                guard let bill = movedBill(id) else {
                    missing.append(id)
                    continue
                }
                let again = !drawn.insert(id).inserted
                cards.append(MovedCard(key: again ? "\(id)~\(actor.rawValue)" : id, bill: bill))
            }
            return MovedSection(actor: actor, party: sittingParty(actor), date: group.date, count: group.ids.count,
                                cards: cards, missing: missing, hasMore: group.ids.count > wanted.count)
        }
    }
}
