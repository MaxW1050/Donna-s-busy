<div align="center">

# Federal bill tracker

**Follow a bill from filing to law.**

A progress line for every bill in the 119th U.S. Congress, from introduction to the President's signature. It updates itself every 30 minutes.

### [Open the live site →](https://maxw1050.github.io/Donna-s-busy/)

</div>

---

## What you get

- **A five-station progress line for every bill.** Introduced, Committee, First chamber, Second chamber, President. Hover or tap a station to see what happened there.
- **A popup over the next step.** It shows the latest floor action ("Senate cloture agreed 92-7, Dec 17") or when the chamber votes next ("Next session Dec 21, 9 AM ET").
- **Media buzz.** Bills are sorted by how many news headlines mention them this week.
- **Companion bills.** When the House and Senate hold identical bills, the page shows both lines and makes clear only one can be signed.
- **Search, filter and sort.** By bill number or title, by chamber, by buzz or progress.
- **Shareable links.** `#s4631` jumps to a bill, and `?chamber=senate` keeps a filtered view.
- **An iPhone app** that shows the same bills. See [ios/README.md](ios/README.md).

No build step, no server, no sign-in. Double-click `index.html` and it runs straight from disk.

## What the colors mean

| Line | Meaning |
|---|---|
| 🟣 **Purple** | In progress |
| 🟢 **Green** | Signed into law, or a veto overridden |
| 🔴 **Red** | Final no: voted down, or a veto that stands |
| 🟠 **Orange** | A veto Congress can still override. The President station is a hollow, pulsing ring. |
| ⚪ **Grey** | Superseded: the bill's partner was presented to the President or became law |

Orange also marks the "In session" popup, which says a chamber is sitting, not that this bill is being voted on.

---

## For maintainers

Everything below is for running and editing the site. The sections open and close.

<details>
<summary><b>Add a bill</b></summary>

<br>

Add an entry to `bills` in `data/watchlist.json`:

```json
{ "congress": 119, "type": "hr", "number": 1234 }
```

`type` is `hr`, `s`, `hjres`, `sjres`, `hconres`, `sconres`, `hres` or `sres`. The title, summary, steps, history and tooltips are filled in automatically. Commit the change on github.com and the next run picks it up (or run the workflow by hand).

Optional fields:

| Field | What it does |
|---|---|
| `title`, `summary` | Your own text instead of Congress.gov's |
| `aliases` | Nicknames the press uses, for example `["Epstein files bill"]`, so the buzz poller catches them |
| `tipOverrides` | Pin the tooltip for a step, for example `{ "first": "My text." }` |
| `extraEvents` | History items the API doesn't have (`date`, `text`, and optionally `source`) |
| `rejected` | `true` once a bill is voted down for good (for example, a failed passage vote whose motion to reconsider was tabled). Its line turns red. A failed vote alone is not enough, since a vote can be retried. |
| `vetoFinal` | `true` once a veto can no longer be overridden (the override vote failed). It also turns on by itself when the 119th Congress ends on Jan 3, 2027. |
| `companion` | Name the bill's companion yourself, for example `"companion": "hr5578"`. It wins over the automatic search and is not checked. |

**Where a bill waits in committee.** A bill still at Introduced gets a Committee tooltip from the latest referral to a full committee in its action log, for example "Referred to the Committee on Finance, May 11". A subcommittee never replaces the committee, and a bill sent to several committees names the first.

</details>

<details>
<summary><b>One-time setup: the API key</b></summary>

<br>

1. Get a free key at <https://api.congress.gov/sign-up/>. It is emailed to you.
2. Save it as a repository secret. In a terminal, run the command below, then paste the key when asked (it does not show on screen):

   ```bash
   ~/.local/bin/gh secret set CONGRESS_API_KEY --repo MaxW1050/Donna-s-busy
   ```

   Or on github.com: Settings → Secrets and variables → Actions → New repository secret, name `CONGRESS_API_KEY`.

Never put the key in a file in the repository. The repository is public.

</details>

<details>
<summary><b>How updates work</b></summary>

<br>

Three GitHub Actions keep the data fresh. Each writes a `.js` file the page loads (so it works from disk) and a `.json` copy the iPhone app downloads.

**Bill status: every 30 minutes** (`update-bills.yml`)

- Runs `scripts/update_bills.py`. For each bill in `data/watchlist.json` it asks the [Congress.gov API](https://api.congress.gov/) for details and the full action history, works out which of the five steps the bill has reached, and rewrites `data/bills.js`.
- If anything changed it commits the file, and GitHub Pages republishes the site within a minute or two. If nothing changed, nothing is committed.
- A bill that fails to load keeps its previous data. If every bill fails, the run fails and GitHub emails you.
- If a run cannot push its changes after 3 tries, it fails (and GitHub emails you) instead of passing quietly.
- GitHub sometimes starts scheduled runs several minutes late. Run it on demand from repository → Actions → "Update bills" → Run workflow.
- Once a bill's Congress has ended (the 119th ends on Jan 3, 2027), the live and buzz pollers stop collecting notes and headlines for it, so a new bill with the same number in the next Congress is never credited to it.

**Live floor notes: every 5 minutes on weekdays, every 15 on weekends** (`poll-live.yml`)

- Runs `scripts/poll_live.py`, 8 a.m. to midnight Eastern every day, since the Senate sometimes sits on a Saturday. It reads the House Clerk floor XML and the Senate roll call and floor schedule feeds, and writes `data/live.js`.
- The popup over a bill's next station gives one short line when polling has seen recent action on the bill. Otherwise it says "Next session Dec 21, 9 AM ET" for the chamber that votes next.
- A bill waiting on the President shows "Presented to the President, Dec 18" (or "Being prepared for the President" until it is presented). A bill waiting on a committee gets no popup, since the feeds have no times for those.
- When a chamber convened in the last 12 hours and has no later session listed, the popup reads "In session", in orange. The feeds report votes that have happened, not ones under way, so following a bill that is being voted on at that exact moment is not built.
- These feeds say what happened, not what is scheduled, so a "Vote scheduled" time still needs a `voteAt` on the bill.
- The feeds publish no rate limits, so the poller makes 5 small requests per run, pauses between them, and stops quietly on any error.

**News buzz: every hour** (`poll-buzz.yml`)

- Runs `scripts/poll_buzz.py`. It downloads the RSS feeds of about ten news sites listed in `data/feeds.json` (including the AP and Reuters wires, read through Google News search feeds), and keeps only headlines that contain a tracked bill's short title, an alias, or its bill number (numbers under 100 are never matched alone).
- Matches are saved in `data/headlines.json`, a rolling 7-day library. A bill's buzz is how many distinct headlines it has there; the same headline from two outlets counts once. The counts go to `data/buzz.js`.
- Feeds only show recent items, so a bill you add starts at 0 and builds up from that day. Bills with equal buzz fall back to most progress first.
- To add or drop a news source, edit `data/feeds.json`. Each run's log prints one line per feed (ok with item and match counts, or FAILED with the reason), and a feed that fails never stops the others.
- A later step could send ambiguous headlines to a small model.

</details>

<details>
<summary><b>How a bill's step is decided</b></summary>

<br>

From the bill's recorded actions:

- **Introduced** by default.
- **Committee** once it is reported or discharged.
- **First chamber** when the chamber it started in passes it.
- **Second chamber** when the other one does.
- **President** once it becomes law.

When the second chamber passes a bill without changing it, or the first chamber agrees to its changes, the bill is *cleared for the President*: the page says so in the bill's heading, but it is not a station of its own. A vetoed bill that Congress has not overridden shows as *Vetoed by the President*.

This is a reading of the action log, so unusual procedures can occasionally be misread. Check Congress.gov for the official record.

</details>

<details>
<summary><b>Companions and superseded bills</b></summary>

<br>

When the House and Senate each hold a bill with the same text, either one can be the one the President signs. These are companions. A card for such a bill gets a "View companion" button. It opens the companion's progress line under the bill's own, headed by its number in bold. When the companion is also on the watchlist, the number links to its own card on the page. Otherwise it is plain text, since Donna only has cards for the bills on the watchlist. While both bills are active, a line rises from the companion's line to the bill's President station, so it is clear that only one of them will be signed.

**How the updater finds a companion**, in this order:

1. The `companion` field in `data/watchlist.json`, if you set one.
2. Congress.gov's own "Identical bill" link (its name for the same thing).
3. A text match: for bills Congress.gov only calls "Related", it looks at related bills from the other chamber of the same Congress that have the same title, and compares the bill text word by word. At 95% or more the pair counts as companions. Each bill's earliest text is compared with every version of the other, because a bill is often introduced with the text its companion was amended to.

**Superseded bills.** When a bill's partner has been presented to the President or has become law, the bill can no longer usefully be voted on: both chambers have already passed identical text, and a veto would be fought on the vetoed bill, not its twin. So the bill is drawn differently, on its own card and in the companion's line alike. Its line is neutral grey up to the last station it reached, then one dashed station (the first it never reached), and nothing after that: no later stations or labels, and no line up to the other bill's President station. Tapping the dashed station says "Superseded / H.R. 8552 became law, Nov 23" or "Superseded / S. 4631 was presented to the President, Dec 18".

- Grey means only that, taken from the partner's record (`presented`, or `laws` in Congress.gov). A bill that is itself on the President's desk is never grey, and nothing in the data says a chamber has quietly given up on a bill, so that is never guessed. A bill that was voted down is red, as before.
- Either bill of a pair is treated the same way: there is no "main" bill. A partner's line that is not grey shows the same "Next session" popup as a bill's own line, over the station it waits on.
- The partner's line joins its bill's President station with a rising line only while both bills are active (not signed, voted down, vetoed or grey). Otherwise nothing joins, and the partner's line keeps its own President station.

**What is stored.** No bill text is stored. `data/twins.json` keeps only each pair's score and the bills that have become law. A bill that became law keeps the companion it had and is no longer looked up. A score under 95% is trusted for a day and then checked again. A run makes at most 5 new text comparisons, so many new pairs are worked through over several runs. A vetoed bill keeps updating, since Congress can still override the veto.

</details>

<details>
<summary><b>Run it and test it yourself</b></summary>

<br>

```bash
CONGRESS_API_KEY=your-key python3 scripts/update_bills.py
python3 -m unittest discover -s tests
```

The page's drawing of superseded bills and partner lines has its own browser check (it uses the iPhone app's saved data, so it needs no network, but it needs Playwright):

```bash
node tests/pairs.test.mjs
```

</details>

<details>
<summary><b>Put it online</b></summary>

<br>

This site runs on GitHub Pages. Any static host works for the pages, but the 30-minute updates rely on GitHub Actions.

**GitHub Pages**

1. Create a new repository on GitHub and upload these files (keep the folders).
2. Go to Settings → Pages, set Source to "Deploy from a branch", pick `main` and `/ (root)`, then save.
3. Your site appears at `https://<your-username>.github.io/<repo-name>/` within a minute or two.

**Netlify:** go to app.netlify.com/drop and drag the folder onto the page.

</details>

<details>
<summary><b>What's in the repository</b></summary>

<br>

```
index.html                  Page structure
css/styles.css              All styling (dark theme)
js/app.js                   Rendering, search, filter, sort, tooltips
data/watchlist.json         Which bills to track. This is the file you edit.
data/feeds.json             News feeds the buzz poller reads. Edit freely.
data/bills.*  live.*  buzz.*  Generated data. Do not edit by hand.
data/headlines.json         The buzz poller's rolling 7-day headline library
data/twins.json             Remembered text-match scores for companions
scripts/                    update_bills, poll_live, poll_buzz, twins, datafiles
tests/                      Checks using saved responses (no network)
.github/workflows/          The three scheduled Actions
ios/                        The iPhone app (see ios/README.md)
```

Each generated `.js` file has a plain `.json` copy beside it with the same data. The page loads the `.js` files (so it works straight from disk); the iPhone app downloads the `.json` copies from the published site.

</details>
