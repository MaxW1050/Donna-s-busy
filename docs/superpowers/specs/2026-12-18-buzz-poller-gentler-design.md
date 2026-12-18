# Gentler news-buzz poller (short design)

## Intent
`scripts/poll_buzz.py` counts news headlines per tracked bill from GDELT. GDELT rate-limits per IP (429, "one request every 5 seconds"), and GitHub runner IPs are shared, so runs fail and `data/buzz.js` has never been populated. Buzz is "how much news is there about this bill", not a live feed. Goal: make the poller send fewer, gentler requests and survive partial failure.

## Goals
- Fewer GDELT requests per run; wider spacing between them.
- A throttled bill does not discard the run: keep fresh counts, reuse previous counts for the rest.

## Non-goals / anti-goals
- No live or vote-triggered polling (considered, deferred: approach 2/3).
- No change to headline matching, the 3-hour schedule, or the other two pollers.
- Do not make failures invisible: a run with no fresh data still fails.

## Approaches considered
1. Slim down only (chosen): skip finished bills, space requests, tolerate partial failure.
2. Vote-triggered polling from the House/Senate floor feeds: real-time, but needs a long-running job and commits per vote; not needed for "what is buzzing".
3. Both, staged: rejected for now by the user.

## Behavior
1. Skip a bill if `stage == "law"` and its `updated` date (from `data/bills.js`) is more than 7 days old. Skipped bills get count 0. (Assistant's call; recently signed bills stay in.)
2. `PAUSE` 6s -> 20s between requests.
3. Poll active bills most recently updated first.
4. If a bill exhausts its retries, stop calling GDELT for this run. Bills already fetched get fresh counts; the rest keep their previous counts from `data/buzz.js` (0 if none).
5. Exit 1 only if no bill got fresh data. A partial run exits 0 and prints which bills were stale.

## Left to the builder
Exact retry waits (keep 15/30/45), how a missing/unreadable `data/bills.js` is handled (poll everything), test and README updates.
