# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

A static tracker for bills in the 119th U.S. Congress (live at https://maxw1050.github.io/Donna-s-busy/), plus a native iPhone app that shows the same data. `README.md` covers the user-facing behavior (colors, companions, superseded bills, how a bill's step is decided); read it before changing display or status rules.

## Commands

```bash
python3 -m unittest discover -s tests                        # all Python tests (no network, stdlib only)
python3 -m unittest discover -s tests -p "test_twins.py"     # one test file
node tests/pairs.test.mjs                                    # browser check of paired/superseded drawing (needs Playwright)
cd ios/DonnaCore && swift test                               # iOS rules + ParityTests (builds on Linux too)
node ios/tools/make_golden.mjs [--refresh]                   # rebuild ios golden.json from the web page (needs Playwright)
CONGRESS_API_KEY=... python3 scripts/update_bills.py         # real update; needs a Congress.gov key
python3 scripts/update_bills.py --offline tests/fixtures     # all three scripts take --offline DIR (saved responses), but still WRITE data/*; git checkout data/ afterwards
```

There is no build, lint or package manager. `index.html` opens straight from disk.

## Architecture

Three scheduled GitHub Actions each run a Python script that rewrites generated data and commits it straight to `main`; GitHub Pages serves the repo as-is.

| Workflow | Script | Writes |
|---|---|---|
| `update-bills.yml` (30 min) | `scripts/update_bills.py` | `data/bills.*`, `data/twins.json` |
| `poll-live.yml` (5–15 min) | `scripts/poll_live.py` | `data/live.*` |
| `poll-buzz.yml` (hourly) | `scripts/poll_buzz.py` | `data/buzz.*`, `data/headlines.json` |

- **Input is `data/watchlist.json`** (which bills) and `data/feeds.json` (news sources). Everything else under `data/` is generated: never hand-edit it. Because bots commit to `main` constantly, `git pull --rebase` before pushing.
- **Every generated `.js` has a `.json` twin** with the same payload. The page loads the `.js` (`window.TRACKER`, `window.LIVE`, `window.BUZZ`) so it works from `file://`; the iPhone app downloads the `.json`. `scripts/datafiles.py` reads the `.js` and keeps the `.json` in step; a script run that changes nothing still refreshes the copy.
- **Each workflow runs the unit tests first**, so a failing test stops data updates from publishing.
- **`update_bills.py` is the core.** `analyze()` reads a bill's Congress.gov action log and decides its stage (introduced → committee → first → second → law, plus presented/vetoed/rejected flags); `build_bill()` assembles the record; `attach_twins()` pairs House/Senate companions. `scripts/twins.py` does the word-by-word text comparison, with a cap of 5 new comparisons per run and scores cached in `data/twins.json`. A bill that fails to load keeps its previous data.
- **The page is one IIFE in `js/app.js`** that renders everything from the `window.*` globals; no framework, no modules. Party colors for stations come from the `CONTROL` constant at the top (edit it when chamber control changes). `gone()` and `active()` decide the grey "superseded" state and are shared by cards, companion lines and tooltips.

## Web and iPhone must stay in sync

The display rules exist twice: `js/app.js` and `ios/DonnaCore/Sources/DonnaCore/Rules.swift`. `ParityTests` compares the Swift rules against `golden.json`, which `ios/tools/make_golden.mjs` produces by running the web page. When you change a display rule in `app.js`, port it to `Rules.swift`, then regenerate the golden file. The iOS app has been edited without a Mac, so a Swift change may not have been compiled in Xcode.

## Working rules

- Run `python3 -m unittest discover -s tests` before every push. The workflows run it too, and a failure blocks the data updates.
- `git pull --rebase` before pushing, since the workflows commit generated data to `main` all day.
- Never hand-edit generated files in `data/` (everything except `watchlist.json` and `feeds.json`). To add or change a bill, edit `data/watchlist.json`.
- A display-rule change in `js/app.js` is not done until it is ported to `Rules.swift` and `golden.json` is regenerated.
- Keep the pollers gentle: few requests, pauses between them, stop quietly on any error. A failing feed must never stop the others.
- The repository is public: no keys or secrets in any file. The API key lives only in the `CONGRESS_API_KEY` repository secret.
- Keep the scripts standard-library only, and keep tests offline (use saved responses in `tests/fixtures`).
- For any visual change (`css/styles.css`, how `js/app.js` draws a card, the iOS views, README layout), use the `frontend-design:frontend-design` skill first. Use `design:design-critique` to review the result and `design:accessibility-review` before finishing a change to colors, contrast or touch targets.
- Keep code efficient. Before calling a change finished, run the `simplify` skill (reuse, simplification, efficiency), and `code-review` before a pull request. The page loads whole data files and redraws cards, so avoid work per keystroke or per frame that could be done once (see `prep()` in `js/app.js`), and keep the pollers' request counts low.
- Use the superpowers skills every session: `superpowers:brainstorming` before building anything new, `superpowers:systematic-debugging` for any bug or failing test, `superpowers:test-driven-development` for behavior changes, and `superpowers:verification-before-completion` before saying work is done or committing.
- Don't open a pull request unless asked.

## Things to keep in mind

- Once a Congress ends (the 119th on Jan 3, 2027) the live and buzz pollers stop crediting its bills, so bill numbers reused by the next Congress are not matched.
- Past designs and plans for features are in `docs/superpowers/specs/` and `docs/superpowers/plans/`.
