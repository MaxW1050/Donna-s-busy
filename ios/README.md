# Donna's busy for iPhone

A native SwiftUI app that shows the same bills as the website, the same way (plus a Share button on each bill), without anything from the news: no
headlines, no Media buzz order and no "per news reports" lines. It opens on Recently moved.

## Run it

1. On a Mac, install Xcode (from the Mac App Store, Xcode 26 or later, which Apple requires for uploads).
2. Open `ios/DonnasBusy.xcodeproj`.
3. Choose an iPhone simulator at the top of the window and press Run (⌘R).
4. To run on your own iPhone: select the DonnasBusy target, Signing & Capabilities, pick your Team (a free Apple ID works for your own phone), plug the phone in, choose it at the top, and press Run.

Some changes (for example the grey lines for superseded bills) were written without a Mac, so a build after them may stop on a compile error. Copy it to Claude and it gets fixed.

## What's where

```
DonnaCore/                 Swift package: data models, download and offline copy, the page's display rules,
                           the line animation's timing. Foundation only, so it builds and tests on Linux too.
  Tests/DonnaCoreTests/    Tests, including ParityTests: the rules must match what the web page shows
  Tests/.../Fixtures/      A frozen copy of the data, and golden.json (what the page showed for it)
DonnasBusy/                The SwiftUI app (every .swift file in this folder is part of the app)
  Fonts/                   Figtree (SIL Open Font License, see OFL.txt)
  PrivacyInfo.xcprivacy    Apple's privacy manifest: no tracking, nothing collected
  Assets.xcassets          App icon (the Capitol dome over a bill's progress line) and accent color
Config/Info.plist          Registers the fonts and answers Apple's encryption question; every other setting is in
                           the project's build settings
tools/make_golden.mjs      Rebuilds golden.json from the web page
```

## Where the data comes from

The app reads one copy of the data, from the addresses in `DonnaCore/Sources/DonnaCore/AppAddresses.swift`:

| File | What it holds |
|---|---|
| `data/app/bills.json` | The bill list, picked and ordered without the news. Also the copy bundled in the app |
| `data/live.json` | Floor notes and next session times, from the House Clerk and the Senate |
| `data/names.json`, `data/common_names.json` | Other names search knows bills by |
| `live-app.json` | The vote watcher's live file, without news reports |

It downloads them when it opens, when you pull down to refresh, and when you come back to it after 10 minutes. It keeps
the last copy for offline use, and ships with the copy that was in the repository when it was built, so the first launch
is never empty. It never reads `buzz.json`, drops any news report a live file carries, and opens only `https` links.

There is no domain of our own: the app reads from free Cloudflare Pages addresses, and installed apps keep using them,
so those projects have to stay. What is left before the first App Store upload is in
[docs/appstore/before-you-submit.md](../docs/appstore/before-you-submit.md).

## Tests

```bash
cd ios/DonnaCore && swift test
```

In Xcode: open `ios/DonnaCore/Package.swift` and press ⌘U.

When the web page's display rules change (`js/app.js`), port the change to `DonnaCore/Sources/DonnaCore/Rules.swift`
and rebuild the expected output: `node ios/tools/make_golden.mjs` (add `--refresh` to also take the current
`data/*.json`). The fixtures keep the website's headlines, so the rules stay checked against the whole page. Needs Node and Playwright.

## Check on the first run

- The lines on the first screen fill in when the app opens (they rely on iOS reporting which lines are visible; a
  fallback plays them after half a second if it doesn't).
- Scrolling down plays each line once; scrolling back up shows them finished.
- Tapping a station shows its note in a bubble that stays on screen; tapping elsewhere hides it.
- The source links ("Congress.gov") have a dashed underline (some iOS versions draw it solid).
- No headlines or "news reports" wording anywhere, including in airplane mode on first launch.
- "Recently moved" sits beside the chamber filter, and stacks above it at large text sizes.
- Settings, Accessibility, Motion, Reduce Motion: lines are drawn finished, with no pulse.
