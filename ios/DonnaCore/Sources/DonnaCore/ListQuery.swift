import Foundation

public enum Chamber: String, CaseIterable, Identifiable, Sendable {
    case all, house, senate

    public var id: String { rawValue }

    /// The text of the chamber filter's options.
    public var title: String {
        switch self {
        case .all: "Both chambers"
        case .house: "House bills"
        case .senate: "Senate bills"
        }
    }
}

public enum SortOrder: String, CaseIterable, Identifiable, Sendable {
    case buzz
    case progressDesc = "progress-desc"
    case progressAsc = "progress-asc"
    case updated

    public var id: String { rawValue }

    public var title: String {
        switch self {
        case .buzz: "Media buzz"
        case .progressDesc: "Most progress first"
        case .progressAsc: "Least progress first"
        case .updated: "Recent"
        }
    }
}
