# Search every bill: design

Date: 2026-12-21. Status: waiting for approval. No code has been written.

## Intent

Today the tracker shows only the hand-picked bills in `data/watchlist.json`. People should be able to search
**any federal bill**, and the app should still open as quickly as it does now.

## Goals

- Find any bill of the Congress by number or title, on the website and the iPhone app.
- Opening either one downloads nothing more than it does today before the first screen.
- The list is at most about 4 hours old.

## Not in this version

- State bills, full bill text, text search inside bills, accounts, alerts, a server or database.
- Media buzz, live floor notes and companion matching for bills that are not on the watchlist.

## What was measured (119th Congress, 2026-12-21)

| | |
|---|---|
| Bills and resolutions | 21,010 |
| Search list, uncompressed / compressed | 4.0 MB / 0.68 MB |
| Requests to download the whole list | 85 (250 per request) |
| Bills whose latest action is not a referral ("moving", rough count) | about 3,500 |
| Bills updated in the previous 7 days | 2,172 |

## Approaches

| Approach | Gains | Costs | |
|---|---|---|---|
| Static files in two layers | No server or bill to pay, fits the current project | No accounts, alerts or text search | **Chosen** |
| Hosted database (Postgres) | Server-side search, accounts, alerts | A server to run and likely pay for, larger rewrite | Later, if those are wanted |
| One file with every bill's full detail | Simplest | Far too large to open quickly | Rejected |

## The three kinds of file

| File | Holds | Loaded | Written |
|---|---|---|---|
| `data/bills.js` / `.json` (exists) | Watchlist bills, full detail | On open | Every 30 minutes, unchanged |
| `index.json` on the `bill-index` branch (new) | Every bill: type, number, title, latest action and date, stage | After the first screen is drawn | Every 4 hours |
| `data/detail/<type><number>.js` / `.json` (new) | One moving bill, same shape as an entry in `bills` | When that bill is opened | When the bill has changed |

- The index is **one file, replaced whole**. It lives on its own branch, `bill-index`, which holds a single commit
  that each update overwrites. `main` is not touched and no history builds up.
- The website and the iPhone app read it from GitHub's raw file address, which allows requests from any page
  (including one opened from disk) and sends it compressed. It can lag an update by 5 minutes.
- That address is set in one place in each app, so the list can later move to a database or other storage
  without changing how search works.
- Detail files stay in `data/detail/` on `main`, with `.js` and `.json` copies, committed only when changed.

## Updating

A new script, `scripts/update_index.py`, and a workflow that runs it every 4 hours: read the current list from
`bill-index`, apply what changed, and replace it.

- Normal run: ask Congress.gov only for bills updated since the last successful run, with a one-day overlap.
- The whole list is downloaded only once, when there is no list yet or a new Congress starts. Deleting the
  `bill-index` branch forces a fresh download.
- A failed run keeps the previous list.
- Detail files are built with the existing `build_bill` / `analyze` code, about 3 requests per bill. At most 500
  bills per run, so the first backfill of about 3,500 takes about 8 runs and stays under 5,000 requests an hour.

## Stage in the list

The list gives only the latest action, which can mislead. 455 bills that had passed one chamber read
"Received in the ... referred to ..." and would look as if they were still in committee.

- "Received in the Senate" means the House passed it, and the reverse.
- When a bill has a detail file, its stage comes from there, since that is worked out from the full history.
- A bill never moves backward in the list because of a newer, less informative action.

## What people see

- The search box searches watchlist bills first, then every other bill, under a separate heading.
- Until the index arrives, the other results say they are loading. If it cannot load, watchlist search still works.
- Number searches ignore dots and spaces ("hr 2347", "H.R.2347").
- At most 50 results are drawn at once.
- Opening a moving bill shows its progress line. Opening any other shows title, stage, latest action and a
  Congress.gov link.
- The iPhone app keeps the index and opened details on the device and checks for newer copies in the background.

## The change of Congress (January 3, 2027)

My proposal, to check:

- Build and test against the 119th, with the Congress number set in one place.
- After January 3 the index covers the 120th only. Watchlist bills from the 119th stay until removed.
- Page text that names the 119th Congress changes in the same switch.

## Order of work

1. Index script, tests with saved responses, workflow.
2. Website search.
3. Detail files and opening a bill.
4. iPhone app, with any new display rule ported to `Rules.swift` and `golden.json` regenerated.

## Left to the builder

Field names inside the index, how results are styled (within the existing design system), and the text of the
loading and error messages.
