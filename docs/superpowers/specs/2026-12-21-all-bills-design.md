# Search every bill: design

Date: 2026-12-21, changed 2026-12-22 (no picked bills). Status: the list, home bills, website search and full cards are built; the iPhone app is not.

## Intent

The tracker stops showing a hand-picked list and covers **every federal bill**. The home screen shows the bills
that moved most recently, can be re-ordered by media buzz, and search finds the rest. It should still open as
quickly as it does now.

## Goals

- Find any bill of the Congress by number or title, on the website and the iPhone app.
- Opening either one downloads nothing more than it does today before the first screen.
- The list is at most about 4 hours old.

## Not in this version

- State bills, full bill text, text search inside bills, accounts, alerts, a server or database.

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
| `data/bills.js` / `.json` (exists) | Home screen: the 100 most recently moved bills and the 100 with most buzz, full detail | On open | Every 4 hours, buzz order hourly |
| `index.json` on the `bill-index` branch (new) | Every bill: type, number, title, latest action and date, stage | After the first screen is drawn | Every 4 hours |
| `cards.json` on the `bill-cards` branch (new) | Full cards for other bills past introduction with action in the last 30 days, same shape as `bills` | When someone first searches | Every hour, changed bills only |

- The index is **one file, replaced whole**. It lives on its own branch, `bill-index`, which holds a single commit
  that each update overwrites. `main` is not touched and no history builds up.
- The website and the iPhone app read it from GitHub's raw file address, which allows requests from any page
  (including one opened from disk) and sends it compressed. It can lag an update by 5 minutes.
- That address is set in one place in each app, so the list can later move to a database or other storage
  without changing how search works.
- Cards are one file, about 100 KB compressed for 400 bills, on a branch with a single replaced commit, so `main` does not grow.

## Updating

A new script, `scripts/update_index.py`, and a workflow that runs it every 4 hours: read the current list from
`bill-index`, apply what changed, and replace it.

- Normal run: ask Congress.gov only for bills updated since the last successful run, with a one-day overlap.
- The whole list is downloaded only once, when there is no list yet or a new Congress starts. Deleting the
  `bill-index` branch forces a fresh download.
- A failed run keeps the previous list.
- Cards are built with the same code as the home bills (`update_bills.refresh`), at most 60 a run. A card built
  before the bill's latest action in the list is not shown.

## Stage in the list

The list gives only the latest action, which can mislead. 455 bills that had passed one chamber read
"Received in the ... referred to ..." and would look as if they were still in committee.

- "Received in the Senate" means the House passed it, and the reverse.
- A bill with a full card takes its stage from the card, since that is worked out from the full history.
- A bill never moves backward in the list because of a newer, less informative action.

## What people see

- The home screen opens on **Recently moved**: bills past "introduced", newest action first.
- The second choice in the sort menu is **Media buzz**.
- The search box searches every bill. Until the list arrives it searches the home bills and says the rest are
  loading. If the list cannot load, home bills stay searchable.
- Number searches ignore dots and spaces ("hr 2347", "H.R.2347").
- At most 20 results are drawn at once, after typing pauses; drawing more lags on a slow phone.
- A search result has a full card when one was built for it. Any other shows title, stage, latest action and a
  Congress.gov link.
- The iPhone app keeps the list and opened details on the device and checks for newer copies in the background.

## Buzz, floor notes and companions

My calls, to check:

- Buzz counts headlines that name any bill by number, or a moving bill by title. Today it only counts picked bills.
- Live floor notes and companion matching cover the home screen bills.
- `data/watchlist.json` no longer decides which bills show. It stays only for nicknames and hand corrections.

## The change of Congress (January 3, 2027)

- The list switches by itself once the new Congress has its first bills. The old Congress then leaves search.
- The home screen starts nearly empty and fills as bills move.
- Page text that names the 119th Congress has to change.

## Order of work

1. Index script, tests with saved responses, workflow. **Built.**
2. Full cards and the home screen file (recently moved).
3. Website: home screen, sort menu, search.
4. Buzz for all bills.
5. iPhone app, with any new display rule ported to `Rules.swift` and `golden.json` regenerated.

## Left to the builder

Field names inside the index, how results are styled (within the existing design system), and the text of the
loading and error messages.
