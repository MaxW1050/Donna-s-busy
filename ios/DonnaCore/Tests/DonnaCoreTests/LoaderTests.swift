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

    private func url(_ name: String) -> URL { base.appending(path: "\(name).json") }

    private func loader(_ responses: [String: Data], bundled: Snapshot? = nil) -> SnapshotLoader {
        let mapped = Dictionary(uniqueKeysWithValues: responses.map { (url($0.key), $0.value) })
        return SnapshotLoader(baseURL: base, cacheDirectory: directory, bundled: bundled, fetcher: FakeFetcher(responses: mapped))
    }

    private func fixtures() throws -> [String: Data] {
        ["bills": try Fixture.data("bills"), "live": try Fixture.data("live"), "buzz": try Fixture.data("buzz")]
    }

    private func saved(_ name: String) -> Data? {
        try? Data(contentsOf: directory.appending(path: "\(name).json"))
    }

    /// GitHub's copy plus a Cloudflare one whose `bills.json` carries `stamp`.
    private func mirrored(_ stamp: String?) async throws -> (Snapshot, Data) {
        let mirror = URL(string: "https://mirror.test/data/")!
        var files = try fixtures()
        files["bills"] = Data(#"{"generatedAt":"2026-12-20T12:00:00Z","source":"GitHub","bills":[]}"#.utf8)
        var responses = Dictionary(uniqueKeysWithValues: files.map { (url($0.key), $0.value) })
        let copy = Data(#"{"generatedAt":"\#(stamp ?? "")","source":"Cloudflare","bills":[]}"#.utf8)
        if stamp != nil { responses[mirror.appending(path: "bills.json")] = copy }
        let loader = SnapshotLoader(baseURL: base, mirrorURL: mirror, cacheDirectory: directory, bundled: nil,
                                    fetcher: FakeFetcher(responses: responses))
        let snapshot = try await loader.refresh()
        return (snapshot, try XCTUnwrap(saved("bills")))
    }

    func testTheNewerOfTheTwoCopiesIsUsedAndSaved() async throws {
        let newer = try await mirrored("2026-12-20T13:00:00Z")
        XCTAssertEqual(newer.0.tracker.source, "Cloudflare")
        XCTAssertTrue(String(decoding: newer.1, as: UTF8.self).contains("Cloudflare"))
        let older = try await mirrored("2026-12-20T11:00:00Z")
        XCTAssertEqual(older.0.tracker.source, "GitHub")
        let missing = try await mirrored(nil)
        XCTAssertEqual(missing.0.tracker.source, "GitHub")
    }

    func testRefreshDownloadsAndSavesAllThree() async throws {
        let files = try fixtures()
        let snapshot = try await loader(files).refresh()
        XCTAssertFalse(snapshot.tracker.bills.isEmpty)
        XCTAssertNotNil(snapshot.live)
        XCTAssertEqual(snapshot.buzz?.counts["hr185"], 37)
        XCTAssertEqual(saved("bills"), files["bills"])
        XCTAssertEqual(saved("live"), files["live"])
        XCTAssertEqual(saved("buzz"), files["buzz"])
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
        files["live"] = nil  // 404
        files["buzz"] = Data(#"{"counts":{"hr185":99},"window":"7d"}"#.utf8)
        let snapshot = try await loader(files).refresh()
        XCTAssertEqual(snapshot.live, oldLive)
        XCTAssertEqual(snapshot.buzz?.counts["hr185"], 99)
        XCTAssertEqual(saved("live"), try fixtures()["live"])
    }

    func testUndecodableLiveAndBuzzKeepCachedOnes() async throws {
        let files = try fixtures()
        let first = try await loader(files).refresh()
        var broken = files
        broken["live"] = Data("<html>not json</html>".utf8)
        broken["buzz"] = Data("[]".utf8)
        let second = try await loader(broken).refresh()
        XCTAssertEqual(second.live, first.live)
        XCTAssertEqual(second.buzz, first.buzz)
        XCTAssertEqual(saved("live"), files["live"])
        XCTAssertEqual(saved("buzz"), files["buzz"])
    }

    func testAnOlderLiveCopyIsIgnored() async throws {
        var files = try fixtures()
        files["live"] = Data(#"{"bills":{},"checkedAt":"2026-12-20T20:05:00Z","senateNext":"new"}"#.utf8)
        _ = try await loader(files).refresh()
        let newer = files["live"]
        files["live"] = Data(#"{"bills":{},"checkedAt":"2026-12-20T20:00:00Z","senateNext":"old"}"#.utf8)
        let snapshot = try await loader(files).refresh()
        XCTAssertEqual(snapshot.live?.senateNext, "new")
        XCTAssertEqual(saved("live"), newer)
    }

    func testTheWatchersCopyIsAddedToGitHubs() async throws {
        let watcher = URL(string: "https://watch.test/live.json")!
        var files = try fixtures()
        files["live"] = Data(#"{"bills":{"a":{"note":"old","at":"2026-12-20T10:00"},"b":{"note":"g","at":"2026-12-20T10:00"}},"checkedAt":"2026-12-20T10:00:00Z","houseNext":"g"}"#.utf8)
        var mapped = Dictionary(uniqueKeysWithValues: files.map { (url($0.key), $0.value) })
        mapped[watcher] = Data(#"{"bills":{"a":{"note":"new","at":"2026-12-20T11:00"}},"checkedAt":"2026-12-20T11:00:00Z","houseNext":"w","reports":[{"bill":"a","chamber":"House","outcome":"passed","outlets":["AP"],"at":"2026-12-20T11:00:00Z"}]}"#.utf8)
        let loader = SnapshotLoader(baseURL: base, watcherURL: watcher, cacheDirectory: directory, bundled: nil, fetcher: FakeFetcher(responses: mapped))
        let live = try await loader.refresh().live
        XCTAssertEqual(live?.bills["a"]?.note, "new")
        XCTAssertEqual(live?.bills["b"]?.note, "g")
        XCTAssertEqual(live?.houseNext, "w")
        XCTAssertEqual(live?.reports.count, 1)
        XCTAssertEqual(loader.cached()?.live, live)
    }

    func testLiveFailureWithNoCacheFallsBackToBundled() async throws {
        let bundled = try Snapshot.decode(bills: Fixture.data("bills"), live: Fixture.data("live"), buzz: Fixture.data("buzz"))
        var files = try fixtures()
        files["live"] = nil
        files["buzz"] = nil
        let snapshot = try await loader(files, bundled: bundled).refresh()
        XCTAssertEqual(snapshot.live, bundled.live)
        XCTAssertEqual(snapshot.buzz, bundled.buzz)
        XCTAssertNil(saved("live"))
    }

    func testBillsFailureThrowsAndLeavesCacheUntouched() async throws {
        let files = try fixtures()
        _ = try await loader(files).refresh()
        let before = saved("bills")

        var missing = files
        missing["bills"] = nil
        do { _ = try await loader(missing).refresh(); XCTFail("expected a throw") } catch {}

        var garbage = files
        garbage["bills"] = Data("{\"bills\": 5}".utf8)
        garbage["live"] = Data(#"{"bills":{},"checkedAt":"new"}"#.utf8)
        do { _ = try await loader(garbage).refresh(); XCTFail("expected a throw") } catch {}

        XCTAssertEqual(saved("bills"), before)
        XCTAssertEqual(saved("live"), files["live"])
        XCTAssertEqual(saved("buzz"), files["buzz"])
    }

    func testBillsFailureOnFirstRunCreatesNothing() async {
        do { _ = try await loader([:]).refresh(); XCTFail("expected a throw") } catch {}
        XCTAssertNil(saved("bills"))
    }

    func testCachedFallsBackToBundled() throws {
        XCTAssertNil(loader([:]).cached())
        let bundled = try Snapshot.decode(bills: Fixture.data("bills"), live: nil, buzz: nil)
        XCTAssertEqual(loader([:], bundled: bundled).cached(), bundled)
    }

    func testCachedIgnoresUndecodableSavedBills() throws {
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        try Data("oops".utf8).write(to: directory.appending(path: "bills.json"))
        let bundled = try Snapshot.decode(bills: Fixture.data("bills"), live: nil, buzz: nil)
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
        let saved = try Snapshot.decode(bills: files["bills"]!, live: nil, buzz: nil)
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

    // MARK: The full list, for bills not on the page

    private let branches = URL(string: "https://raw.test/repo/")!
    private let mirror = URL(string: "https://mirror.test/data/")!

    private func list(_ congress: Int, number: Int) -> Data {
        Data(#"{"congress":\#(congress),"fields":["type","number","title","actionDate","action","stage"],"bills":[["hr",\#(number),"Act","2026-12-22","Passed House.","first"]]}"#.utf8)
    }

    private func otherBills(_ responses: [URL: Data], ids: Set<String>) async throws -> [String] {
        let loader = SnapshotLoader(baseURL: base, mirrorURL: mirror, branchURL: branches, cacheDirectory: directory,
                                    bundled: nil, fetcher: FakeFetcher(responses: responses))
        return try await loader.otherBills(ids).map(\.id).sorted()
    }

    func testOtherBillsComeFromTheBranchesOrTheMirror() async throws {
        let branch = try await otherBills([branches.appending(path: "bill-index/index.json"): list(119, number: 7)], ids: ["hr7"])
        XCTAssertEqual(branch, ["hr7"])
        let copy = try await otherBills([mirror.appending(path: "index.json"): list(119, number: 7)], ids: ["hr7"])
        XCTAssertEqual(copy, ["hr7"])
    }

    func testAfterANewCongressTheLastOnesListIsReadToo() async throws {
        let found = try await otherBills([
            branches.appending(path: "bill-index/index.json"): list(120, number: 1),
            branches.appending(path: "bill-index-119/index.json"): list(119, number: 7),
        ], ids: ["hr7", "120-hr1"])
        XCTAssertEqual(found, ["120-hr1", "hr7"])
    }

    func testNoListIsAFailure() async {
        do { _ = try await otherBills([:], ids: ["hr7"]); XCTFail("expected a throw") } catch {}
    }
}
