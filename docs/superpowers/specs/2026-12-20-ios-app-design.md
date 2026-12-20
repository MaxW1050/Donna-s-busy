# Donna's busy as an iPhone app

## Intent
Put the bill tracker on the user's phone as a real iPhone app that reads the same data the site already gathers,
and that can later go to the App Store. First, fix the problems the codebase review found so the app is built on
data that stays right after the 119th Congress ends on Jan 3, 2027.

## Goals
- Phase 1 (review fixes; the site looks the same):
  1. The live and buzz pollers ignore bills whose Congress has ended, and the live poller reads the Senate vote list
     of the Congress and session that is actually sitting (today it picks it by calendar year, so in 2027 it would
     read 2025's votes and date them 2027).
  2. A workflow whose push fails three times fails (today it shows green and the data never lands).
  3. A shared link with an unknown filter or sort value ignores that value (today: empty list, blank sort box).
  4. Every data file also has a plain JSON copy (`data/bills.json`, `data/live.json`, `data/buzz.json`) next to the
     JavaScript one, and each bill carries its `congress` number. The JSON copy is always in step with the `.js` file.
  5. README matches the code (file list, no light theme, JSON copies).
- Phase 2 (the app): a native SwiftUI iPhone app in `ios/` with an Xcode project the user opens and runs.
  - The same list of bill cards in the same dark colors and font (Figtree): number, House/Senate bill link, title,
    two-line summary, the five-station line that fills in as it scrolls into view (spark, halo, pulsing waiting
    station, popup, green/red outcome), tap a station for its note, History and companion that fold open,
    latest update, tally, search, chamber filter and sort (Media buzz, Most progress, Least progress, Recent),
    the five steps in an info sheet.
  - Data downloads from the GitHub Pages site at launch and on pull-to-refresh, the last copy is kept for offline
    use, and a snapshot ships inside the app so the first launch is never empty.
  - The display rules (stations, tooltips, popups, party colors, tally, sort) are a port of the page's, and a test
    checks the port against the page itself, run on the real data.

## Non-goals
- No notifications, widgets, iPad layout, accounts or App Store submission (icon is a placeholder) in this round.
- No new server: GitHub Actions and Pages stay the backend.
- No change to how a bill's stage is decided.
- No "expired" look for 119th bills after Jan 3 (a design question for the user, raised separately).

## Anti-goals
- An app that is the website in a frame.
- An app whose rules quietly differ from the site's (a station or tooltip that disagrees with the web page).

## Constraints
- Pipelines stay Python standard library only; site stays build-free and still opens from disk.
- No Mac in this session: no Xcode, no simulator. The app is written blind; whatever can be checked on Linux
  (data decoding, display rules) is checked with the Swift toolchain for Linux if the network allows it.
- iOS 18+ (my call: it adds the scroll-visibility API the scroll-in animation needs), iPhone, Swift 5 language mode, SwiftUI, no third-party packages.
- Data URL: `https://maxw1050.github.io/Donna-s-busy/data/{bills,live,buzz}.json`.
- Subagents run on Sonnet (the user's request).

## Approaches
1. **Native SwiftUI app (chosen).** Real translation: feels native (pull to refresh, native search, tap tooltips),
   acceptable to App Store review. Cost: the display rules and animation are rewritten in Swift, so a parity test
   is needed.
2. Web page inside an app shell (WKWebView). A day's work and always identical to the site, but Apple often rejects
   apps that are just a website, and it would not feel native.
3. Cross-platform (React Native, Capacitor, Flutter). Adds a toolchain for no benefit when only iOS is wanted.

## Decided
- Build by agents, as the user asked: a translator agent writes each piece; a design agent reviews each piece against
  this doc and screenshots of the live site at phone width, and may fix small things itself; the orchestrator
  (main session) relays between them, settles disagreements against this doc, and commits.
- Layout: `ios/DonnaCore` (Swift package: models, loading, display rules; Foundation only, so it builds and tests on
  Linux) and `ios/DonnasBusy` (SwiftUI app) with `ios/DonnasBusy.xcodeproj` referencing both.
- The parity test's expected values come from the real page: a Playwright script renders the site with a fixed
  clock over the committed data and records each bill's stations, labels, tooltips, popup and the list order.

## Left to the builder
- Exact SwiftUI structure, file split, and how the animation is timed, within the look above.
- How the offline copy is stored (Caches directory is fine).
