# News Buzz From RSS Feeds Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace GDELT in `scripts/poll_buzz.py` with a poller that reads ~10 news-site RSS feeds (including AP and Reuters), keeps a 7-day library of headlines that match tracked bills, and writes per-bill counts to `data/buzz.js`.

**Architecture:** `data/feeds.json` lists the feeds. Each run fetches every feed once, parses RSS 2.0 or Atom, matches headlines to bills with the existing matching functions, merges new hits into `data/headlines.json` (7-day rolling, de-duplicated), and derives `counts` from it. A failing feed is skipped; the run fails only if every feed fails.

**Tech Stack:** Python 3 standard library (`xml.etree.ElementTree`, `email.utils`, `urllib`), `unittest` (`python3 -m unittest discover -s tests`).

**Spec:** `docs/superpowers/specs/2026-12-19-buzz-from-rss-design.md`

## Global Constraints

- Standard library only; no keys, no accounts, no GDELT.
- Keep and reuse from `scripts/poll_buzz.py`: `bill_id`, `short_title`, `names`, `label`, `matches`, `count`, `read_buzz`, `MIN_NUMBER`, `WINDOW = "7d"`, `WATCHLIST`, `OUT`, `PREFIX`.
- Remove GDELT code: `API`, `PAUSE=20`, `MAX_RETRY_WAIT`, `RETRY_WAITS`, `BUDGET_SECONDS`, `ACTIVE_DAYS`, `Blocked`, `read_stages`, `active_bills`, `query`, `request`, `fetch`, `collect`, and the `load_previous` import; delete their tests.
- A hit is a duplicate when the same bill and the same `norm(title)` already exist, whatever the source. Hits older than 7 days, and hits for bills not on the watchlist, are dropped each run.
- One request per feed per run, sequential, `PAUSE = 2` seconds between live requests, 20 s timeout, `UA = "bill-tracker-buzz-poller"`, no retries.
- `data/buzz.js` keeps `window.BUZZ = {"window": "7d", "counts": {...}, "checkedAt": ...}`; both data files are rewritten only when their content changed.
- Exit 1 only if every feed failed (then nothing is written).
- Required feeds in `data/feeds.json`: names `Associated Press` and `Reuters` (via Google News search feeds, as the spec gives).

## Review Focus

- Atom feed (namespaced `<entry>`, `<updated>`) parses like RSS.
- Item with no or garbage date counts as today; item older than 7 days is ignored.
- `data/headlines.json` missing or corrupt: start from an empty library, no crash.
- `data/feeds.json` missing: clear message and exit 1, no traceback.
- "Senate passes farm bill - Reuters" and the same headline from another feed count once.
- A bill removed from the watchlist loses its hits and count.
- One feed down, others fine: exit 0, counts from the library still include earlier hits.

---

### Task 1: Read a feed

**Files:**
- Modify: `scripts/poll_buzz.py`
- Create: `tests/fixtures/rss/` with `sample_rss.xml` (RSS 2.0, 4 items: one with an old `pubDate`, one with no date), `sample_atom.xml` (Atom, 2 entries), `sample_google_news.xml` (RSS items whose `<title>` ends in ` - Reuters` and which carry `<source>Reuters</source>`)
- Test: `tests/test_poll_buzz.py`

**Interfaces:**
- Produces: `FEED_DAYS = 7`; `norm(title: str) -> str` (lower-case, letters and digits only); `parse_feed(xml: bytes, today: date) -> list[dict]` returning `{"title": str, "source": str | None, "date": "YYYY-MM-DD"}` per item. Reads RSS `<item>` (`<title>`, `<pubDate>` via `email.utils.parsedate_to_datetime`) and Atom `<entry>` (`<title>`, `<updated>` or `<published>` via `datetime.fromisoformat` after replacing a trailing `Z`). Whitespace in titles collapsed; empty titles skipped; items more than `FEED_DAYS` days before `today` skipped; missing or unparseable date → `today`; if the item has a non-empty `<source>`, `source` is its text and a trailing ` - <source>` is stripped from the title. Raises `ValueError` on XML that does not parse.

- [ ] **Step 1: Write failing tests** `ParseFeedTests` (with `today=date(2026, 12, 19)`): `test_rss_items_titles_and_dates`, `test_old_items_are_skipped`, `test_missing_or_garbage_date_is_today`, `test_atom_entries`, `test_google_news_source_is_stripped_from_title`, `test_bad_xml_raises_value_error`, and `test_norm_ignores_case_and_punctuation` (`norm("Senate Passes Farm Bill!") == "senatepassesfarmbill"`). Create the three fixture files with exactly the cases named.
- [ ] **Step 2: Run** `python3 -m unittest tests.test_poll_buzz.ParseFeedTests -v`. Expected: FAIL (`parse_feed` not defined).
- [ ] **Step 3: Implement** `FEED_DAYS`, `norm`, `parse_feed` in `scripts/poll_buzz.py`; wrap `ET.ParseError` into `ValueError`.
- [ ] **Step 4: Run** `python3 -m unittest discover -s tests`. Expected: all PASS.
- [ ] **Step 5: Commit** `git add scripts/poll_buzz.py tests && git commit -m "Parse RSS and Atom feeds for the buzz poller"` (with the session attribution lines).

### Task 2: Library, counts and the run (GDELT removed)

**Files:**
- Modify: `scripts/poll_buzz.py` (rewrite `main`, delete GDELT code per Global Constraints), `tests/test_poll_buzz.py` (delete `RetryTests`, `ActiveBillsTests`, `ReadStagesTests`, `CollectTests`, `MainTests`; keep `BuzzTests`)

**Interfaces:**
- Consumes: `parse_feed`, `norm` from Task 1.
- Produces: `FEEDS = ROOT / "data" / "feeds.json"` (`{"feeds": [{"name", "url"}]}`); `LIBRARY = ROOT / "data" / "headlines.json"` (`{"hits": [{"bill", "title", "source", "date"}]}`); `PAUSE = 2`; `FeedError(Exception)`;
  `hits_from(items: list[dict], feed_name: str, bills: list[dict]) -> list[dict]` (one hit per matching bill per item; `source` is the item's `source` or `feed_name`);
  `update_library(library: list[dict], hits: list[dict], bills: list[dict], today: date) -> list[dict]` (adds non-duplicates, drops hits older than 7 days and for bills not in `bills`, sorted by date descending then bill then title);
  `counts_from(library: list[dict], bills: list[dict]) -> dict[str, int]` (every watchlist bill id, 0 if none);
  `fetch_feed(feed: dict, offline: str | None) -> bytes` (raises `FeedError`; offline reads `<offline>/<re.sub(r"\W+", "_", name.lower()).strip("_")>.xml`, a missing file is a `FeedError`);
  `main(argv: list[str]) -> int` (supports `--offline DIR`; one log line per feed: `<name>: ok, <n> item(s), <m> match(es)` or `<name>: FAILED (<reason>)`; prints `Library unchanged` / `Wrote ...` style lines).

- [ ] **Step 1: Write failing tests**: `HitsTests` (`test_title_alias_and_number_match`, `test_low_number_alone_does_not_match`, `test_item_source_overrides_feed_name`, `test_one_item_can_hit_two_bills`); `LibraryTests` (`test_adds_new_hits`, `test_same_title_from_two_sources_counts_once`, `test_drops_hits_older_than_seven_days`, `test_drops_hits_for_bills_not_on_watchlist`, `test_counts_from_zero_for_quiet_bills`); `MainTests` using a temp dir with patched `pb.WATCHLIST`, `pb.OUT`, `pb.LIBRARY`, `pb.FEEDS`, `pb.time.sleep` and an `--offline` dir of fixtures: `test_counts_written_from_feeds`, `test_one_feed_missing_others_stand_exit_0`, `test_all_feeds_missing_exit_1_and_nothing_written`, `test_second_run_keeps_earlier_hits_and_rewrites_nothing_if_unchanged`, `test_corrupt_library_starts_empty`, `test_missing_feeds_file_exit_1_with_message`, `test_syndicated_copy_counts_once` (Google News ` - Reuters` title and the same title from another feed).
- [ ] **Step 2: Run** `python3 -m unittest discover -s tests`. Expected: FAIL (new names not defined).
- [ ] **Step 3: Implement** the Interfaces above in `scripts/poll_buzz.py`: precompute each bill's lower-cased names once per run and pass them to `matches(..., lowered)`; live fetch uses `urllib.request` with `UA` and a 20 s timeout and maps any `HTTPError`/`URLError`/`TimeoutError` to `FeedError`; update the module docstring to describe the feed library.
- [ ] **Step 4: Run** `python3 -m unittest discover -s tests`. Expected: all PASS, no GDELT names left (`grep -n "gdelt\|GDELT\|Blocked\|RETRY" scripts/poll_buzz.py` prints nothing).
- [ ] **Step 5: Commit** `git add scripts tests && git commit -m "Build buzz from RSS feeds instead of GDELT"` (with the attribution lines).

### Task 3: Feed list, schedule and docs

**Files:**
- Create: `data/feeds.json`, `data/headlines.json` (`{"hits": []}`)
- Modify: `.github/workflows/poll-buzz.yml`, `README.md` (the "News buzz" section), `tests/test_poll_buzz.py`

**Interfaces:**
- Consumes: `pb.FEEDS` format from Task 2.

- [ ] **Step 1: Write failing test** `FeedsFileTests.test_real_feeds_file_is_valid`: reads the real `data/feeds.json`; every entry has non-empty `name` and an `https://` `url`; names are unique; names include `Associated Press` and `Reuters`; at least 8 entries.
- [ ] **Step 2: Run** it. Expected: FAIL (file missing).
- [ ] **Step 3: Create** `data/feeds.json` with the candidate list from the spec (Roll Call, The Hill, Politico Congress, NPR Politics, CBS News Politics, ABC News Politics, NBC News Politics, The Guardian US Politics, Washington Post Politics, NYT Politics, Fox News Politics, Washington Examiner, CNN Politics, Federal News Network, UPI, and the two Google News feeds named `Associated Press` and `Reuters`), and `data/headlines.json`. Change the workflow: cron `17 * * * *`, `timeout-minutes: 10`, stage and commit both `data/buzz.js` and `data/headlines.json` when either changed. Rewrite the README "News buzz" section (feeds list, hourly, 7-day headline library, how to add or remove a feed, that a new bill's buzz builds up from the day it is added, and that the first run's log shows which feeds work).
- [ ] **Step 4: Run** `python3 -m unittest discover -s tests` (all PASS) and `python3 scripts/poll_buzz.py --offline tests/fixtures/rss` (exit 0, one log line per feed; feeds without a fixture show `FAILED`); then `git checkout data/buzz.js data/headlines.json` to drop test noise.
- [ ] **Step 5: Commit** `git add data/feeds.json data/headlines.json .github/workflows/poll-buzz.yml README.md tests && git commit -m "Add the feed list, hourly schedule and docs for RSS buzz"` (with the attribution lines), then push `claude/buzz-at-scale`.

---

**Self-review:** Spec behaviours 1-9 map to Task 3 (feeds, workflow, README), Task 1 (fetch parsing, source stripping, 7-day cut), Task 2 (match, library, counts, failure handling, writing, removal). Names are consistent across tasks (`parse_feed`, `norm`, `hits_from`, `update_library`, `counts_from`, `fetch_feed`, `FeedError`, `FEEDS`, `LIBRARY`). Real feed URLs are unverified by design; the first live run's log decides which stay.
