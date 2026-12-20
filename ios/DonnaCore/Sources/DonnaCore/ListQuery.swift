import Foundation

public enum Chamber: String, CaseIterable, Sendable {
    case all, house, senate
}

public enum SortOrder: String, CaseIterable, Sendable {
    case buzz
    case progressDesc = "progress-desc"
    case progressAsc = "progress-asc"
    case updated

    public var title: String {
        switch self {
        case .buzz: "Media buzz"
        case .progressDesc: "Most progress first"
        case .progressAsc: "Least progress first"
        case .updated: "Recent"
        }
    }
}
