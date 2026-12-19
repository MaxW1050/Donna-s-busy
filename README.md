# Federal bill tracker

A static website that tracks bills in the 119th U.S. Congress. Each bill gets a progress bar that fills as it moves from introduction to the President's signature. It needs no build step and no server. Bill status refreshes itself every 30 minutes (see "How updates work").

## Files

```
index.html                       Page structure
css/styles.css                   All styling (light and dark themes)
js/app.js                        Rendering, search, filter, sort, tooltips
data/watchlist.json              Which bills to track. This is the file you edit.
data/bills.js                    Generated status data. Do not edit by hand.
scripts/update_bills.py          Pulls status from Congress.gov and writes data/bills.js
tests/                           Checks for the stage logic, using saved API responses
.github/workflows/update-bills.yml   Runs the updater every 30 minutes
```

## View it locally

Double-click `index.html`. It works straight from disk.

## How updates work

Every 30 minutes a GitHub Action runs `scripts/update_bills.py`. For each bill in `data/watchlist.json` it asks the [Congress.gov API](https://api.congress.gov/) for the bill's details and full action history, works out which of the five steps the bill has reached, and rewrites `data/bills.js`. If anything changed it commits the file, and GitHub Pages republishes the site within a minute or two. If nothing changed, nothing is committed.

- A bill that fails to load keeps its previous data. If every bill fails, the run fails and GitHub emails you.
- GitHub sometimes starts scheduled runs several minutes late.
- Run it on demand: repository → Actions → "Update bills" → Run workflow.

### Live floor notes

A second Action, `.github/workflows/poll-live.yml`, runs `scripts/poll_live.py` every time the bill updater finishes (about every 30 minutes), with a backup schedule of every 15 minutes from 8 a.m. to midnight Eastern, every day (the Senate sometimes sits on a Saturday). GitHub starts scheduled jobs late or skips them, which is why the chain is the main trigger. It reads the House Clerk floor XML and the Senate roll call and floor schedule feeds, and writes `data/live.js`. The popup over a bill's next station gives one short line, like "Senate cloture agreed 92-7, Dec 17", when polling has seen recent action on the bill. Otherwise it says "Next session Dec 21, 9 AM ET" for the chamber that votes next. Bills waiting on a committee or the President get no popup, since the feeds have no times for those. These feeds say what happened, not what is scheduled, so a "Vote scheduled" time still needs a `voteAt` on the bill. The feeds publish no rate limits, so the poller makes 4 small requests per run, pauses between them, and stops quietly on any error.

### News buzz

The page opens sorted by "Media buzz". A third Action, `.github/workflows/poll-buzz.yml`, runs `scripts/poll_buzz.py` every time the bill updater finishes (about every 30 minutes), with an hourly backup schedule. It downloads the RSS feeds of about ten news sites listed in `data/feeds.json` (including the AP and Reuters wires, which are read through Google News search feeds), keeps only headlines that contain a tracked bill's short title, an alias, or its bill number (numbers under 100 are never matched alone), and saves them in `data/headlines.json`, a rolling 7-day library. A bill's buzz is how many distinct headlines it has there; the same headline from two outlets counts once. The counts go to `data/buzz.js`. Feeds only show recent items, so a bill you add starts at 0 and builds up from that day. To add or drop a news source, edit `data/feeds.json`. The log of each run prints one line per feed (ok with item and match counts, or FAILED with the reason), so broken addresses are easy to spot, and a feed that fails never stops the others. Add `"aliases": ["Epstein files bill"]` to a bill in `data/watchlist.json` to catch the nicknames the press uses. Bills with equal buzz fall back to most progress first. A later step could send ambiguous headlines to a small model.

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

Commit the change on github.com and the next run picks it up (or run the workflow by hand).

## Run the updater yourself

```bash
CONGRESS_API_KEY=your-key python3 scripts/update_bills.py
python3 -m unittest discover -s tests
```

## How a bill's step is decided

From the bill's recorded actions: *Introduced* by default; *Committee* once it is reported or discharged; *First chamber* when the chamber it started in passes it; *Second chamber* when the other one does; *President* once it becomes law. When the second chamber passes a bill without changing it, or the first chamber agrees to its changes, the bill is *cleared for the President*: the page says so in the bill's heading, but it is not a station of its own. A vetoed bill that Congress has not overridden shows as *Vetoed by the President*. This is a reading of the action log, so unusual procedures can occasionally be misread. Check Congress.gov for the official record.

## Put it online

This site runs on GitHub Pages. Any static host works for the pages, but the 30-minute updates rely on GitHub Actions.

**GitHub Pages**
1. Create a new repository on GitHub and upload these files (keep the folders).
2. Go to Settings → Pages, set Source to "Deploy from a branch", pick `main` and `/ (root)`, then save.
3. Your site appears at `https://<your-username>.github.io/<repo-name>/` within a minute or two.

**Netlify**: go to app.netlify.com/drop and drag the folder onto the page.

## Sharing links

- `#s4631` at the end of the URL jumps to that bill and highlights it.
- Search, chamber filter and sort are kept in the URL (for example `?chamber=senate`), so a filtered view can be shared.
