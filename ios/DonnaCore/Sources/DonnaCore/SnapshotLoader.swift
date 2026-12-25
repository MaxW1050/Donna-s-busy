import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

public protocol DataFetching: Sendable {
    func data(from: URL) async throws -> Data
}

/// Downloads with `URLSession`, never answering from the local HTTP cache. A non-2xx answer is an error.
public struct URLSessionFetcher: DataFetching {
    public struct BadStatus: Error, Equatable {
        public var code: Int
    }

    public init() {}

    public func data(from url: URL) async throws -> Data {
        let request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 30)
        let (data, response) = try await URLSession.shared.data(for: request)
        if let http = response as? HTTPURLResponse, !(200..<300).contains(http.statusCode) {
            throw BadStatus(code: http.statusCode)
        }
        return data
    }
}

/// Downloads the data files, keeps the last good copy on disk, and falls back to the copy bundled in the app.
public struct SnapshotLoader: Sendable {
    public static let defaultBaseURL = URL(string: "https://maxw1050.github.io/Donna-s-busy/data/") ?? URL(fileURLWithPath: "/")
    public static let liveFileURL = URL(string: "https://donna-live.pages.dev/live.json")

    public static let cloudflareURL = URL(string: "https://donna-data.pages.dev/data/")
    /// Where the files too big for the site's own folder are published, each on a branch of its own.
    public static let defaultBranchURL = URL(string: "https://raw.githubusercontent.com/MaxW1050/Donna-s-busy/") ?? URL(fileURLWithPath: "/")

    public let baseURL: URL
    /// Cloudflare's copy of the same files, which can be minutes newer. Nil: not read.
    public let mirrorURL: URL?
    /// The vote watcher's live file (worker/), added to GitHub's copy. Nil: not read.
    public let watcherURL: URL?
    public let branchURL: URL
    public let cacheDirectory: URL
    public let bundled: Snapshot?
    private let fetcher: DataFetching

    public init(
        baseURL: URL = SnapshotLoader.defaultBaseURL,
        mirrorURL: URL? = nil,
        watcherURL: URL? = nil,
        branchURL: URL = SnapshotLoader.defaultBranchURL,
        cacheDirectory: URL,
        bundled: Snapshot?,
        fetcher: DataFetching = URLSessionFetcher()
    ) {
        self.baseURL = baseURL
        self.mirrorURL = mirrorURL
        self.watcherURL = watcherURL
        self.branchURL = branchURL
        self.cacheDirectory = cacheDirectory
        self.bundled = bundled
        self.fetcher = fetcher
    }

    /// The last saved copy if its bills file decodes, otherwise the bundled snapshot. A bundled snapshot that is newer
    /// than the saved copy (the app was updated since) wins.
    public func cached() -> Snapshot? {
        guard let saved = saved() else { return bundled }
        if let bundled, Self.isNewer(bundled.tracker.generatedAt, than: saved.tracker.generatedAt) {
            return bundled
        }
        return saved
    }

    /// The download's list was empty although a copy with bills exists, so it was not used.
    public struct EmptyBillList: Error, Equatable {
        public init() {}
    }

    /// Downloads fresh data. `bills.json` is required: if it fails or does not decode this throws and the cache is
    /// left as it was. A failed `live.json` or `buzz.json` keeps the previous one. Whatever arrived is saved.
    public func refresh() async throws -> Snapshot {
        async let billsResult = download("bills")
        async let liveResult = download("live")
        async let buzzResult = download("buzz")
        async let namesResult = download("names")
        async let commonResult = download("common_names")
        async let watcherResult = downloadWatcher()
        let (bills, live, buzz, watcher) = await (billsResult, liveResult, buzzResult, watcherResult)
        let (names, common) = await (namesResult, commonResult)

        let billsData = try bills.get()
        let tracker = try JSONDecoder().decode(TrackerData.self, from: billsData)
        let previous = cached() ?? bundled
        // An empty list is almost certainly a bad publish, not Congress having nothing to track.
        if tracker.bills.isEmpty, previous?.tracker.bills.isEmpty == false {
            throw EmptyBillList()
        }

        var freshLive = Self.decoded(LiveData.self, from: live)
        if let watched = watcher.flatMap({ Self.decoded(LiveData.self, from: $0) })?.value {
            let both = freshLive.map { LiveData.combined(github: $0.value, watcher: watched) } ?? watched
            freshLive = (try? JSONEncoder().encode(both)).map { ($0, both) }
        }
        if freshLive?.value.isOlder(than: previous?.live) == true { freshLive = nil }
        let freshBuzz = Self.decoded(BuzzData.self, from: buzz)
        let freshNames = Self.decoded(NamesData.self, from: names)
        let freshCommon = Self.decoded([String: String].self, from: common)

        let snapshot = Snapshot(
            tracker: tracker,
            live: freshLive?.value ?? previous?.live,
            buzz: freshBuzz?.value ?? previous?.buzz,
            names: freshNames?.value ?? previous?.names,
            commonNames: freshCommon?.value ?? previous?.commonNames
        )

        try FileManager.default.createDirectory(at: cacheDirectory, withIntermediateDirectories: true)
        try save(billsData, as: "bills")
        if let freshLive { try save(freshLive.data, as: "live") }
        if let freshBuzz { try save(freshBuzz.data, as: "buzz") }
        if let freshNames { try save(freshNames.data, as: "names") }
        if let freshCommon { try save(freshCommon.data, as: "common_names") }
        return snapshot
    }

    /// The bills of `ids` from the list of every bill, for those not on the page. The files are several megabytes, so
    /// they are read only when asked and nothing of them is saved. Throws when the list cannot be read; without the
    /// cards the bills still show, with less on them.
    public func otherBills(_ ids: Set<String>) async throws -> [Bill] {
        async let lists = bothCongresses(BillList.self, "index", branch: "bill-index", congress: \.congress)
        async let cards = bothCongresses(CardSet.self, "cards", branch: "bill-cards", congress: \.congress)
        let found = try await lists
        return OtherBills.build(ids: ids, lists: found, cards: (try? await cards) ?? [])
    }

    /// A file of the sitting Congress and, once there is one, the same file of the last.
    private func bothCongresses<T: Decodable>(_ type: T.Type, _ name: String, branch: String,
                                              congress: (T) -> Int) async throws -> [T] {
        let now = try await big(type, name, branch: branch)
        let last = congress(now) - 1
        guard last >= Rules.firstCongress else { return [now] }
        let older = try? await big(type, "\(name)-\(last)", file: name, branch: "\(branch)-\(last)")
        return [now] + (older.map { [$0] } ?? [])
    }

    /// The branch's own copy, or Cloudflare's when that does not answer. `file` is the name on the branch.
    private func big<T: Decodable>(_ type: T.Type, _ name: String, file: String? = nil, branch: String) async throws -> T {
        let data: Data
        do {
            data = try await fetcher.data(from: branchURL.appending(path: "\(branch)/\(file ?? name).json"))
        } catch {
            guard let mirrorURL else { throw error }
            data = try await fetcher.data(from: mirrorURL.appending(path: "\(name).json"))
        }
        return try JSONDecoder().decode(type, from: data)
    }

    private func downloadWatcher() async -> Result<Data, Error>? {
        guard let watcherURL else { return nil }
        do {
            return .success(try await fetcher.data(from: watcherURL))
        } catch {
            return .failure(error)
        }
    }

    /// The raw bytes and their decoded value, or nil if the download failed or does not decode.
    private static func decoded<T: Decodable>(_ type: T.Type, from result: Result<Data, Error>) -> (data: Data, value: T)? {
        guard let data = try? result.get(), let value = try? JSONDecoder().decode(type, from: data) else { return nil }
        return (data, value)
    }

    /// The newer of GitHub's copy and Cloudflare's. A copy that does not download or has no date loses.
    private func download(_ name: String) async -> Result<Data, Error> {
        async let mirrored = mirrorURL == nil ? nil : fetch(name, from: mirrorURL!)
        let original = await fetch(name, from: baseURL)
        guard let copy = try? await mirrored?.get() else { return original }
        guard let data = try? original.get() else { return .success(copy) }
        return Self.isNewer(Self.stamp(copy), than: Self.stamp(data)) ? .success(copy) : original
    }

    private func fetch(_ name: String, from base: URL) async -> Result<Data, Error> {
        do {
            return .success(try await fetcher.data(from: base.appending(path: "\(name).json")))
        } catch {
            return .failure(error)
        }
    }

    /// When a data file was made: `bills.json` says `generatedAt`, the other two `checkedAt`.
    private static func stamp(_ data: Data) -> String? {
        struct Stamp: Decodable {
            var generatedAt: String?
            var checkedAt: String?
        }
        let found = try? JSONDecoder().decode(Stamp.self, from: data)
        return found?.generatedAt ?? found?.checkedAt
    }

    /// Whether `a` is a later `generatedAt` than `b`. A missing one is older than any date.
    private static func isNewer(_ a: String?, than b: String?) -> Bool {
        guard let a else { return false }
        guard let b else { return true }
        if let first = try? Date(a, strategy: .iso8601), let second = try? Date(b, strategy: .iso8601) {
            return first > second
        }
        return a > b
    }

    private func fileURL(_ name: String) -> URL {
        cacheDirectory.appending(path: "\(name).json")
    }

    private func save(_ data: Data, as name: String) throws {
        try data.write(to: fileURL(name), options: .atomic)
    }

    private func saved() -> Snapshot? {
        guard let bills = try? Data(contentsOf: fileURL("bills")) else { return nil }
        return try? Snapshot.decode(
            bills: bills,
            live: try? Data(contentsOf: fileURL("live")),
            buzz: try? Data(contentsOf: fileURL("buzz")),
            names: try? Data(contentsOf: fileURL("names")),
            commonNames: try? Data(contentsOf: fileURL("common_names"))
        )
    }
}
