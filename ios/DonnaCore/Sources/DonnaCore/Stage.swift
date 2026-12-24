import Foundation

/// The five steps of a bill, in order (`STAGES` in js/app.js).
public enum Stage: Int, CaseIterable, Identifiable, Sendable {
    case introduced, committee, first, second, law

    public var id: Int { rawValue }

    public var key: String {
        switch self {
        case .introduced: "introduced"
        case .committee: "committee"
        case .first: "first"
        case .second: "second"
        case .law: "law"
        }
    }

    public var name: String {
        switch self {
        case .introduced: "Introduced"
        case .committee: "Committee"
        case .first: "First chamber"
        case .second: "Second chamber"
        case .law: "President"
        }
    }

    public var desc: String {
        switch self {
        case .introduced: "A member files the bill."
        case .committee: "A committee votes to send it to the full chamber."
        case .first: "The chamber where it started passes it, House or Senate."
        case .second: "The other chamber passes it. If it changes the text, the first chamber has to agree."
        case .law: "The President signs it, or it becomes law without a signature."
        }
    }

    public init?(key: String) {
        guard let stage = Stage.allCases.first(where: { $0.key == key }) else { return nil }
        self = stage
    }
}

public enum Party: String, Sendable {
    case r, d
}

/// Which party held each chamber and the presidency in one Congress (`CONTROL` in js/app.js).
public struct Control: Equatable, Sendable {
    public var house: Party
    public var senate: Party
    public var president: Party

    public init(house: Party, senate: Party, president: Party) {
        self.house = house
        self.senate = senate
        self.president = president
    }

    /// Add a line for each new Congress; one without a line gets no color.
    public static let byCongress: [Int: Control] = [
        119: Control(house: .r, senate: .r, president: .r),
        120: Control(house: .d, senate: .d, president: .r),
    ]
}
