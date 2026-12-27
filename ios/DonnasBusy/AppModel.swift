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
    var sort = BillSort.buzz {
        didSet { if sort != oldValue { movedShown = [:] } }
    }
    /// How many bills of each "Recently moved" group are drawn, once "Show more" has added to it.
    private(set) var movedShown: [MovedActor: Int] = [:]
    /// True once the full list could not be read; a refresh tries again.
    private(set) var listFailed = false
    /// Bills of the groups that are not on the page, and the ids they were looked up for.
    private var otherBills: [Bill] = []
    private var lookedUp: Set<String> = []
    @ObservationIgnored private var isLoadingList = false
    /// Set when the list is wanted again while it is still being read.
    @ObservationIgnored private var readListAgain = false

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

    /// The "Recently moved" groups, when they are what the list shows. Nil for search, Media buzz, and data from
    /// before the groups.
    var movedSections: [MovedSection]? {
        guard sort == .updated, query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
        return rules.movedSections(chamber: chamber, shown: movedShown)
    }

    /// The bills the list shows right now.
    var visibleBills: [Bill] {
        movedSections?.flatMap { $0.cards.map(\.bill) } ?? rules.bills(query: query, chamber: chamber, sort: sort)
    }

    /// Whether a group is still waiting for a bill the full list has not been asked about.
    func isWaiting(_ section: MovedSection) -> Bool {
        !lookedUp.isSuperset(of: section.missing)
    }

    var needsList: Bool {
        !listFailed && (movedSections?.contains(where: isWaiting) ?? false)
    }

    func showMore(of actor: MovedActor) {
        movedShown[actor, default: Rules.movedShown] += Rules.movedStep
    }

    /// Reads the full list for the bills of the groups that are not on the page. The download is the model's own, so
    /// it goes on if the list changes under it.
    func loadOtherBills() {
        guard !isLoadingList else {
            readListAgain = true
            return
        }
        isLoadingList = true
        readListAgain = false
        let ids = rules.untrackedMovedIDs
        Task {
            // The data can change while the list is read, leaving `needsList` true all along, so nothing else asks.
            defer {
                isLoadingList = false
                if readListAgain || needsList { loadOtherBills() }
            }
            do {
                otherBills = try await loader.otherBills(ids)
                lookedUp = ids
                rebuildRules()
            } catch {
                listFailed = true
            }
        }
    }

    private func rebuildRules() {
        rules = Rules(snapshot: snapshot, others: otherBills, now: .now)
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
            rebuildRules()
        }
    }

    /// Called when the app becomes active: brings the rules' clock up to date, then refreshes if the data is old.
    func becameActive() async {
        rebuildRules()
        if let lastRefresh, Date.now.timeIntervalSince(lastRefresh) < Self.staleAfter { return }
        await load(showsStatus: true)
    }

    /// A failure keeps what is on screen and sets `refreshFailed`.
    private func load(showsStatus: Bool) async {
        guard !isLoading else { return }
        isLoading = true
        isUpdating = showsStatus
        listFailed = false
        defer {
            isLoading = false
            isUpdating = false
        }
        do {
            let fresh = try await loader.refresh()
            // Bills read from the full list may have moved since: read it again, showing them as they were meanwhile.
            let outdated = !otherBills.isEmpty && !Rules(snapshot: fresh, now: .now).untrackedMovedIDs.isEmpty && fresh.tracker.generatedAt != snapshot.tracker.generatedAt
            snapshot = fresh
            rebuildRules()
            if outdated { loadOtherBills() }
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
        return try? Snapshot.decode(bills: bills, live: contents(of: "live"), buzz: contents(of: "buzz"),
                                    names: contents(of: "names"), commonNames: contents(of: "common_names"))
    }
}
