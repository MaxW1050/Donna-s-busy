# Federal bill tracker

A website and iPhone app that follow every bill in the 119th U.S. Congress from introduction to the President's signature.

**[Open the live site](https://maxw1050.github.io/Donna-s-busy/)**

It updates itself through the day and follows floor votes as they happen. The page is plain HTML, CSS and JavaScript, with no build step and no sign-in: double-click `index.html` and it runs straight from disk.

### Features

- **A five-station progress line for every bill.** Introduced, Committee, First chamber, Second chamber, President. Hover or tap a station to see what happened there.
- **Stalled bills stand out.** A bill that lost its latest floor vote has an [orange line](#which-bills-show) with the vote above its next step, such as "Blocked in Senate, 49-50 (needed 60)".
- **A popup over the next step.** It shows the latest floor action ("Senate cloture agreed 92-7, Dec 17") or when the chamber votes next ("Next session Dec 21, 9 AM ET"). A bill on the President's desk shows when it was presented and the last day to sign it ("Sign by Dec 30"): the tenth day after presentment, not counting Sundays. Once that passes, it says the outcome is awaited and names none. When a news report says the President signed or vetoed it and the record does not yet, it reads "Signed, per news reports" or "Vetoed, per news reports" in orange; the line itself does not move.
- **Live votes.** A news report of a result shows in the bill's history, marked "Not yet official", until the official record has it.
- **Descriptions.** A card shows two lines; **More** opens up to about 600 characters and a link to the bill on Congress.gov. Where Congress.gov has no description yet, the card shows the bill's official long title.
- **Media buzz.** The page opens on the bills news headlines mentioned this past week, most mentioned first. Their cards list up to three of those headlines under **In the news**, newest first, one per outlet. **Recently moved** shows what happened last instead (below). Search finds any other bill.
- **Recently moved.** Three groups, **Senate**, **House** and **President**, each dated with the last day that one acted on a bill that has passed its first chamber, and listing every such bill it acted on that day. A quiet day empties nothing: the group just keeps its earlier date. A chamber acts when it votes on a bill: passes it, agrees to the other chamber's changes, votes it down, takes a cloture vote or votes to override a veto. Referrals, committee work and messages between the chambers don't count. The President acts when a bill arrives on the desk, is signed or vetoed, or becomes law (except over a veto, which is Congress's doing). Bills most in the news come first, then the furthest along. Each group shows 5, and **Show more** adds 25. With **House bills** or **Senate bills** picked, each group lists only those, dated with the last day it acted on one.
- **Companion bills.** When the House and Senate hold identical bills, the page shows both lines and makes clear only one can be signed.
- **Search, filter and sort.** By [bill number, words or the name people use](#search), and by chamber. On the website, the counts above the list cover every bill in Congress, as running totals: each includes every bill that got at least that far, so “passed both chambers” includes the laws. “Vetoed” includes vetoes since overridden, and concurrent resolutions, which never go to the President, stop at “passed both chambers”. Tap one to see its 25 newest, then **Show more**; tap it again, or the total, to go back.
- **Shareable links.** `#s4631` jumps to a bill, and `?chamber=senate` keeps a filtered view.
- **An iPhone app** that shows the same bills from government sources only: no headlines, no news reports, and it opens on Recently moved. See [ios/README.md](ios/README.md).

### Contents

- [Using the site](#using-the-site)
- [How it works](#how-it-works)
- [Running it yourself](#running-it-yourself)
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
| 🟢 **Green** | Became law, including over a veto |
| 🔴 **Red** | Final no: voted down, or a veto that stands |
| 🟠 **Orange** | Held up but still able to move, shown on the whole line: a veto Congress can still override (the President station is a hollow, pulsing ring), or a stalled bill (the ring is on its waiting station) |
| ⚪ **Grey** | Superseded (the bill's partner was presented to the President or became law) or expired with its Congress |

Orange also marks the "In session" popup, which says a chamber is sitting, not that this bill is being voted on.

### Which bills show

Every bill in Congress is listed and searchable. The page loads the 25 bills that moved most recently, the 25 newest of each status, and up to 20 others in the news this week. Nothing is picked, renamed or corrected by hand: titles, summaries, steps and history all come from the official record.

A bill shows as **voted down** (red line) once a chamber fails to pass it and then tables the motion to reconsider, so it cannot vote again. A failed vote alone can be retried, and a failed vote under suspension of the rules never counts toward this. A veto turns final when its Congress ends. A bill shows as **pocket vetoed** (red line) only once one has happened: its ten days closed with no signature after Congress had adjourned for good, or the record says so. Congress.gov's list of sessions gives the adjournment date. A date that has merely passed proves nothing, since with Congress still meeting the bill becomes law, and a signature gets a week to show up in the record before the label appears.

**Stalled bills.** A bill whose latest floor vote lost, with no later vote passing it, has an orange line, with an orange ring on the station it is waiting on, with the vote above it: "Blocked in Senate, 49-50 (needed 60)" for a failed vote to end debate, "Failed in House, 205-216 (needed two-thirds)" for one under suspension of the rules. Votes on amendments, on sending a bill back to committee and on pulling it out of committee do not count. Once its Congress ends, the line turns grey like any other unfinished bill.

**Where a bill waits in committee.** A bill still at Introduced gets a Committee tooltip from the latest referral to a full committee in its action log, for example "Referred to the Committee on Finance, May 11". A subcommittee never replaces the committee, and a bill sent to several committees names the first.

### Search

A search covers every bill. It finds a bill by:

- its number (`hr 1`, `H.R.1` or just `1`), listed first;
- words from its title, summary or official long title, in any order (`health premium`);
- the initials of its title up to “Act” (`NDAA`);
- a nickname headlines use, from `data/names.json` (see [news buzz](#news-buzz));
- a common name in `data/common_names.json`, a short hand-kept list (`obamacare` finds “Affordable Care Act”). It changes no bill's data.

Title and name matches come before matches in the summary or long title. Within each, named acts come first and “To amend …” bills last, then the furthest along, then the newest. Words are searched from the third letter.

### How a bill's step is decided

From the bill's recorded actions:

- **Introduced** by default.
- **Committee** once it is reported or discharged, or its own chamber takes a floor vote on it.
- **First chamber** when the chamber it started in passes it, which a vote on it in the other chamber also shows.
- **Second chamber** when the other one does.
- **President** once it becomes law. The page says the President signed it only when Congress.gov records a signature; otherwise it says "It became Public Law".

When the second chamber passes a bill without changing it, or the first chamber agrees to its changes, the bill is *cleared for the President*: the page says so in the bill's heading, but it is not a station of its own. A vetoed bill that Congress has not overridden shows as *Vetoed by the President*.

A concurrent resolution (H.Con.Res. or S.Con.Res.) never goes to the President. Once both chambers have passed it, its line stops at the second chamber and the heading says it passed.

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
  accDescr: Data jobs on GitHub read Congress.gov, floor feeds and news, and publish to GitHub Pages. A copy goes to Cloudflare. The vote watcher on Cloudflare reads the House floor record and the news, and gets AP, Reuters and Senate reads from GitHub. The page shows GitHub's data first, uses Cloudflare's copy if newer, and takes live votes from the watcher. The iPhone app reads only Cloudflare's copy and the watcher, both without news.
  S["Congress.gov, floor feeds, news"]
  H["House floor record, news"]
  subgraph gh[GitHub]
    J["Data jobs"] --> P["GitHub Pages<br/>site and data"]
  end
  subgraph cf[Cloudflare]
    D["donna-data<br/>fresher copy"]
    W["Vote watcher"] --> L["donna-live<br/>live votes"]
  end
  V["Web page"]
  A["iPhone app<br/>without the news"]
  S --> J
  H --> W
  J -->|copy| D
  J -->|AP, Reuters, Senate| W
  P -->|shown first| V
  D -->|if newer| V
  L --> V
  D --> A
  L --> A
```

### Scheduled updates

Five data jobs, run by GitHub Actions, keep the data fresh. Three of them each rewrite a `.js` file the page loads (so it works from disk) and a `.json` copy the iPhone app downloads, then commits only if something changed.

| Action | Runs | What it does |
|---|---|---|
| Recently moved bills (`update-bills.yml`) | every 30 minutes | Takes the 25 most recently moved bills from the bill list, the 25 newest of each status, and up to 20 more that are in the news, asks Congress.gov for each one's details and action history, works out which of the five steps it has reached, and rewrites `data/bills.js`, along with the **Recently moved** groups, worked out from these bills and the published full cards. A grouped bill that is not on the page has its card published there too, so showing the groups downloads nothing else. Only bills whose line in the list changed are fetched again, at most 20 a run, so a first fill takes a few hours. A missing description, or one written about an early draft of the bill, is asked for again once a day, and a bill with none gets its official long title. Descriptions saved when they were cut at about 300 characters are fetched again, 10 a run. While fewer than 25 bills have moved (the start of a Congress), newly introduced ones fill the page. A bill that fails to load keeps its previous data. If every bill fails, the run fails and GitHub emails you. |
| Floor activity (`poll-live.yml`) | every 5 minutes on weekdays, every 15 on weekends, 8 a.m. to midnight Eastern | For the bills on the page, reads the House Clerk floor XML and the Senate roll call and schedule feeds, and writes the popup line over a bill's next station (`data/live.js`). |
| News buzz (`poll-buzz.yml`) | hourly | Counts distinct news headlines for every bill in Congress over a rolling 7 days from the 17 feeds in `data/feeds.json`, and writes `data/buzz.js`, with up to three linked headlines a bill. |
| All bills download (`update-index.yml`) | every 4 hours | Lists every bill in Congress (number, title, latest action, stage) in `index.json` on the `bill-index` branch, which holds one commit that each update replaces. |
| Full cards for search (`update-cards.yml`) | every hour | Builds the same full card for every other bill past introduction, at most 60 a run (newest action first), into `cards.json` on the `bill-cards` branch (also one replaced commit). The page fetches it when someone first searches, and shows a short card for a bill that has moved since its card was built. |

Cloudflare starts these jobs at the times above (`worker/src/timer.js`), because GitHub's own timer often starts them much later. Each workflow keeps its GitHub timer as well, in case Cloudflare's stops. Two more workflows support them: `publish-data.yml` (the Cloudflare copy) and `watcher-read.yml` (for the vote watcher).

Run any of the data jobs on demand: repository → Actions → pick the workflow → Run workflow.

The diagram below shows what starts each job and how often. When a job changes data, the new files are copied to Cloudflare.

```mermaid
flowchart LR
  accTitle: Who starts what, and how often
  accDescr: A Cloudflare timer starts floor activity every 5 minutes on weekdays and 15 on weekends from 8 a.m. to midnight Eastern, recently moved bills every 30 minutes, full cards and news buzz hourly, and the all bills list every 4 hours. Every minute it checks that the vote watcher is running and restarts it if it stopped. GitHub's own timer backs up the five data jobs. Each job copies to Cloudflare when data changes. The watcher starts the AP, Reuters and Senate reads often during a vote and hourly when quiet.
  T(["Cloudflare timer"])
  W(["Vote watcher"])
  live["Floor activity"]
  bills["Recently moved bills"]
  cards["Full cards for search"]
  buzz["News buzz"]
  index["All bills list"]
  G(["GitHub's own timer"])
  R["AP, Reuters, Senate reads"]
  C["Copy to Cloudflare"]
  T -->|every minute<br/>restarts it if stopped| W
  T -->|every 5 min<br/>15 on weekends| live
  T -->|every 30 min| bills
  T -->|hourly| cards
  T -->|hourly| buzz
  T -->|every 4 hours| index
  W -->|often during a vote,<br/>hourly when quiet| R
  R -->|sends what it read| W
  G -.->|backup for the five data jobs| live
  live --> C
  bills --> C
  cards --> C
  buzz --> C
  index --> C
```

### Loading the page

When a job changes data, `publish-data.yml` uploads the whole set to Cloudflare Pages (`donna-data`, `scripts/publish_data.py`), which updates within seconds. The page and app use whichever copy is newer, and fall back to GitHub's. The page draws from GitHub's copy at once and takes in anything newer when it arrives: a small circle turns beside "Last update" meanwhile, and a note there says when Cloudflare can't be reached. It needs two secrets, `CLOUDFLARE_API_TOKEN` (Cloudflare Pages: Edit) and `CLOUDFLARE_ACCOUNT_ID`, kept in the `publish` environment ([docs/security-setup.md](docs/security-setup.md)); without them nothing is uploaded and the run shows a warning. If the list of every bill or the full cards on Cloudflare stop updating, the run fails and GitHub emails you.

The iPhone app is the exception: it reads only the Cloudflare copy, taking its bill list from `data/app/bills.json` and its live file from the watcher's `live-app.json`, neither of which holds anything from the news.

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

- The Senate's feeds do not show when a vote is ordered, so a Senate report counts only for a bill with Senate action that day, or when a headline says it was a voice vote or unanimous consent while the Senate is sitting. The news is read every 5 minutes while it sits.
- A report adds the count ("passed this bill 62-33") or "by voice vote" or "by unanimous consent" when a headline says so. If headlines disagree, it says neither.
- The history line names up to two news outlets. With more, it names two and says "and more".
- A report stays until the official record or the bill's own history replaces it. A newer headline saying the opposite replaces it too. A wrong report, or a "rejected" that never changes the bill's step, can stay until the Congress ends.
- A news report never moves a bill's line. Only an official result does.
- A signing or veto is reported too, for a bill on the President's desk, from news published since it got there: the history reads "AP reports the President signed this bill. Not yet official." The popup over the President station reads "Signed, per news reports" (or "Vetoed, per news reports") in place of the deadline; the progress line does not move. The report goes once the record shows the bill became law or was vetoed. While any bill is on the desk the news feeds are read every 15 minutes, in session or not.

### Popup text

A recent action reads like "Senate cloture agreed 92-7, Dec 17". Otherwise it shows "Next session Dec 21, 9 AM ET". "In session" (orange) means a chamber is sitting, not that this bill is being voted on. These popups come from feeds of what has already happened, and give no times for committees. A "Vote scheduled" time needs a `voteAt` on the bill.

### News buzz

A headline counts when it contains a bill's official title (without the year), a nickname, or its bill number (numbers under 100 are never matched alone). A title that more than two bills share counts for none of them. When one name sits inside a longer one, as “Epstein Files Transparency Act” does inside “Epstein Files Transparency Act II”, only the longer one counts. A bill with the same title as the one named also gets the headline if it had a floor vote in the past two weeks. Nicknames such as "farm bill" are filled in automatically: once for each bill with a full card, an AI model on Cloudflare suggests what headlines would call it (`scripts/name_bills.py`). A name ending in "bill" also counts as "act", "law" or "veto"; one ending in "act" counts only as written. A suggestion is kept only if it is built from the bill's own words and says which bill it is, and a name several bills claim goes to the one furthest along. A law keeps a shared name for 30 days after it is enacted; then a bill still in play takes it. They are stored in `data/names.json`; some will be missed. Bills with equal buzz sort by progress. To add or drop a source, edit `data/feeds.json`. Each run's log prints one line per feed, and one failing feed never stops the others.

### When a Congress ends

The 119th Congress ends on Jan 3, 2027. Its bills stay on the site, with the 120th's added beside them.

- **Expired bills.** A bill that never became law turns grey, with "Expired when the 119th Congress ended" over its dashed stop, and is counted as expired. Not expired: a bill cleared for or on the President's desk, one voted down or vetoed (a veto then stands), and a simple resolution its own chamber agreed to.
- **Numbers.** They start over, so a 119th bill keeps its id (`#hr1`) and a 120th bill's carries its Congress (`#120-hr1`). Cards name their Congress once both are shown, and a search for a number finds both.
- **Front page.** It takes its bills from both lists, newest movement first, so 119th bills give way as 120th bills move.
- **Party colors.** "House", "Senate" and "President" take the color of the party that held them in the bill's own Congress: Republicans held all three in the 119th; Democrats hold the House and Senate in the 120th. The text at the top and bottom of the page names both Congresses once both are shown.
- **Files.** The finished list and cards move to the `bill-index-119` and `bill-cards-119` branches, and keep being updated until Jan 31, 2027, so a late signature or veto still shows.
- **Floor notes, news and buzz** are collected only for the sitting Congress's bills.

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
2. Save it as a secret in the `data-jobs` environment, which only jobs on `main` can read ([docs/security-setup.md](docs/security-setup.md) creates it). In a terminal, run the command below, then paste the key when asked (it does not show on screen):

   ```bash
   ~/.local/bin/gh secret set CONGRESS_API_KEY --env data-jobs --repo MaxW1050/Donna-s-busy
   ```

   Or on github.com: Settings → Environments → `data-jobs` → Add environment secret, name `CONGRESS_API_KEY`.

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

The page has six browser checks, which need Playwright:

```bash
for t in tests/*.test.mjs; do node "$t"; done
```

---

## Project structure

The page is at the top level, and each other part has its own folder.

```
index.html, css/, js/         The page (no build step)
data/feeds.json               News feeds for the buzz count
data/common_names.json        Names people use for bills, for search (hand-kept)
data/                         Everything else here is generated. Do not edit by hand.
scripts/                      The data scripts and their helpers
tests/                        Offline checks using saved responses
.github/workflows/            The data jobs and their two helpers
worker/                       The vote watcher and job timer on Cloudflare (see worker/README.md)
docs/                         Design notes, plans and App Store drafts
ios/                          The iPhone app (see ios/README.md)
```

The iPhone app has its own guide in [ios/README.md](ios/README.md), and the vote watcher in [worker/README.md](worker/README.md).

## Contributing

Found a wrong bill or something broken? [Open an issue](https://github.com/MaxW1050/Donna-s-busy/issues). Nothing on the site is corrected by hand, so a fix goes into the rules in `scripts/`.
