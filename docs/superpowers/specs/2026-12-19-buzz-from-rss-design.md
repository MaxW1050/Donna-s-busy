# News buzz from ~10 news-site RSS feeds (replaces GDELT)

## Intent and why
GDELT's free search throttles the GitHub runner's shared IP no matter how gently we ask (observed 2026-12-19: 5 of 9 requests got through in ~6.5 min, all counts 0). The user wants a simple, reliable "media buzz" sort for tracked bills, from roughly 10 news sources that cover US legislation; covering every outlet or every bill in the world is a non-goal. Replace GDELT with the outlets' own RSS feeds, which exist to be downloaded often.

## Goals
- Buzz = number of distinct headlines in the past 7 days, from the configured feeds, that match a tracked bill (existing matching rules).
- ~10-12 requests per run, one per outlet, cost independent of the number of bills.
- One broken feed never breaks the run or empties the counts.
- `window.BUZZ.counts` keeps its shape so the page needs no change.

## Non-goals / anti-goals
- No GDELT, no accounts, no API keys, no scraping of article pages.
- No change to headline matching (`names`, `matches`, `MIN_NUMBER`, aliases).
- Not a complete picture of the press; a ranking signal. A bill added to the watchlist has history only from the day it is added (feeds show only recent items).

## Approaches considered
Keep GDELT free search (unreliable on shared IPs); GDELT via BigQuery (needs a Google Cloud account); keyed news API (tiny free quotas); **RSS library from ~10 outlets (chosen by the user)**.

## Behaviour
1. **Feeds list.** `data/feeds.json`: `{"feeds": [{"name": "Roll Call", "url": "https://..."}, ...]}`. Candidate list (URLs from memory, unverified; the first run's log decides which to keep): Roll Call, The Hill, Politico Congress, NPR Politics, CBS News Politics, ABC News Politics, NBC News Politics, The Guardian US Politics, Washington Post Politics, NYT Politics, Fox News Politics, Washington Examiner, CNN Politics, Federal News Network (Congress). Target ~10 working; mixed leanings.
   **Newswires (required: at least two, AP and Reuters).** Neither AP nor Reuters publishes a public RSS feed any more, so they are read through Google News search feeds, which are ordinary RSS: `https://news.google.com/rss/search?q=site:apnews.com+(Congress+OR+Senate+OR+House+OR+bill)+when:2d&hl=en-US&gl=US&ceid=US:en` and the same with `site:reuters.com` (name them "Associated Press" and "Reuters"). UPI, a real wire with its own feed (`https://rss.upi.com/news/top_news.rss`, unverified), is listed as a third wire and backup. Risk: Google may throttle or block runner IPs; if both Google feeds fail on the first live run, AP and Reuters are dropped and the user is told, rather than silently losing the requirement.
2. **Fetch.** Each run requests every feed once, sequentially, 2 s apart, 20 s timeout, plain User-Agent, no retries. RSS 2.0 (`<item>`: title, pubDate) and Atom (`<entry>`: title, updated) are both read. Items with no usable date use today's date. Items older than 7 days are ignored. If an item carries a `<source>` element (Google News does), its text is the outlet name, and a trailing ` - <source>` is stripped from the title before matching and de-duplication, so "Senate passes farm bill - Reuters" matches and de-duplicates like "Senate passes farm bill".
3. **Match.** Each headline is matched against every watchlist bill with the existing rules; one headline can match several bills.
4. **Library.** `data/headlines.json` holds only headlines that matched a bill: `{"hits": [{"bill": "hr9640", "title": "...", "source": "Roll Call", "date": "2026-12-18"}]}`. New hits are added; a hit is a duplicate if the same bill and the same normalized title (lower-cased, letters and digits only) already exist, whatever the source (syndicated copies count once). Hits older than 7 days are dropped each run. Hits for bills no longer on the watchlist are dropped.
5. **Counts.** `counts[bill]` = number of that bill's hits in the library, 0 if none, for every watchlist bill.
6. **Failure handling.** A feed that fails (HTTP error, timeout, unparseable XML) is skipped and named in the log; the library and counts for the other feeds stand. Exit 1 only if every feed failed. The log prints one line per feed: name, HTTP status, item count (this is how bad URLs are found).
7. **Writing.** `data/buzz.js` (`window.BUZZ = {"window","counts","checkedAt"}`) and `data/headlines.json` are rewritten only when their content changed. `--offline DIR` reads `DIR/<feed name, lower-cased, spaces to underscores>.xml` for tests.
8. **Removed.** GDELT code in `scripts/poll_buzz.py` (request/retry/Blocked, PAUSE, budget, `active_bills`, `read_stages`, batching) and its tests; keep the reusable matching functions.
9. **Workflow.** `poll-buzz.yml` runs hourly (`17 * * * *`; my call, because feeds only show recent items), commits both data files, timeout 10 minutes. README updated.

## Constraints
Standard library only (`xml.etree`, `email.utils`, `urllib`). A run is a few seconds of work and ~12 requests.

## Left to the builder
Atom namespace handling, date parsing fallbacks, test fixtures (one RSS and one Atom sample), final feed list after the first live run.
