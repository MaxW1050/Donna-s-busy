import Foundation

/// Bills that are not on the page, from the list of every bill (scripts/update_index.py) and the full cards
/// (scripts/update_cards.py): prepList() and useCards() in js/app.js.

/// `index.json`: one row per bill, in the order `fields` names.
struct BillList: Decodable {
    enum Cell: Decodable {
        case text(String), number(Int), empty

        init(from decoder: Decoder) throws {
            let value = try decoder.singleValueContainer()
            if let number = try? value.decode(Int.self) {
                self = .number(number)
            } else {
                self = (try? value.decode(String.self)).map(Cell.text) ?? .empty
            }
        }

        var string: String {
            switch self {
            case .text(let text): text
            case .number(let number): String(number)
            case .empty: ""
            }
        }
    }

    var congress: Int
    var fields: [String]
    var bills: [[Cell]]
}

/// `cards.json`: full bills, each with the list's latest action when it was built.
struct CardSet: Decodable {
    struct Card: Decodable {
        var bill: Bill
        /// The list's date and action for the bill when the card was built.
        var listed: [String]

        private enum CodingKeys: String, CodingKey { case listed }
        private struct Skipped: Decodable {}

        init(from decoder: Decoder) throws {
            bill = try Bill(from: decoder)
            let c = try decoder.container(keyedBy: CodingKeys.self)
            guard c.contains(.listed) else {
                listed = []
                return
            }
            var parts = try c.nestedUnkeyedContainer(forKey: .listed)
            _ = try parts.decode(Skipped.self)  // which bill it is
            listed = try parts.decode([String?].self).map { $0 ?? "" }
        }
    }

    var congress: Int
    var bills: [Card]
}

enum OtherBills {
    /// type -> (number prefix, Congress.gov address part, chamber it starts in)
    private static let kinds: [String: (String, String, String)] = [
        "hr": ("H.R.", "house-bill", "house"), "s": ("S.", "senate-bill", "senate"),
        "hjres": ("H.J.Res.", "house-joint-resolution", "house"), "sjres": ("S.J.Res.", "senate-joint-resolution", "senate"),
        "hconres": ("H.Con.Res.", "house-concurrent-resolution", "house"),
        "sconres": ("S.Con.Res.", "senate-concurrent-resolution", "senate"),
        "hres": ("H.Res.", "house-resolution", "house"), "sres": ("S.Res.", "senate-resolution", "senate"),
    ]

    /// The bills of `ids` the lists hold: the full card, unless the list has a newer action than the card was built on.
    static func build(ids: Set<String>, lists: [BillList], cards: [CardSet]) -> [Bill] {
        let full = Dictionary(cards.flatMap(\.bills).map { ($0.bill.id, $0) }, uniquingKeysWith: { _, last in last })
        var found: [Bill] = []
        for list in lists {
            let at = Dictionary(list.fields.enumerated().map { ($1, $0) }, uniquingKeysWith: { first, _ in first })
            let prefix = list.congress == Rules.firstCongress ? "" : "\(list.congress)-"
            for row in list.bills {
                func value(_ field: String) -> String {
                    at[field].flatMap { $0 < row.count ? row[$0].string : nil } ?? ""
                }
                let type = value("type"), number = value("number"), id = prefix + type + number
                guard ids.contains(id), let (label, slug, origin) = kinds[type] else { continue }
                let action = value("action"), updated = value("actionDate"), stage = value("stage"), veto = value("veto")
                if let card = full[id], card.listed.count > 1, card.listed[0] == updated, card.listed[1] == action {
                    var bill = card.bill
                    bill.congress = bill.congress ?? list.congress
                    found.append(bill)
                    continue
                }
                /* a law or a veto can sit behind a later action, so the list says so itself */
                let signed = action.hasPrefix("Signed by President")
                let presented = stage != "law" && (signed || action.hasPrefix("Presented to President"))
                let pocket = veto == "pocket" || action.lowercased().hasPrefix("pocket vetoed")
                found.append(Bill(
                    id: id, congress: list.congress, number: "\(label) \(number)", origin: origin, title: value("title"),
                    summary: "", stage: stage, updated: updated,
                    congressUrl: "https://www.congress.gov/bill/\(Rules.ordinal(list.congress))-congress/\(slug)/\(number)",
                    status: action, cleared: presented || action.hasPrefix("Cleared for White House"), presented: presented,
                    signed: signed, vetoed: pocket || veto == "veto" || action.hasPrefix("Vetoed by President"),
                    overridden: veto == "override", vetoFinal: pocket, pocketVetoed: pocket
                ))
            }
        }
        return found
    }
}
