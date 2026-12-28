import Foundation
import XCTest
@testable import DonnaCore

struct FakeFetcher: DataFetching {
    struct Failure: Error {}
    var responses: [URL: Data]

    func data(from url: URL) async throws -> Data {
        guard let data = responses[url] else { throw Failure() }
        return data
    }
}

/// Answers nothing from `responses` it does not have, and remembers every address asked for.
private final class RecordingFetcher: DataFetching, @unchecked Sendable {
    private let lock = NSLock()
    private var urls: [URL] = []
    let responses: [URL: Data]

    init(responses: [URL: Data] = [:]) { self.responses = responses }

    var requested: [String] {
        lock.lock(); defer { lock.unlock() }
        return urls.map(\.absoluteString).sorted()
    }

    func data(from url: URL) async throws -> Data {
        record(url)
        guard let data = responses[url] else { throw FakeFetcher.Failure() }
        return data
    }

    private func record(_ url: URL) {
        lock.lock(); defer { lock.unlock() }
        urls.append(url)
    }
}

final class LoaderTests: XCTestCase {
    private let base = URL(string: "https://example.test/data/")!
    private var directory = URL(fileURLWithPath: "/")

    override func setUpWithError() throws {
        directory = FileManager.default.temporaryDirectory
            .appending(path: "DonnaCoreTests-\(UUID().uuidString)", directoryHint: .isDirectory)
    }

    override func tearDownWithError() throws {
        try? FileManager.default.removeItem(at: directory)
    }

    /// Where a file is downloaded from: the bill list is the app's own, without the news.
    private func url(_ name: String) -> URL { base.appending(path: name == "bills" ? "app/bills.json" : "\(name).json") }

    private func loader(_ responses: [String: Data], bundled: Snapshot? = nil) -> SnapshotLoader {
        let mapped = Dictionary(uniqueKeysWithValues: responses.map { (url($0.key), $0.value) })
        return SnapshotLoader(baseURL: base, cacheDirectory: directory, bundled: bundled, fetcher: FakeFetcher(responses: mapped))
    }

    private func fixtures() throws -> [String: Data] {
        ["bills": try Fixture.data("bills"), "live": try Fixture.data("live")]
    }

    private func saved(_ name: String) -> Data? {
        try? Data(contentsOf: directory.appending(path: "\(name).json"))
    }

    func testRequestsOnlyAppFilesFromOwnDomain() async throws {
        let fetcher = RecordingFetcher()
        let loader = SnapshotLoader(cacheDirectory: directory, bundled: nil, fetcher: fetcher)
        _ = try? await loader.refresh()
        XCTAssertEqual(fetcher.requested, [
            "https://donna-data.pages.dev/data/app/bills.json",
            "https://donna-data.pages.dev/data/common_names.json",
            "https://donna-data.pages.dev/data/live.json",
            "https://donna-data.pages.dev/data/names.json",
            "https://donna-live.pages.dev/live-app.json",
        ])
        XCTAssertFalse(fetcher.requested.contains { $0.contains("buzz") || $0.contains("github") })
    }

    func testFailedRefreshKeepsSavedCopy() async throws {
        let first = try await loader(fixtures()).refresh()
        do { _ = try await loader([:]).refresh(); XCTFail("expected a throw") } catch {}
        XCTAssertEqual(loader([:]).cached(), first)
    }

    func testBundledSnapshotHasNoNews() throws {
        var asked: [String] = []
        let bundled = try XCTUnwrap(Snapshot.bundled { name in
            asked.append(name)
            return try? Fixture.data(name)
        })
        XCTAssertEqual(asked.sorted(), ["bills", "common_names", "live", "names"])
        XCTAssertNil(bundled.buzz)
        let rules = Rules(snapshot: bundled, now: .now)
        XCTAssertTrue(bundled.tracker.bills.allSatisfy { rules.headlines($0).isEmpty })
    }

    func testHeadlinesAnEarlierInstallSavedAreNotShown() async throws {
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        try Fixture.data("bills").write(to: directory.appending(path: "bills.json"))
        try Fixture.data("buzz").write(to: directory.appending(path: "buzz.json"))
        XCTAssertNil(try XCTUnwrap(loader([:]).cached()).buzz)
        XCTAssertEqual(SnapshotLoader.appCacheDirectory.lastPathComponent, "SnapshotGov")
    }

    func testNewsReportsInALiveFileAreDropped() async throws {
        var files = try fixtures()
        files["live"] = Data(#"{"bills":{},"checkedAt":"2026-12-20T11:00:00Z","reports":[{"bill":"a","chamber":"House","outcome":"passed","outlets":["AP"],"at":"2026-12-20T11:00:00Z"}]}"#.utf8)
        let snapshot = try await loader(files).refresh()
        XCTAssertEqual(snapshot.live?.reports, [])
        XCTAssertEqual(loader([:]).cached()?.live?.reports, [])
        XCTAssertFalse(String(decoding: try XCTUnwrap(saved("live")), as: UTF8.self).contains("AP"))
    }

    func testRefreshDownloadsAndSavesTheBillsAndLiveFiles() async throws {
        let files = try fixtures()
        let snapshot = try await loader(files).refresh()
        XCTAssertFalse(snapshot.tracker.bills.isEmpty)
        XCTAssertNotNil(snapshot.live)
        XCTAssertNil(snapshot.buzz)
        XCTAssertEqual(saved("bills"), files["bills"])
        XCTAssertNotNil(saved("live"))
        let again = try XCTUnwrap(loader([:]).cached())
        XCTAssertEqual(again, snapshot)
    }

    func testTheNamesBillsGoByAreDownloadedAndKept() async throws {
        var files = try fixtures()
        files["names"] = Data(#"{"congress":119,"bills":{"hr1":{"names":["penny act"]}}}"#.utf8)
        files["common_names"] = Data(#"{"obamacare":"affordable care act"}"#.utf8)
        let snapshot = try await loader(files).refresh()
        XCTAssertEqual(snapshot.names?.bills["hr1"]?.names, ["penny act"])
        XCTAssertEqual(snapshot.commonNames, ["obamacare": "affordable care act"])
        XCTAssertEqual(try XCTUnwrap(loader([:]).cached()), snapshot)
        let offline = try await loader(try fixtures()).refresh()  // the two do not download: the last ones stay
        XCTAssertEqual(offline.commonNames, snapshot.commonNames)
    }

    func testLiveFailureKeepsCachedLive() async throws {
        var files = try fixtures()
        _ = try await loader(files).refresh()
        let oldLive = try JSONDecoder().decode(LiveData.self, from: files["live"]!)
        let kept = saved("live")
        files["live"] = nil  // 404
        let snapshot = try await loader(files).refresh()
        XCTAssertEqual(snapshot.live, oldLive)
        XCTAssertEqual(saved("live"), kept)
    }

    func testAnUndecodableLiveFileKeepsTheCachedOne() async throws {
        let files = try fixtures()
        let first = try await loader(files).refresh()
        let kept = saved("live")
        var broken = files
        broken["live"] = Data("<html>not json</html>".utf8)
        let second = try await loader(broken).refresh()
        XCTAssertEqual(second.live, first.live)
        XCTAssertEqual(saved("live"), kept)
    }

    func testAnOlderLiveCopyIsIgnored() async throws {
        var files = try fixtures()
        files["live"] = Data(#"{"bills":{},"checkedAt":"2026-12-20T20:05:00Z","senateNext":"new"}"#.utf8)
        _ = try await loader(files).refresh()
        let newer = saved("live")
        files["live"] = Data(#"{"bills":{},"checkedAt":"2026-12-20T20:00:00Z","senateNext":"old"}"#.utf8)
        let snapshot = try await loader(files).refresh()
        XCTAssertEqual(snapshot.live?.senateNext, "new")
        XCTAssertEqual(saved("live"), newer)
    }

    func testTheWatchersCopyIsAddedToThePublishedOne() async throws {
        let watcher = URL(string: "https://watch.test/live-app.json")!
        var files = try fixtures()
        files["live"] = Data(#"{"bills":{"a":{"note":"old","at":"2026-12-20T10:00"},"b":{"note":"g","at":"2026-12-20T10:00"}},"checkedAt":"2026-12-20T10:00:00Z","houseNext":"g"}"#.utf8)
        var mapped = Dictionary(uniqueKeysWithValues: files.map { (url($0.key), $0.value) })
        mapped[watcher] = Data(#"{"bills":{"a":{"note":"new","at":"2026-12-20T11:00"}},"checkedAt":"2026-12-20T11:00:00Z","houseNext":"w","reports":[{"bill":"a","chamber":"House","outcome":"passed","outlets":["AP"],"at":"2026-12-20T11:00:00Z"}]}"#.utf8)
        let loader = SnapshotLoader(baseURL: base, watcherURL: watcher, cacheDirectory: directory, bundled: nil, fetcher: FakeFetcher(responses: mapped))
        let live = try await loader.refresh().live
        XCTAssertEqual(live?.bills["a"]?.note, "new")
        XCTAssertEqual(live?.bills["b"]?.note, "g")
        XCTAssertEqual(live?.houseNext, "w")
        XCTAssertEqual(live?.reports, [])
        XCTAssertEqual(loader.cached()?.live, live)
    }

    func testLiveFailureWithNoCacheFallsBackToBundled() async throws {
        let bundled = try Snapshot.decode(bills: Fixture.data("bills"), live: Fixture.data("live"))
        var files = try fixtures()
        files["live"] = nil
        let snapshot = try await loader(files, bundled: bundled).refresh()
        XCTAssertEqual(snapshot.live, bundled.live)
        XCTAssertNil(saved("live"))
    }

    func testBillsFailureThrowsAndLeavesCacheUntouched() async throws {
        let files = try fixtures()
        _ = try await loader(files).refresh()
        let before = saved("bills")
        let liveBefore = saved("live")

        var missing = files
        missing["bills"] = nil
        do { _ = try await loader(missing).refresh(); XCTFail("expected a throw") } catch {}

        var garbage = files
        garbage["bills"] = Data("{\"bills\": 5}".utf8)
        garbage["live"] = Data(#"{"bills":{},"checkedAt":"new"}"#.utf8)
        do { _ = try await loader(garbage).refresh(); XCTFail("expected a throw") } catch {}

        XCTAssertEqual(saved("bills"), before)
        XCTAssertEqual(saved("live"), liveBefore)
    }

    func testBillsFailureOnFirstRunCreatesNothing() async {
        do { _ = try await loader([:]).refresh(); XCTFail("expected a throw") } catch {}
        XCTAssertNil(saved("bills"))
    }

    func testCachedFallsBackToBundled() throws {
        XCTAssertNil(loader([:]).cached())
        let bundled = try Snapshot.decode(bills: Fixture.data("bills"), live: nil)
        XCTAssertEqual(loader([:], bundled: bundled).cached(), bundled)
    }

    func testCachedIgnoresUndecodableSavedBills() throws {
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        try Data("oops".utf8).write(to: directory.appending(path: "bills.json"))
        let bundled = try Snapshot.decode(bills: Fixture.data("bills"), live: nil)
        XCTAssertEqual(loader([:], bundled: bundled).cached(), bundled)
    }

    func testRefreshCreatesCacheDirectory() async throws {
        XCTAssertFalse(FileManager.default.fileExists(atPath: directory.path))
        _ = try await loader(fixtures()).refresh()
        XCTAssertTrue(FileManager.default.fileExists(atPath: directory.path))
    }

    func testEmptyBillListKeepsTheCache() async throws {
        let files = try fixtures()
        _ = try await loader(files).refresh()
        var empty = files
        empty["bills"] = Data(#"{"generatedAt":"2099-01-01T00:00:00Z","bills":[]}"#.utf8)
        do { _ = try await loader(empty).refresh(); XCTFail("expected a throw") } catch is SnapshotLoader.EmptyBillList {}
        XCTAssertEqual(saved("bills"), files["bills"])
    }

    func testEmptyBillListIsFineWhenThereIsNothingToKeep() async throws {
        let snapshot = try await loader(["bills": Data(#"{"bills":[]}"#.utf8)]).refresh()
        XCTAssertTrue(snapshot.tracker.bills.isEmpty)
    }

    func testBundledSnapshotWinsWhenItIsNewerThanTheSavedCopy() async throws {
        let files = try fixtures()
        _ = try await loader(files).refresh()
        let saved = try Snapshot.decode(bills: files["bills"]!, live: nil)
        var newer = saved
        newer.tracker.generatedAt = "2099-01-01T00:00:00Z"
        XCTAssertEqual(loader([:], bundled: newer).cached(), newer)
        var older = saved
        older.tracker.generatedAt = "2000-01-01T00:00:00Z"
        XCTAssertEqual(loader([:], bundled: older).cached()?.tracker.generatedAt, saved.tracker.generatedAt)
        var same = saved
        same.tracker.bills = []
        XCTAssertEqual(loader([:], bundled: same).cached()?.tracker.bills.count, saved.tracker.bills.count)
    }
}
