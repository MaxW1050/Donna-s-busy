# Donna's busy for iPhone

A native SwiftUI app that shows the same bills as the website, from the same data.

Unlike the website, the app shows no news: no headlines, no unofficial results from news reports, and no sort menu.
The most talked-about bills come first, above the Senate, House and President groups.

## Run it

1. On a Mac, install Xcode (from the Mac App Store, Xcode 26 or later).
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
  Assets.xcassets          App icon (a placeholder from the site's favicon) and accent color
Config/Info.plist          Registers the fonts; every other setting is in the project's build settings
tools/make_golden.mjs      Rebuilds golden.json from the web page
```

## Where the data comes from

The GitHub Actions that update the website also write `data/bills.json`, `data/live.json`, `data/app_buzz.json` (mention counts, no headlines) and
`data/names.json` (bill nicknames). Search also reads `data/common_names.json`, a short hand-kept list.
The app downloads them from `https://maxw1050.github.io/Donna-s-busy/data/` when it opens, when you pull down to
refresh, and when you come back to it after 10 minutes. It keeps the last copy for offline use, and the app also ships
with the copy that was in the repository when it was built, so the first launch is never empty.

## Tests

```bash
cd ios/DonnaCore && swift test
```

In Xcode: open `ios/DonnaCore/Package.swift` and press ⌘U.

When the web page's display rules change (`js/app.js`), port the change to `DonnaCore/Sources/DonnaCore/Rules.swift`
and rebuild the expected output: `node ios/tools/make_golden.mjs` (add `--refresh` to also take the current
`data/*.json`). Needs Node and Playwright.

## Check on the first run

- The lines on the first screen fill in when the app opens (they rely on iOS reporting which lines are visible; a
  fallback plays them after half a second if it doesn't).
- Scrolling down plays each line once; scrolling back up shows them finished.
- Tapping a station shows its note in a bubble that stays on screen; tapping elsewhere hides it.
- The source links ("Congress.gov") have a dashed underline (some iOS versions draw it solid).
- Settings, Accessibility, Motion, Reduce Motion: lines are drawn finished, with no pulse.
