# Gentler News-Buzz Poller Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `scripts/poll_buzz.py` send fewer, slower GDELT requests and keep partial results when GDELT throttles it.

**Architecture:** A new `active_bills()` filter decides which watchlist bills to poll (not-yet-law, or law for 7 days or less), newest activity first. `main()` polls only those, spaced 20s apart; when a bill exhausts its retries it stops calling GDELT and the remaining bills keep their previous counts from `data/buzz.js`.

**Tech Stack:** Python 3 standard library, `unittest` (run with `python3 -m unittest discover -s tests`).

**Spec:** `docs/superpowers/specs/2026-12-18-buzz-poller-gentler-design.md`

## Global Constraints

- Standard library only; no new dependencies.
- Retry waits stay `RETRY_WAITS = (15, 30, 45)`; `MAX_RETRY_WAIT = 120` unchanged.
- `PAUSE` becomes 20 (seconds) between live requests; offline mode never sleeps.
- A bill is skipped only if `stage == "law"` and `updated` is **more than 7 days** before today. Skipped bills get count 0.
- Exit 1 only if no active bill got fresh data (and there was at least one active bill); otherwise exit 0.
- `data/buzz.js` stays `window.BUZZ = {"window", "counts", "checkedAt"}`; rewritten only when counts change.

## Review Focus

- `data/bills.js` missing or unreadable: poll every watchlist bill (nothing is skipped).
- A watchlist bill absent from `data/bills.js`, or with a malformed `updated`: treated as active, sorted last.
- A law bill exactly 7 days old: still active (boundary is strictly more than 7 days).
- First run ever (no `data/buzz.js`) with a failure partway: unfetched bills get 0, not a crash.
- A bill removed from the watchlist: its old count must not be carried into the new file.
- GDELT blocked on the very first request: file untouched, exit 1.

---

### Task 1: Choose which bills to poll

**Files:**
- Modify: `scripts/poll_buzz.py`
- Test: `tests/test_poll_buzz.py`

**Interfaces:**
- Produces: `STATE = ROOT / "data" / "bills.js"`; `ACTIVE_DAYS = 7`;
  `read_stages() -> dict[str, dict]` (bill id → `{"stage": str, "updated": str}`, `{}` if the file is missing or unparseable; parse by slicing from the first `{` to the last `}`);
  `active_bills(bills: list[dict], stages: dict, today: date) -> list[dict]` (watchlist entries to poll, newest `updated` first; entries with no usable `updated` last, original order preserved among ties).

- [ ] **Step 1: Write failing tests** in a new `ActiveBillsTests` class: `test_skips_law_older_than_seven_days` (law, updated 8 days ago → excluded), `test_keeps_law_at_exactly_seven_days`, `test_keeps_non_law_whatever_the_age`, `test_orders_newest_first_unknown_last`, `test_unknown_or_malformed_updated_is_active` (missing from `stages`, and `updated: "garbage"`), `test_empty_stages_keeps_everything`. Use `today=date(2026, 12, 18)` and bills built with `bill_id()`-compatible `{"type","number"}`.
- [ ] **Step 2: Run** `python3 -m unittest tests.test_poll_buzz.ActiveBillsTests -v`. Expected: FAIL (`active_bills` not defined).
- [ ] **Step 3: Implement** `read_stages` and `active_bills` in `scripts/poll_buzz.py`. Add a test for `read_stages` on a tmp file (valid, missing, garbage → `{}`) by patching `pb.STATE`.
- [ ] **Step 4: Run** the full suite `python3 -m unittest discover -s tests`. Expected: all PASS.
- [ ] **Step 5: Commit** `git add scripts/poll_buzz.py tests/test_poll_buzz.py && git commit -m "Pick active bills for the buzz poll"` (end the message with the session attribution lines).

### Task 2: Polite, partial-failure-tolerant run

**Files:**
- Modify: `scripts/poll_buzz.py`, `README.md` (the "News buzz" paragraph), module docstring
- Test: `tests/test_poll_buzz.py`

**Interfaces:**
- Consumes: `active_bills`, `read_stages` from Task 1.
- Produces: `PAUSE = 20`;
  `read_buzz() -> dict` (parsed `data/buzz.js` payload, `{}` if missing/unparseable; main reuses it for the "unchanged?" check);
  `collect(bills: list[dict], active: list[dict], previous: dict[str, int], offline: str | None) -> tuple[dict[str, int], list[str]]` returns `(counts, stale_ids)`. `counts` has an entry for **every** watchlist bill: fresh count for fetched bills; `previous.get(id, 0)` for active bills not fetched (those ids also go in `stale_ids`); 0 for skipped bills. Only watchlist bills appear. It sleeps `PAUSE` between live requests only, and on `Blocked` stops fetching (the failing bill and all later active bills are stale).

- [ ] **Step 1: Write failing tests** in a new `CollectTests` class, patching `pb.fetch` and `pb.time.sleep`:
  `test_fresh_counts_for_active_zero_for_skipped`; `test_blocked_midway_keeps_previous_counts` (3 active, `fetch` raises `Blocked` on the 2nd → 1st fresh, 2nd and 3rd = previous, `stale_ids` = those two, `fetch` not called a 3rd time); `test_blocked_first_request_everything_stale`; `test_missing_previous_defaults_to_zero`; `test_ignores_previous_counts_for_bills_not_in_watchlist`; `test_pauses_between_live_requests_only` (sleeps == `[pb.PAUSE]` for 2 bills live, `[]` offline).
  Add `MainTests` with `pb.WATCHLIST`, `pb.STATE`, `pb.OUT` pointed at a tmp dir: `test_partial_run_exits_0_and_writes_merged_counts`, `test_no_fresh_data_exits_1_and_leaves_file_untouched`, `test_unchanged_counts_do_not_rewrite`.
- [ ] **Step 2: Run** `python3 -m unittest tests.test_poll_buzz.CollectTests tests.test_poll_buzz.MainTests -v`. Expected: FAIL.
- [ ] **Step 3: Implement** `PAUSE = 20`, `read_buzz`, `collect`, and rewire `main(argv)`: read stages → `active_bills(..., date.today())` → `collect` → exit 1 with the existing "GDELT unavailable, no changes made" message only when there is at least one active bill and every active bill is stale; otherwise write as before and print `Stale (kept previous count): <ids>` when `stale_ids` is non-empty. Update the module docstring (new pacing, skip rule, partial-run behavior) and the README "News buzz" paragraph (every 3 hours, law bills older than 7 days skipped, 20s spacing, partial results kept).
- [ ] **Step 4: Run** `python3 -m unittest discover -s tests`. Expected: all PASS. Then run `python3 scripts/poll_buzz.py --offline tests/fixtures/buzz` and expect a `Wrote …` or `No buzz changes.` line, exit 0, with `git diff data/buzz.js` reviewed and reverted if it only contains test noise.
- [ ] **Step 5: Commit** `git add scripts/poll_buzz.py tests/test_poll_buzz.py README.md && git commit -m "Poll buzz gently and keep partial results"` (with the attribution lines), then push to `claude/zealous-carson-tqplgn`.

---

**Self-review:** Spec behaviors 1–5 map to Task 1 (skip rule, ordering) and Task 2 (spacing, stop-on-exhaustion with carried counts, exit rule). Names are consistent across tasks (`active_bills`, `read_stages`, `collect`, `read_buzz`). Plan is proportionate to the spec: signatures and test names only.
