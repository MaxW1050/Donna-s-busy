# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

A static tracker for 119th Congress bills (GitHub Pages) plus a native iPhone app that shows the same bills without anything from the news. `README.md` explains the user-facing behavior (colors, companions, superseded bills, how a step is decided); read it before changing display or status rules.

**Stack:** plain HTML, CSS and JavaScript (no framework or build), Python 3 standard library for the data scripts, SwiftUI for the iPhone app.

**Design system:** dark theme, Figtree font. Every color is a CSS variable in `:root` at the top of `css/styles.css` (`--law` purple for progress, `--ok` green for law, `--bad` red for a final no, `--session` orange for "In session", `--gone` grey for superseded). Use these variables, not new hex values, and keep the iOS `Theme.swift` colors matching them.

## How the pieces connect

```
GitHub Actions -> data/ on main -> GitHub Pages ------------------+
      |                                                          |
      +- publish_data.py -> donna-data (newer copy) -------------+
                                                                 v
worker/ (Durable Object) -> donna-live/live.json ---------> page + iPhone app
  ^  reads: House Clerk, news feeds
  +- watcher-read.yml sends it: AP, Reuters, Senate
  +- minute cron: restarts the watcher, starts the 5 data jobs (src/timer.js)
```

`donna-data` and `donna-live` are Cloudflare Pages projects. Merging does not deploy `worker/`: run `npx wrangler deploy` there. `worker/README.md` has the watcher's setup, off switch and limits.

## Commands

```bash
python3 -m unittest discover -s tests                     # all Python tests (offline, stdlib only)
python3 -m unittest discover -s tests -p "test_twins.py"  # one test file
node tests/pairs.test.mjs                                 # browser check of paired/superseded drawing (needs Playwright)
node tests/live.test.mjs                                  # browser check of the watcher's live file on the page
node tests/data.test.mjs                                  # browser check of GitHub's copy against Cloudflare's
node tests/search.test.mjs                                # browser check of page order and search
node tests/desk.test.mjs                                  # browser check of bills on the President's desk
node tests/card_text.test.mjs                             # browser check of headlines, More and official titles
(cd worker && npm test)                                   # vote watcher tests (Node only, no packages)
cd ios/DonnaCore && swift test                            # iOS rules and parity tests (also builds on Linux)
node ios/tools/make_golden.mjs [--refresh]                # rebuild ios golden.json from the web page (needs Playwright)
```

No build, lint or install step. `index.html` opens straight from disk. `update_bills.py`, `poll_live.py` and `poll_buzz.py` take `--offline DIR` to read saved responses, but they still write into `data/`, so run `git checkout data/` afterwards.

## Gotchas

- The page draws at once from GitHub's copy. `js/data.js` then asks Cloudflare for `stamps.json`, downloads only newer files, and `refresh()` in `js/app.js` takes them in. A new data file the page or app reads must be added to `scripts/publish_data.py`.
- Scheduled workflows commit generated data straight to `main` all day. Everything in `data/` except `feeds.json` and `common_names.json` is generated. `common_names.json` is a short hand-kept list for search (a name people use → words the titles use, such as "obamacare" → "affordable care act"); it changes no bill's data. There is no hand-kept list of bills and no hand corrections: fix the rule in `scripts/`, not one bill.
- The list of every bill is not in `data/`: `scripts/update_index.py` replaces the single commit on the `bill-index` branch. Full cards for search results work the same way (`scripts/update_cards.py`, `bill-cards` branch).
- Each generated `data/*.js` file (what the page loads) has a `.json` twin (what the iPhone app downloads, except the bill list: the app's own is `data/app/bills.json`). `scripts/datafiles.py` keeps them in step.
- Every workflow runs the unit tests first, so a failing test stops data from publishing.
- The display rules exist twice: `js/app.js` and `ios/DonnaCore/Sources/DonnaCore/Rules.swift`. `ParityTests` checks the Swift side against `golden.json`. `main` built and ran in the Xcode 27.3 simulator on 2026-12-28; Swift edited since then without a Mac is not compiled until someone builds it.
- Party colors come from `CONTROL` at the top of `js/app.js`, keyed by Congress, and `Control.byCongress` in `Stage.swift`. Add a line to both for each new Congress.
- Bill numbers repeat each Congress. A 119th bill's id is bare (`hr1`); later ones carry the Congress (`120-hr1`): use `entry_id` in `scripts/update_bills.py`, never type + number. After Jan 3, 2027 the finished list and cards stay on the `bill-index-119` and `bill-cards-119` branches, and the pollers credit only the sitting Congress.

## Working rules

- Run the Python tests and `git pull --rebase` before every push.
- A display-rule change in `js/app.js` is not done until it is ported to `Rules.swift` and `golden.json` is regenerated.
- The website and the app stay in step **except for news**. The app reads one source (addresses only in `AppAddresses.swift`): `data/app/bills.json` and the watcher's `live-app.json`, never `buzz.json` or news reports. Don't add anything from a news feed to what the app downloads, bundles or shows.
- Keep the pollers gentle: few requests, pauses between them, stop quietly on any error. One failing feed must not stop the others.
- Keep scripts standard-library only and tests offline (saved responses in `tests/fixtures`).
- The repository is public. Keys live only in GitHub Actions secrets (`docs/security-setup.md`), never in a file.
- For visual changes (`css/styles.css`, how `js/app.js` draws a card, the iOS views, README layout), start with the `frontend-design:frontend-design` skill. Review with `design:design-critique`, and run `design:accessibility-review` after changes to colors, contrast or touch targets.
- Before calling a change finished, run `simplify`; run `code-review` before a pull request. Avoid per-keystroke or per-frame work that could be done once (see `prep()` in `js/app.js`).
- Use the superpowers skills: `superpowers:brainstorming` before building anything new, `superpowers:systematic-debugging` for bugs and failing tests, `superpowers:test-driven-development` for behavior changes, and `superpowers:verification-before-completion` before saying work is done.
- Every change reaches `main` through a pull request: always open one before merging. Never push straight to `main` (the scheduled data workflows are the exception).
- Always ask before merging, and merge only after a yes.
- Give everything you name a name that says what it is or what is being added, as far as possible: branches, commits, pull requests, files, functions, variables, tests and session titles. Rename a randomly generated one (such as a `claude/adjective-name-xyz` branch) before pushing to it.
- Whenever you mention or ask about a merge, say exactly what is being merged (each change, not just the branch name) and into which branch.
