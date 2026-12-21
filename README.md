# Federal bill tracker

A static website that tracks bills in the 119th U.S. Congress. Each bill gets a progress bar that fills as it moves from introduction to the President's signature. It needs no build step and no server. Bill status refreshes itself every 30 minutes (see "How updates work").

## Files

```
index.html                       Page structure
css/styles.css                   All styling (dark theme)
js/app.js                        Rendering, search, filter, sort, tooltips
data/watchlist.json              Which bills to track. This is the file you edit.
data/feeds.json                  News feeds the buzz poller reads. Edit freely.
data/bills.js, bills.json        Generated status data. Do not edit by hand.
data/live.js, live.json          Generated floor notes and next sessions
data/buzz.js, buzz.json          Generated headline counts per bill
data/headlines.json              The buzz poller's rolling 7-day headline library
data/twins.json                  Remembered text-match scores for companions (written by the updater)
scripts/update_bills.py          Pulls status from Congress.gov and writes data/bills.js
scripts/twins.py                 Compares the text of two bills (used to find companions)
scripts/poll_live.py             Reads the House and Senate floor feeds and writes data/live.js
scripts/poll_buzz.py             Counts news headlines per bill and writes data/buzz.js
scripts/datafiles.py             Reads the data files and keeps their JSON copies in step
tests/                           Checks for all of the above, using saved responses (no network). pairs.test.mjs is a browser check (needs Playwright)
.github/workflows/               Runs the updater every 30 minutes, the live poller every 5 to 15, the buzz poller hourly
ios/                             The iPhone app (see ios/README.md)
```

Each generated `.js` file has a plain `.json` copy beside it with the same data. The page loads the `.js` files (so it works straight from disk); the iPhone app downloads the `.json` copies from the published site.

## View it locally

Double-click `index.html`. It works straight from disk.

## How updates work

Every 30 minutes a GitHub Action runs `scripts/update_bills.py`. For each bill in `data/watchlist.json` it asks the [Congress.gov API](https://api.congress.gov/) for the bill's details and full action history, works out which of the five steps the bill has reached, and rewrites `data/bills.js`. If anything changed it commits the file, and GitHub Pages republishes the site within a minute or two. If nothing changed, nothing is committed.

- A bill that fails to load keeps its previous data. If every bill fails, the run fails and GitHub emails you.
- GitHub sometimes starts scheduled runs several minutes late.
- Run it on demand: repository → Actions → "Update bills" → Run workflow.
- If a run cannot push its changes after 3 tries, it fails (and GitHub emails you) instead of passing quietly.
- Once a bill's Congress has ended (the 119th ends on Jan 3, 2027), the live and buzz pollers stop collecting notes and headlines for it, so a new bill with the same number in the next Congress is never credited to it.

### Live floor notes

A second Action, `.github/workflows/poll-live.yml`, runs `scripts/poll_live.py` every 5 minutes on weekdays and every 15 minutes on weekends (8 a.m. to midnight Eastern, every day, since the Senate sometimes sits on a Saturday). It reads the House Clerk floor XML and the Senate roll call and floor schedule feeds, and writes `data/live.js`. The popup over a bill's next station gives one short line, like "Senate cloture agreed 92-7, Dec 17", when polling has seen recent action on the bill. Otherwise it says "Next session Dec 21, 9 AM ET" for the chamber that votes next. A bill waiting on the President shows "Presented to the President, Dec 18" (or "Being prepared for the President" until it is presented). A bill waiting on a committee gets no popup, since the feeds have no times for those. When a chamber convened in the last 12 hours and has no later session listed, the popup reads "In session", in orange. That says the chamber is sitting, not that this bill is being voted on: the feeds report votes that have happened, not ones under way, so following a bill that is being voted on at that exact moment is not built. These feeds say what happened, not what is scheduled, so a "Vote scheduled" time still needs a `voteAt` on the bill. The feeds publish no rate limits, so the poller makes 5 small requests per run, pauses between them, and stops quietly on any error.

### News buzz

The page opens sorted by "Media buzz". A third Action, `.github/workflows/poll-buzz.yml`, runs `scripts/poll_buzz.py` every hour. It downloads the RSS feeds of about ten news sites listed in `data/feeds.json` (including the AP and Reuters wires, which are read through Google News search feeds), keeps only headlines that contain a tracked bill's short title, an alias, or its bill number (numbers under 100 are never matched alone), and saves them in `data/headlines.json`, a rolling 7-day library. A bill's buzz is how many distinct headlines it has there; the same headline from two outlets counts once. The counts go to `data/buzz.js`. Feeds only show recent items, so a bill you add starts at 0 and builds up from that day. To add or drop a news source, edit `data/feeds.json`. The log of each run prints one line per feed (ok with item and match counts, or FAILED with the reason), so broken addresses are easy to spot, and a feed that fails never stops the others. Add `"aliases": ["Epstein files bill"]` to a bill in `data/watchlist.json` to catch the nicknames the press uses. Bills with equal buzz fall back to most progress first. A later step could send ambiguous headlines to a small model.

### One-time setup: the API key

1. Get a free key at <https://api.congress.gov/sign-up/>. It is emailed to you.
2. Save it as a repository secret. In a terminal, run the command below, then paste the key when asked (it does not show on screen):
   ```bash
   ~/.local/bin/gh secret set CONGRESS_API_KEY --repo MaxW1050/Donna-s-busy
   ```
   Or on github.com: Settings → Secrets and variables → Actions → New repository secret, name `CONGRESS_API_KEY`.

Never put the key in a file in the repository. The repository is public.

## Add a bill

Add an entry to `bills` in `data/watchlist.json`:

```json
{ "congress": 119, "type": "hr", "number": 1234 }
```

`type` is `hr`, `s`, `hjres`, `sjres`, `hconres`, `sconres`, `hres` or `sres`. The title, summary, steps, history and tooltips are filled in automatically. Optional fields:

- `title`, `summary`: write your own instead of using Congress.gov's.
- `tipOverrides`: pin the tooltip for a step, for example `{ "first": "My text." }`.
- `extraEvents`: add history items the API doesn't have (`date`, `text`, and optionally `source`).
- `rejected`: set to `true` once a bill is voted down for good (for example, a failed passage vote whose motion to reconsider was tabled). Its line turns red. A failed vote alone is not enough, since a vote can be retried.
- `vetoFinal`: set to `true` once a veto can no longer be overridden (the override vote failed). It also turns on by itself when the 119th Congress ends on Jan 3, 2027.
- `companion`: name the bill's companion yourself, for example `"companion": "hr5578"`. It wins over the automatic search and is not checked.

Commit the change on github.com and the next run picks it up (or run the workflow by hand).

### Where a bill waits in committee

A bill still at Introduced gets a Committee tooltip from the latest referral to a full committee in its action log, for example "Referred to the Committee on Finance, May 11". A subcommittee never replaces the committee, and a bill sent to several committees names the first.

## Run the updater yourself

```bash
CONGRESS_API_KEY=your-key python3 scripts/update_bills.py
python3 -m unittest discover -s tests
```

The page's drawing of superseded bills and partner lines has its own browser check (it uses the iPhone app's saved data, so it needs no network):

```bash
node tests/pairs.test.mjs
```

## How a bill's step is decided

From the bill's recorded actions: *Introduced* by default; *Committee* once it is reported or discharged; *First chamber* when the chamber it started in passes it; *Second chamber* when the other one does; *President* once it becomes law. When the second chamber passes a bill without changing it, or the first chamber agrees to its changes, the bill is *cleared for the President*: the page says so in the bill's heading, but it is not a station of its own. A vetoed bill that Congress has not overridden shows as *Vetoed by the President*. This is a reading of the action log, so unusual procedures can occasionally be misread. Check Congress.gov for the official record.

## Colors

The progress line is purple while a bill is in progress. When it plays in on screen, the halo peaks and the whole line shifts to its outcome and swells a little: **green** once a bill is signed into law (or a veto is overridden), **red** only when nothing can change any more (voted down, or a veto that stands). A veto Congress can still override is not final: the whole line turns **orange**, and its President station is a hollow, pulsing orange ring (something is still pending). A final no gets a solid red station with no pulse, like a signed bill's solid green President station. A bill whose partner was presented to the President or signed is grey (see "Superseded bills"). Orange appears in exactly two places: an unresolved veto (the whole line and its ring), and the "In session" popup (see "Live floor notes").

## Companions

When the House and Senate each hold a bill with the same text, either one can be the one the President signs. These are companions. A card for such a bill gets a "View companion" button. It opens the companion's progress line under the bill's own, headed by its number in bold, like the bill itself. When the companion is also on the watchlist, the number links to its own card on the page. Otherwise it is plain text, since Donna only has cards for the bills on the watchlist. While both bills are active, a line rises from the companion's line to the bill's President station, so it is clear that only one of them will be signed. See "Superseded bills" for when that line is left out.

The updater finds a bill's companion in this order:

1. The `companion` field in `data/watchlist.json`, if you set one.
2. Congress.gov's own "Identical bill" link (its name for the same thing).
3. A text match: for bills Congress.gov only calls "Related", it looks at related bills from the other chamber of the same Congress that have the same title, and compares the bill text word by word. At 95% or more the pair counts as companions. Each bill's earliest text is compared with every version of the other, because a bill is often introduced with the text its companion was amended to.

### Superseded bills

When a bill's partner has been presented to the President or has become law, the bill can no longer usefully be voted on: both chambers have already passed identical text, and a veto would be fought on the vetoed bill, not its twin. So the bill is drawn differently, on its own card and in the companion's line alike. Its line is neutral grey up to the last station it reached, then one dashed station (the first it never reached), and nothing after that: no later stations or labels, and no line up to the other bill's President station. Tapping the dashed station says "Superseded / H.R. 8552 became law, Nov 23" or "Superseded / S. 4631 was presented to the President, Dec 18".

Grey means only that, taken from the partner's record (`presented`, or `laws` in Congress.gov). A bill that is itself on the President's desk is never grey, and nothing in the data says a chamber has quietly given up on a bill, so that is never guessed. A bill that was voted down is red, as before.

Either bill of a pair is treated the same way: there is no "main" bill. A partner's line that is not grey shows the same "Next session" popup as a bill's own line, over the station it waits on. The partner's line joins its bill's President station with a rising line only while both bills are active (not signed, voted down, vetoed or grey); otherwise nothing joins, and the partner's line keeps its own President station.

No bill text is stored. `data/twins.json` keeps only each pair's score and the bills that have become law. A bill that became law keeps the companion it had and is no longer looked up. A score under 95% is trusted for a day and then checked again. A run makes at most 5 new text comparisons, so many new pairs are worked through over several runs. A vetoed bill keeps updating, since Congress can still override the veto.

## iPhone app

`ios/` holds a native iPhone app that shows the same bills from the same data: it downloads the `.json` copies from the published site. See [ios/README.md](ios/README.md) to open it in Xcode and run it.

## Put it online

This site runs on GitHub Pages. Any static host works for the pages, but the 30-minute updates rely on GitHub Actions.

**GitHub Pages**
1. Create a new repository on GitHub and upload these files (keep the folders).
2. Go to Settings → Pages, set Source to "Deploy from a branch", pick `main` and `/ (root)`, then save.
3. Your site appears at `https://<your-username>.github.io/<repo-name>/` within a minute or two.

**Netlify**: go to app.netlify.com/drop and drag the folder onto the page.

## Sharing links

- `#s4631` at the end of the URL jumps to that bill.
- Search, chamber filter and sort are kept in the URL (for example `?chamber=senate`), so a filtered view can be shared.
