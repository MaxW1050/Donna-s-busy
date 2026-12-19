# News buzz that scales to ~1000 bills

## Intent and why
`scripts/poll_buzz.py` asks GDELT one question per bill, 20 s apart. That is ~5.5 h for 1000 bills; the 15-minute budget would refresh only ~45 of them per run and the rest would stay stale forever. The user wants to sort ~1000 bills by media buzz where **the top 20-30 are right and fresh and the long tail is roughly right**. Exact counts for every bill are not needed.

## Observed constraint (2026-12-19 manual run)
GDELT throttles the GitHub runner hard: the run (9 active bills) got 5 requests through in ~6.5 min, with retry waits up to 120 s, then stopped; the other 4 kept their previous counts. All 5 fetched bills counted 0 headlines (unverified whether that is true or a matching problem). So the design must assume **few successful requests per run**, make each request count for many bills, and never depend on finishing.

## Goals
- Top ~30 bills by buzz: counts exact, refreshed every run (3 h).
- Every other bill: checked about once a day or better, spread over many runs.
- Same output shape: `window.BUZZ.counts` (the page reads only this). Works unchanged at 11 bills (fewer requests than today).

## Non-goals / anti-goals
- No live/vote-triggered polling, no change to the 3-hour schedule, no change to headline matching rules (`matches`, `names`, `MIN_NUMBER`), no bulk GDELT files.
- Not fixing Congress.gov API volume in `update_bills.py` (~3 calls per bill; likely too many at 1000 bills). Separate task.
- A run must never get worse than today: exit 1 only if no request succeeded; partial runs keep previous counts.

## Approaches considered
A. **Groups with splitting (chosen):** ask GDELT about several bills at once and match headlines to bills locally; hot bills in small groups, cold bills in large groups; a group whose answer is cut off at 250 headlines is split and re-asked. B. Batching only, uniform rotation: simpler but a bill newly in the news can wait a day and busy bills crowd quiet ones. C. Hot bills only, rest 0: cheapest but the tail is wrong. The user chose A.

## Behaviour
1. **State.** `data/buzz.js` keeps `counts` (unchanged) and gains `checked`: `{bill id: ISO UTC time its count was last refreshed}`. Missing `checked` = never checked.
2. **Which bills.** Start from the existing active-bill filter (skip law older than 7 days, count 0).
3. **Hot set** = (a) the 30 active bills with the highest previous count (count >= 1), plus (b) up to 20 active bills whose `updated` date is within the last 2 days (action just happened, news follows). Everything else is cold. (My calls: 30, 20, 2 days; constants.)
4. **Order of requests.** Hot groups first (highest previous count first), then cold groups, stalest `checked` first (never-checked first, ties in watchlist order).
5. **Groups.** Hot: `HOT_GROUP = 3` bills per request. Cold: `COLD_GROUP = 15`. One GDELT query per group: all bills' names (existing `query` terms) joined with OR, `maxrecords=250`.
6. **Counting.** For each bill in a group, `count(articles, bill)` over the group's articles (existing function). A bill's count is exact when its group's answer was not truncated.
7. **Truncation.** If a group's answer holds the full 250 articles, split the group in half and ask each half again (down to single bills). If a single bill is still 250, its count is capped at 250.
8. **Stopping.** Keep today's rules: 20 s between requests, retries 15/30/45 s, stop on the first refusal (`Blocked`) or when `BUDGET_SECONDS` is spent. Bills not reached keep their previous count and previous `checked`.
9. **Writing.** Bills refreshed this run get the new count and `checked = now`. Rewrite the file only when counts or `checked` changed (checked always changes on a fresh run, so a run with at least one fresh bill rewrites). Exit 1 only if no group succeeded.
10. **Docs.** README and script docstring describe tiers, groups, and the `checked` map.

## Constraints
Standard library only. Query length: GDELT's limit is undocumented, so `COLD_GROUP` is a constant; the builder must keep the full GET URL well under ~2000 characters (cap the group size by URL length if needed). Job timeout 25 min; budget 15 min.

## Left to the builder
Exact function split (suggest `pick_groups`, `ask_group` with splitting, `collect` using them), test fixtures for truncation and ordering, how to cap group size by URL length, handling of two bills with identical names in one group.
