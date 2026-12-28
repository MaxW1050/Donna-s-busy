import DonnaCore
import Foundation
import Observation

/// What the app shows: the current snapshot, the display rules built from it, and the list's search, filter and sort.
@MainActor
@Observable
final class AppModel {
    /// A snapshot older than this is refreshed when the app comes back to the foreground.
    private static let staleAfter: TimeInterval = 10 * 60

    private(set) var snapshot: Snapshot
    private(set) var rules: Rules
    /// True while a refresh that started by itself (launch, returning to the app) runs. A pull-to-refresh is not
    /// reported here: the system spinner already shows it.
    private(set) var isUpdating = false
    private(set) var refreshFailed = false

    var query = ""
    // A change goes back to five bills a group. Setting the same value again (showCard does) is not one.
    var chamber = Chamber.all {
        didSet { if chamber != oldValue { movedShown = [:] } }
    }
    /// How many bills of each "Recently moved" group are drawn, once "Show more" has added to it.
    private(set) var movedShown: [MovedActor: Int] = [:]
    private let loader: SnapshotLoader
    @ObservationIgnored private var lastRefresh: Date?
    @ObservationIgnored private var isLoading = false

    init() {
        let bundled = Self.bundledSnapshot()
        let loader = SnapshotLoader(
            mirrorURL: SnapshotLoader.cloudflareURL,
            watcherURL: SnapshotLoader.liveFileURL,
            cacheDirectory: URL.cachesDirectory.appending(path: "Snapshot", directoryHint: .isDirectory),
            bundled: bundled
        )
        let start = loader.cached() ?? bundled ?? Snapshot(tracker: TrackerData(bills: []))
        self.loader = loader
        snapshot = start
        rules = Rules(snapshot: start, now: .now)
    }

    /// What the list draws: the "Recently moved" groups, or a plain run of bills for a search and for data from
    /// before the groups.
    var listing: (bills: [Bill], sections: [MovedSection]?) {
        if query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
           let sections = rules.movedSections(chamber: chamber, shown: movedShown, byProgress: true) {
            return ([], sections)
        }
        return (rules.bills(query: query, chamber: chamber, sort: .updated), nil)
    }

    /// The bills the list shows right now.
    var visibleBills: [Bill] {
        let (bills, sections) = listing
        return bills + (sections ?? []).flatMap { $0.cards.map(\.bill) }
    }

    func showMore(of actor: MovedActor) {
        movedShown[actor, default: Rules.movedShown] += Rules.movedStep
    }

    /// Downloads fresh data for a pull-to-refresh.
    func refresh() async {
        await load(showsStatus: false)
    }

    /// Keeps the rules' clock moving while the app is in use, so "In session" and "Next session" do not go stale.
    /// Runs until the calling task is cancelled.
    func keepClockFresh() async {
        while !Task.isCancelled {
            try? await Task.sleep(for: .seconds(60))
            if Task.isCancelled { return }
            rules = Rules(snapshot: snapshot, now: .now)
        }
    }

    /// Called when the app becomes active: brings the rules' clock up to date, then refreshes if the data is old.
    func becameActive() async {
        rules = Rules(snapshot: snapshot, now: .now)
        if let lastRefresh, Date.now.timeIntervalSince(lastRefresh) < Self.staleAfter { return }
        await load(showsStatus: true)
    }

    /// A failure keeps what is on screen and sets `refreshFailed`.
    private func load(showsStatus: Bool) async {
        guard !isLoading else { return }
        isLoading = true
        isUpdating = showsStatus
        defer {
            isLoading = false
            isUpdating = false
        }
        do {
            let fresh = try await loader.refresh()
            snapshot = fresh
            rules = Rules(snapshot: fresh, now: .now)
            lastRefresh = .now
            refreshFailed = false
        } catch {
            // A cancelled refresh (the app went to the background) is not a failure worth mentioning.
            if !Task.isCancelled { refreshFailed = true }
        }
    }

    /// The snapshot that ships inside the app, so the first launch is never empty.
    private static func bundledSnapshot() -> Snapshot? {
        func contents(of name: String) -> Data? {
            Bundle.main.url(forResource: name, withExtension: "json").flatMap { try? Data(contentsOf: $0) }
        }
        guard let bills = contents(of: "bills") else { return nil }
        return try? Snapshot.decode(bills: bills, live: contents(of: "live"), buzz: nil,
                                    names: contents(of: "names"), commonNames: contents(of: "common_names"))
    }
}
