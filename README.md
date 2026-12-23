# Federal bill tracker

A website and iPhone app that follow every bill in the 119th U.S. Congress from introduction to the President's signature.

**[Open the live site](https://maxw1050.github.io/Donna-s-busy/)**

It updates itself through the day and follows floor votes as they happen. The page is plain HTML, CSS and JavaScript, with no build step and no sign-in: double-click `index.html` and it runs straight from disk.

### Features

- **A five-station progress line for every bill.** Introduced, Committee, First chamber, Second chamber, President. Hover or tap a station to see what happened there.
- **A popup over the next step.** It shows the latest floor action ("Senate cloture agreed 92-7, Dec 17") or when the chamber votes next ("Next session Dec 21, 9 AM ET").
- **Live votes.** A news report of a result shows in the bill's history, marked "Not yet official", until the official record has it.
- **Media buzz.** Bills are sorted by how many news headlines mention them this week.
- **Companion bills.** When the House and Senate hold identical bills, the page shows both lines and makes clear only one can be signed.
- **Search, filter and sort.** By bill number or title, by chamber, by buzz or progress.
- **Shareable links.** `#s4631` jumps to a bill, and `?chamber=senate` keeps a filtered view.
- **An iPhone app** that shows the same bills. See [ios/README.md](ios/README.md).

### Contents

- [Using the site](#using-the-site)
- [How it works](#how-it-works)
- [Running it yourself](#running-it-yourself)
- [Deployment](#deployment)
- [Project structure](#project-structure)
- [Contributing](#contributing)

---

## Using the site

Each bill is drawn as a line with five stations. This section explains what the line shows and where it comes from.

### What the colors mean

The color of a line says where the bill stands at a glance.

| Line | Meaning |
|---|---|
| 🟣 **Purple** | In progress |
| 🟢 **Green** | Signed into law, or a veto overridden |
| 🔴 **Red** | Final no: voted down, or a veto that stands |
| 🟠 **Orange** | A veto Congress can still override. The President station is a hollow, pulsing ring. |
| ⚪ **Grey** | Superseded: the bill's partner was presented to the President or became law |

Orange also marks the "In session" popup, which says a chamber is sitting, not that this bill is being voted on.

### Which bills show

Every bill in Congress is listed and searchable. The page shows the 100 bills that moved most recently, plus up to 20 others that are in the news this week. Nothing is picked, renamed or corrected by hand: titles, summaries, steps and history all come from the official record.

A bill shows as **voted down** (red line) once a chamber fails to pass it and then tables the motion to reconsider, so it cannot vote again. A failed vote alone can be retried, and a failed vote under suspension of the rules never counts. A veto turns final when its Congress ends.

**Where a bill waits in committee.** A bill still at Introduced gets a Committee tooltip from the latest referral to a full committee in its action log, for example "Referred to the Committee on Finance, May 11". A subcommittee never replaces the committee, and a bill sent to several committees names the first.

### How a bill's step is decided

From the bill's recorded actions:

- **Introduced** by default.
- **Committee** once it is reported or discharged.
- **First chamber** when the chamber it started in passes it.
- **Second chamber** when the other one does.
- **President** once it becomes law.

When the second chamber passes a bill without changing it, or the first chamber agrees to its changes, the bill is *cleared for the President*: the page says so in the bill's heading, but it is not a station of its own. A vetoed bill that Congress has not overridden shows as *Vetoed by the President*.

This is a reading of the action log, so unusual procedures can occasionally be misread. Check Congress.gov for the official record.

### Companion and superseded bills

When the House and Senate each hold a bill with the same text, either one can be the one the President signs. These are **companions**. A card for such a bill gets a "View companion" button that opens the companion's progress line under its own, with a line rising to the President station while both bills are active.

**How the updater finds a companion**, in order:

1. Congress.gov's own "Identical bill" link.
2. A text match for bills Congress.gov only calls "Related": same title, other chamber, same Congress, compared word by word. At 95% or more they are companions. A run makes at most 5 new comparisons, so many new pairs take several runs. No bill text is stored, only each pair's score in `data/twins.json`.

**Superseded bills.** Once a bill's partner has been presented to the President or has become law, the bill can no longer usefully be voted on. Its line turns grey up to the last station it reached, then one dashed station, with nothing after it. Tapping the dashed station says, for example, "Superseded / H.R. 8552 became law, Nov 23". Either bill of a pair is treated the same way; there is no "main" bill. A bill on the President's desk is never grey, and a bill voted down stays red. Nothing in the data says a chamber has quietly given up on a bill, so that is never guessed.

---

## How it works

GitHub builds the data and serves the site. Cloudflare keeps a fresher copy of the data and watches floor votes. The diagram below follows the information from its sources to your screen.

```mermaid
flowchart TD
  accTitle: How the pieces fit together
  accDescr: Data jobs on GitHub read Congress.gov, floor feeds and news, and publish to GitHub Pages. A copy goes to Cloudflare. The vote watcher on Cloudflare reads the House floor record and the news, and gets AP, Reuters and Senate reads from GitHub. The page and app show GitHub's data first, use Cloudflare's copy if newer, and take live votes from the watcher.
  S["Congress.gov, floor feeds, news"]
  H["House floor record, news"]
  subgraph gh[GitHub]
    J["Data jobs"] --> P["GitHub Pages<br/>site and data"]
  end
  subgraph cf[Cloudflare]
    D["donna-data<br/>fresher copy"]
    W["Vote watcher"] --> L["donna-live<br/>live votes"]
  end
  V["Web page and iPhone app"]
  S --> J
  H --> W
  J -->|copy| D
  J -->|AP, Reuters, Senate| W
  P -->|shown first| V
  D -->|if newer| V
  L --> V
```

### Scheduled updates

Five data jobs, run by GitHub Actions, keep the data fresh. Three of them each rewrite a `.js` file the page loads (so it works from disk) and a `.json` copy the iPhone app downloads, then commits only if something changed.

| Action | Runs | What it does |
|---|---|---|
| Recently moved bills (`update-bills.yml`) | every 30 minutes | Takes the 100 most recently moved bills from the bill list, and up to 20 more that are in the news, asks Congress.gov for each one's details and action history, works out which of the five steps it has reached, and rewrites `data/bills.js`. Only bills whose line in the list changed are fetched again, at most 20 a run, so a first fill takes a few hours. A missing description is asked for again once a day. While fewer than 100 bills have moved (the start of a Congress), newly introduced ones fill the page. A bill that fails to load keeps its previous data. If every bill fails, the run fails and GitHub emails you. |
| Floor activity (`poll-live.yml`) | every 5 minutes on weekdays, every 15 on weekends, 8 a.m. to midnight Eastern | For the bills on the page, reads the House Clerk floor XML and the Senate roll call and schedule feeds, and writes the popup line over a bill's next station (`data/live.js`). |
| News buzz (`poll-buzz.yml`) | hourly | Counts distinct news headlines for every bill in Congress over a rolling 7 days from the 17 feeds in `data/feeds.json`, and writes `data/buzz.js`. |
| All bills download (`update-index.yml`) | every 4 hours | Lists every bill in Congress (number, title, latest action, stage) in `index.json` on the `bill-index` branch, which holds one commit that each update replaces. |
| Full cards for search (`update-cards.yml`) | every hour | Builds the same full card for every other bill past introduction with action in the last 30 days, at most 60 a run, into `cards.json` on the `bill-cards` branch (also one replaced commit). The page fetches it when someone first searches, and shows a short card for a bill that has moved since its card was built. |

Cloudflare starts these jobs at the times above (`worker/src/timer.js`), because GitHub's own timer often starts them much later. Each workflow keeps its GitHub timer as well, in case Cloudflare's stops. Two more workflows support them: `publish-data.yml` (the Cloudflare copy) and `watcher-read.yml` (for the vote watcher).

Run any of the data jobs on demand: repository → Actions → pick the workflow → Run workflow.

The diagram below shows what starts each of these, and what happens when a job finishes.

```mermaid
flowchart TD
  accTitle: Who starts what
  accDescr: A Cloudflare timer starts the data jobs, with GitHub's own timer as backup, and restarts the vote watcher if it stops. When data changes it is copied to Cloudflare. The watcher starts the AP, Reuters and Senate job, which sends back what it read.
  T(["Cloudflare timer, every minute<br/>(GitHub's own timer is the backup)"])
  J["<b>Data jobs</b><br/>Floor activity: every 5 min, 15 on weekends,<br/>8 a.m. to midnight Eastern<br/>Recently moved bills: every 30 min<br/>News buzz and full cards: hourly<br/>All bills list: every 4 hours"]
  W(["Vote watcher"])
  R["AP, Reuters and Senate job"]
  T -->|starts| J
  T -->|restarts if stopped| W
  W -->|starts| R
  R -->|what it read| W
  J -->|when data changes| C["Copy to Cloudflare"]
```

### Loading the page

When a job changes data, `publish-data.yml` uploads the whole set to Cloudflare Pages (`donna-data`, `scripts/publish_data.py`), which updates within seconds. The page and app use whichever copy is newer, and fall back to GitHub's. The page draws from GitHub's copy at once and takes in anything newer when it arrives: a small circle turns beside "Last update" meanwhile, and a note there says when Cloudflare can't be reached. It needs two repository secrets, `CLOUDFLARE_API_TOKEN` (Cloudflare Pages: Edit) and `CLOUDFLARE_ACCOUNT_ID`; without them nothing is uploaded. If the list of every bill or the full cards on Cloudflare stop updating, the run fails and GitHub emails you.

In short, the page shows what it has, catches up, then keeps checking:

```mermaid
flowchart LR
  accTitle: How the page loads
  accDescr: First the page draws GitHub's copy. Then it takes newer files from Cloudflare, or keeps GitHub's copy and says so. Then it reads the live file every 10 or 60 seconds, or GitHub's if there is no answer.
  A["<b>1. Draw at once</b><br/>GitHub's copy"]
  B["<b>2. Catch up</b><br/>Cloudflare's files,<br/>only if newer"]
  C["<b>3. Stay live</b><br/>live.json every<br/>10 or 60 seconds"]
  A --> B --> C
  B -.->|unreachable| B2["keep GitHub's copy<br/>and say so"]
  C -.->|no answer| C2["read GitHub's<br/>live.json"]
```

### Live votes

The vote watcher (a Cloudflare Worker, see [worker/README.md](worker/README.md)) reads the House Clerk's floor record and the news, and writes a small live file that the page and app read.

The diagram below follows one House vote. Orange marks a news report that is not yet official, and purple marks the official result.

```mermaid
flowchart TD
  accTitle: From a House vote to the line moving
  accDescr: When the House orders a vote, open pages check every 10 seconds. A news report shows as not yet official until the official result replaces it. With no news first, the official result shows directly.
  A["<b>House orders a vote</b><br/>the watcher sees it in the floor record"]
  B["<b>Open pages check every 10 seconds</b><br/>instead of every 60"]
  C["<b>News reports a result</b><br/>the bill's history shows: <i>Not yet official</i>"]
  Y["<b>Official result</b><br/>replaces the report<br/>if it passed, the line moves"]
  A --> B
  B --> C
  B -->|no news first| Y
  C -->|stays until the official record has it| Y
  classDef news stroke:#ff9a2e,stroke-width:3px
  classDef done stroke:#9575dc,stroke-width:3px
  class C news
  class Y done
```

- The Senate's feeds do not show when a vote is ordered, so a Senate report counts only for a bill with Senate action that day.
- A report stays until the official record or the bill's own history replaces it. A newer headline saying the opposite replaces it too. A wrong report, or a "rejected" that never changes the bill's step, can stay until the Congress ends.
- A news report never moves a bill's line. Only an official result does.

### Popup text

A recent action reads like "Senate cloture agreed 92-7, Dec 17". Otherwise it shows "Next session Dec 21, 9 AM ET". "In session" (orange) means a chamber is sitting, not that this bill is being voted on. These popups come from feeds of what has already happened, and give no times for committees. A "Vote scheduled" time needs a `voteAt` on the bill.

### News buzz

A headline counts when it contains a bill's official title (without the year), a nickname, or its bill number (numbers under 100 are never matched alone). A title that more than two bills share counts for none of them. Nicknames such as "farm bill" are filled in automatically: once for each bill with a full card, an AI model on Cloudflare suggests what headlines would call it (`scripts/name_bills.py`). A name ending in "bill" also counts as "act", "law" or "veto"; one ending in "act" counts only as written. A suggestion is kept only if it is built from the bill's own words and says which bill it is, and a name several bills claim goes to the one furthest along. They are stored in `data/names.json`; some will be missed. Bills with equal buzz sort by progress. To add or drop a source, edit `data/feeds.json`. Each run's log prints one line per feed, and one failing feed never stops the others.

### When a Congress ends

The 119th Congress ends on Jan 3, 2027. After a Congress ends, the live and buzz pollers stop collecting for its bills, so a new bill with the same number in the next Congress is never credited to them.

---

## Running it yourself

You don't need a key or any installs to run the site: open `index.html`, and it shows the data already in the repository. The rest of this section is only for fetching new data or changing the code.

### Prerequisites

Only for the task you are doing:

- Python 3 for the data scripts.
- Node.js for the vote watcher tests, plus Playwright for the browser checks.
- Swift for the iPhone app's tests, or Xcode to run the app.
- A free Congress.gov API key, only to fetch new bill data.

### API key (only for fetching data)

Viewing the site never needs a key. Congress.gov asks for one when the data scripts fetch bills, so set it up if you run your own copy and want it to update.

1. Get a free key at <https://api.congress.gov/sign-up/>. It is emailed to you.
2. Save it as a repository secret. In a terminal, run the command below, then paste the key when asked (it does not show on screen):

   ```bash
   ~/.local/bin/gh secret set CONGRESS_API_KEY --repo MaxW1050/Donna-s-busy
   ```

   Or on github.com: Settings → Secrets and variables → Actions → New repository secret, name `CONGRESS_API_KEY`.

Never put the key in a file in the repository. The repository is public.

### Updating the data and testing

With the key, this fetches the bills and rewrites the data files:

```bash
CONGRESS_API_KEY=your-key python3 scripts/update_bills.py
```

The tests need no network or key:

```bash
python3 -m unittest discover -s tests     # data scripts
(cd worker && npm test)                   # vote watcher
(cd ios/DonnaCore && swift test)          # iPhone app rules
```

The page has four browser checks, which need Playwright:

```bash
for t in tests/*.test.mjs; do node "$t"; done
```

---

## Deployment

The site runs on GitHub Pages. Any static host works for the pages, but the scheduled updates rely on GitHub Actions.

### GitHub Pages

1. Create a new repository on GitHub and upload these files (keep the folders).
2. Go to Settings → Pages, set Source to "Deploy from a branch", pick `main` and `/ (root)`, then save.
3. Your site appears at `https://<your-username>.github.io/<repo-name>/` within a minute or two.

### Netlify

Go to app.netlify.com/drop and drag the folder onto the page.

### Running your own copy

The code still points at this project, so change these or your copy shows this project's data:

- `js/data.js`: the Cloudflare data copy. Replace its `donna-data` address with `""` to turn it off.
- `js/app.js`: `LIVE_URL` (`""` turns live votes off), and `INDEX_URL` and `CARDS_URL` (name your repository).
- The iPhone app: the three addresses in `ios/DonnaCore/Sources/DonnaCore/SnapshotLoader.swift`.
- To run your own vote watcher, see [worker/README.md](worker/README.md). The repository name is also written into `worker/src/` and two workflows.

---

## Project structure

The page is at the top level, and each other part has its own folder.

```
index.html, css/, js/         The page (no build step)
data/feeds.json               News feeds for the buzz count
data/                         Everything else here is generated. Do not edit by hand.
scripts/                      The data scripts and their helpers
tests/                        Offline checks using saved responses
.github/workflows/            The data jobs and their two helpers
worker/                       The vote watcher and job timer on Cloudflare (see worker/README.md)
docs/                         Design notes and plans
ios/                          The iPhone app (see ios/README.md)
```

The iPhone app has its own guide in [ios/README.md](ios/README.md), and the vote watcher in [worker/README.md](worker/README.md).

## Contributing

Found a wrong bill or something broken? [Open an issue](https://github.com/MaxW1050/Donna-s-busy/issues). Nothing on the site is corrected by hand, so a fix goes into the rules in `scripts/`.
