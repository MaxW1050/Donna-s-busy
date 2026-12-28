import Foundation

/// Every address the app reads from or links to, in this one place. An installed app cannot be told a new address
/// without an update.
///
/// The data addresses are free Cloudflare Pages ones (no domain of our own), so those two projects have to stay, even
/// if a later update moves to a domain.
///
/// BEFORE THE FIRST APP STORE UPLOAD: set the privacy and support pages.
public enum AppAddresses {
    /// The folder of data files. No second copy: the app reads this one source.
    public static let data = URL(string: "https://donna-data.pages.dev/data/") ?? URL(fileURLWithPath: "/")
    /// The vote watcher's live file without news reports.
    public static let live = URL(string: "https://donna-live.pages.dev/live-app.json") ?? URL(fileURLWithPath: "/")
    /// The pages "How it works" links to. Nil until they are published: no link is drawn.
    public static let privacyPage: URL? = nil
    public static let supportPage: URL? = nil
}
