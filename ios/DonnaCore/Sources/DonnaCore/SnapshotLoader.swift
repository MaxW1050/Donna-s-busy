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
/// Nothing from the news is read: no headlines, and no reports from a live file.
public struct SnapshotLoader: Sendable {
    /// Where the app keeps its saved copy. An earlier install's folder, which may hold headlines, is never read.
    public static let appCacheDirectory = (FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first
        ?? FileManager.default.temporaryDirectory).appending(path: "SnapshotGov", directoryHint: .isDirectory)

    public let baseURL: URL
    /// The vote watcher's live file (worker/), added to the published one. Nil: not read.
    public let watcherURL: URL?
    public let cacheDirectory: URL
    public let bundled: Snapshot?
    private let fetcher: DataFetching

    public init(
        baseURL: URL = AppAddresses.data,
        watcherURL: URL? = AppAddresses.live,
        cacheDirectory: URL = SnapshotLoader.appCacheDirectory,
        bundled: Snapshot?,
        fetcher: DataFetching = URLSessionFetcher()
    ) {
        self.baseURL = baseURL
        self.watcherURL = watcherURL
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

    /// Downloads fresh data. The bill list (`app/bills.json`, saved as `bills.json`) is required: if it fails or does
    /// not decode this throws and the cache is left as it was. A failed `live.json` keeps the previous one. Whatever
    /// arrived is saved.
    public func refresh() async throws -> Snapshot {
        async let billsResult = download("app/bills")
        async let liveResult = download("live")
        async let namesResult = download("names")
        async let commonResult = download("common_names")
        async let watcherResult = downloadWatcher()
        let (bills, live, watcher) = await (billsResult, liveResult, watcherResult)
        let (names, common) = await (namesResult, commonResult)

        let billsData = try bills.get()
        let tracker = try JSONDecoder().decode(TrackerData.self, from: billsData)
        let previous = cached() ?? bundled
        // An empty list is almost certainly a bad publish, not Congress having nothing to track.
        if tracker.bills.isEmpty, previous?.tracker.bills.isEmpty == false {
            throw EmptyBillList()
        }

        var freshLive = Self.decoded(LiveData.self, from: live)?.value
        if let watched = watcher.flatMap({ Self.decoded(LiveData.self, from: $0)?.value }) {
            freshLive = freshLive.map { LiveData.combined(published: $0, watcher: watched) } ?? watched
        }
        if freshLive?.isOlder(than: previous?.live) == true { freshLive = nil }
        // The app's live file has no news reports. Should one carry them anyway, they are not shown or saved.
        freshLive?.reports = []
        let freshNames = Self.decoded(NamesData.self, from: names)
        let freshCommon = Self.decoded([String: String].self, from: common)

        let snapshot = Snapshot(
            tracker: tracker,
            live: freshLive ?? previous?.live,
            names: freshNames?.value ?? previous?.names,
            commonNames: freshCommon?.value ?? previous?.commonNames
        )

        try FileManager.default.createDirectory(at: cacheDirectory, withIntermediateDirectories: true)
        try save(billsData, as: "bills")
        if let freshLive { try save(JSONEncoder().encode(freshLive), as: "live") }
        if let freshNames { try save(freshNames.data, as: "names") }
        if let freshCommon { try save(freshCommon.data, as: "common_names") }
        return snapshot
    }

    private func fetch(_ url: URL) async -> Result<Data, Error> {
        do {
            return .success(try await fetcher.data(from: url))
        } catch {
            return .failure(error)
        }
    }

    private func download(_ path: String) async -> Result<Data, Error> {
        await fetch(baseURL.appending(path: "\(path).json"))
    }

    private func downloadWatcher() async -> Result<Data, Error>? {
        guard let watcherURL else { return nil }
        return await fetch(watcherURL)
    }

    /// The raw bytes and their decoded value, or nil if the download failed or does not decode.
    private static func decoded<T: Decodable>(_ type: T.Type, from result: Result<Data, Error>) -> (data: Data, value: T)? {
        guard let data = try? result.get(), let value = try? JSONDecoder().decode(type, from: data) else { return nil }
        return (data, value)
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
            names: try? Data(contentsOf: fileURL("names")),
            commonNames: try? Data(contentsOf: fileURL("common_names"))
        )
    }
}

extension Snapshot {
    /// The copy that ships inside the app, so the first launch is never empty. `contents` reads a bundled data file
    /// by name; headlines are not among them.
    public static func bundled(_ contents: (String) -> Data?) -> Snapshot? {
        guard let bills = contents("bills"),
              var snapshot = try? decode(bills: bills, live: contents("live"), names: contents("names"),
                                         commonNames: contents("common_names")) else { return nil }
        snapshot.live?.reports = []
        return snapshot
    }
}
