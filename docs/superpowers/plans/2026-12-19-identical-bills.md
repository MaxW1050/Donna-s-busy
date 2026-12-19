# Identical Bills Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give a bill that has an identical twin in the other chamber a "View identical bill" button that opens the twin's progress line below its own, with both lines converging on one arrow tip at "President".

**Architecture:** The updater finds each bill's twin (Congress.gov "Identical bill" link, else a 95% word-level text match among same-title other-chamber "Related" bills, else a watchlist `identical` override), and stores a slim copy of the twin inside the bill in `data/bills.js`. Pair scores (never bill text) are cached in `data/twins.json`, and are discarded once the bills they involve become law. The page draws both lines with one shared function.

**Tech Stack:** Python 3 standard library (updater, `unittest`); plain JavaScript and CSS (no build step).

**Spec:** `docs/superpowers/specs/2026-12-19-identical-bills-design.md`

## Global Constraints

- Python standard library only; no new dependencies (the updater is stdlib-only today).
- A pair is a twin at text similarity `>= 0.95` (constant `THRESHOLD = 0.95`), measured word by word on the bill body.
- Compare the body inside `<legis-body>` (or `<resolution-body>`); fall back to the whole document if neither exists.
- Compare each bill's earliest available text version against every version of the other bill, in both directions; the best score counts.
- Candidates for the text check: bills in the *other chamber*, *same Congress*, whose normalized title equals the bill's title. Never the farm bill's other ~50 related bills.
- Only "Identical bill"-labeled links from other-chamber bills are trusted without a text check.
- A failed twin lookup keeps the bill's previous `twin` data; it never fails the bill or the run.
- No bill text is ever written to disk. `data/twins.json` is `{"pairs": {...}, "done": [...]}`: pair scores and the ids of frozen bills.
- A bill is settled only when `stage == "law"` (signed, or veto overridden). A vetoed bill is *not* settled: Congress can still override. Settled bills stop being looked up (see Task 3). Pair scores are kept only while at least one of the two bills is tracked and unsettled.
- A score `< 0.95` is trusted for one day, then re-checked; a score `>= 0.95` is final until pruned.
- At most `MAX_COMPARISONS_PER_RUN = 5` new text comparisons per run; the rest wait for the next run.
- A twin that is not on the watchlist is built without the summary request.
- No "related bills" display, no "possibly identical" or confirm step, no paid sources, no merged-bill display.
- Tests run offline: `python3 -m unittest discover -s tests`.

## Review Focus

Situations a real reader or the updater could hit that the design never spells out. Each line says what happens and what should happen, and Tasks 2-4 each have a test for theirs.

1. **A big bill with dozens of "related" bills (the farm bill).** Should download text for almost none of them: only bills in the other chamber, from this Congress, with the same title. (Task 2)
2. **Same title, wrong bill.** S. 874 has the same title as S. 4631 but is also a Senate bill; a bill from the previous Congress can share a title too. Neither should ever be called the twin. (Task 2)
3. **Congress.gov is down halfway through a run.** The bill keeps the twin it had before; other bills are unaffected and the run does not fail. (Task 3)
4. **A bill that became law, then forgotten.** Once a bill is settled (a veto alone does not count, since it can be overridden) the updater stops asking about it, keeps its last twin, and deletes its stored scores. A bill removed from the watchlist does the same. (Task 3)
5. **Dozens of twin pairs at once.** No run makes more than 5 new text comparisons; the rest are picked up on later runs. (Task 3)
6. **Phone-sized screens and keyboards.** The button works with the keyboard, announces open/closed, and the two lines do not push the page sideways at 375 px wide. (Task 4)

---

### Task 1: Text comparison helpers

**Files:**
- Create: `scripts/twins.py`
- Test: `tests/test_twins.py`

**Interfaces:**
- Produces (all pure, no network):
  - `THRESHOLD = 0.95`
  - `normalize_title(title: str) -> str`: lowercase, runs of non-alphanumerics become one space, stripped.
  - `body_words(xml: str) -> list[str]`: lowercase tokens (`[a-z0-9]+`) of the first `<legis-body>` or `<resolution-body>` element with tags removed and entities unescaped; whole document if neither exists; `[]` for empty input.
  - `RUN = 4`: words in a stretch that counts as shared text.
  - `similarity(a: list[str], b: list[str], floor: float = 0.0) -> float`: the lower of two shares, each the fraction of one text's words that sit inside a `RUN`-word stretch the other text contains (linear time); `0.0` if either list is empty; `1.0`/`0.0` by equality when a text is shorter than `RUN`; `0.0` without scoring when the shorter text is under `floor` times the longer's length. *(Changed in the final review from difflib's ratio, which was quadratic: see the ledger ruling.)*
  - `best_similarity(versions_a: list[list[str]], versions_b: list[list[str]]) -> float`: versions are oldest first; the max of the score of `a[0]` against each `b` and of `b[0]` against each `a`, using `floor=THRESHOLD`, each version fingerprinted once; `0.0` if either list is empty.

- [ ] **Step 1: Write the failing tests** in `tests/test_twins.py` (import `twins` after putting `scripts/` on `sys.path`, as `tests/test_update_bills.py` does):
  - `test_normalize_title`: `normalize_title("Save Our Sequoias Act") == normalize_title("  SAVE our sequoias act. ")`; and `normalize_title("A Bill, of 2026") == "a bill of 2026"`.
  - `test_body_words_reads_only_the_body`: `body_words("<bill><metadata>ignore me</metadata><legis-body><section>Sec. 1. Short&amp;title</section></legis-body></bill>") == ["sec", "1", "short", "title"]`.
  - `test_body_words_resolution_body_and_fallback`: a `<resolution-body>` document yields its words; `"<p>No body tag</p>"` yields `["no", "body", "tag"]`; `body_words("") == []`.
  - `test_similarity`: identical lists of 100 words give `1.0`; one word changed in 100 gives `0.99`; `similarity(["w"] * 100, ["w"] * 50, floor=0.95) == 0.0`; `similarity([], ["a"]) == 0.0`.
  - `test_best_similarity_uses_every_version_in_both_directions`: with `A0 ≈ B1` only (A0 vs B0 and A1 vs B1 differ by 30% of words) the score is `>= THRESHOLD`; with `B0 ≈ A1` only it is `>= THRESHOLD`; with only `A1 ≈ B1` (neither earliest) it is `< THRESHOLD`; `best_similarity([], [["a"]]) == 0.0`.
- [ ] **Step 2: Run to verify failure:** `python3 -m unittest discover -s tests -p "test_twins.py" -v`. Expected: `ModuleNotFoundError: twins`.
- [ ] **Step 3: Implement `scripts/twins.py`** with the signatures above.
- [ ] **Step 4: Run to verify pass:** same command. Expected: `OK`.
- [ ] **Step 5: Commit:** `git add scripts/twins.py tests/test_twins.py && git commit -m "Add word-level bill text comparison"`.

---

### Task 2: Find a bill's twin

**Files:**
- Modify: `scripts/update_bills.py`
- Create fixtures in `tests/fixtures/` (see Step 1)
- Test: `tests/test_find_twin.py`

**Interfaces:**
- Consumes: `twins.THRESHOLD`, `twins.normalize_title`, `twins.body_words`, `twins.best_similarity`.
- Produces in `update_bills.py`:
  - `_open(req: urllib.request.Request) -> bytes`: the existing retry loop from `fetch` (429/5xx and `URLError`, up to 4 tries, back-off `3 * 2**attempt`), extracted so `fetch` and `fetch_text` share it. `fetch` behaves exactly as before.
  - `fetch_text(url: str) -> str`: GET with `User-Agent: bill-tracker-updater`, no API key. Offline mode (`OFFLINE_DIR` set): reads `OFFLINE_DIR/text/<last path segment of url>`.
  - `related_bills(congress: int, btype: str, number: int) -> list[dict]`: pages through `bill/{c}/{t}/{n}/relatedbills` (`limit=250`, follow `pagination.next` like `fetch_actions`); each item `{"congress": int, "type": str (lowercase), "number": int, "title": str, "kinds": list[str]}` where `kinds` are the `relationshipDetails[].type` strings.
  - `text_urls(congress: int, btype: str, number: int) -> list[str]`: URLs of the "Formatted XML" format of each entry in `bill/{c}/{t}/{n}/text` `textVersions`, oldest first (the API lists newest first), skipping entries without one.
  - `find_twin(entry: dict, cache: dict, today: str, budget: list[int]) -> dict | None`: returns `{"type": str, "number": int, "how": "watchlist" | "congress.gov" | "text"}` or `None`. Order: (1) `entry["identical"]` like `"hr5578"` (regex `^([a-z]+)(\d+)$`) wins with `how="watchlist"`, no requests; (2) first related item with `"Identical bill"` in `kinds` in the other chamber, `how="congress.gov"`, no text requests; (3) candidates (see Global Constraints), fetching the bill's own API title (`bill/{c}/{t}/{n}` → `["bill"]["title"]`) only when at least one other-chamber, same-Congress, non-identical candidate exists; for each candidate, look up `cache["pairs"][key]` (`key = "|".join(sorted([f"{type}{number}", ...]))`); an entry is reusable when `sim >= THRESHOLD`, or when its `"day"` equals `today`; otherwise, if `budget[0] > 0`, load `text_urls` for both bills, download all versions of both, compute `twins.best_similarity`, decrement `budget[0]`, and store `{"sim": round(score, 3)}` (when `sim >= THRESHOLD`) or `{"sim": round(score, 3), "day": today}` (when below); if `budget[0] == 0` the candidate is skipped and nothing is stored. First candidate with `sim >= THRESHOLD` wins with `how="text"`. `cache` is `{"pairs": {...}, "done": [...]}` and is mutated in place. Chamber of a type: `hr, hjres, hconres, hres` are House; the rest Senate.

- [ ] **Step 1: Create fixtures** (real API shapes; fetch real responses with `curl "https://api.congress.gov/v3/bill/119/s/4103/relatedbills?format=json&limit=250"` and trim; the session proxy supplies the key). Offline file names follow `fetch`: `bill/119/s/4103/relatedbills` → `s_4103_relatedbills.json`.
  - `s_4103_relatedbills.json`: H.R. 2709 with `relationshipDetails` `[{"type": "Identical bill", "identifiedBy": "CRS"}]`, plus H.R. 7567 "Related bill".
  - `s_4631_relatedbills.json`: H.R. 5578 (same title as S. 4631, "Related bill"), S. 874 (same title, Senate), S. 4378 (different title, Senate).
  - `s_4631.json` already exists; add `hr_5578.json`, `hr_5578_actions.json` for Task 3.
  - `s_4631_text.json`, `hr_5578_text.json`: `textVersions` with a "Formatted XML" `url` ending `BILLS-119s4631es.xml` etc.; `tests/fixtures/text/BILLS-119s4631es.xml`, `BILLS-119hr5578ih.xml`: small synthetic `<legis-body>` documents of ~40 identical words (a third file `BILLS-119hr5578eh.xml` with 30% of the words changed).
  - `s_9_relatedbills.json` and `s_9.json` (synthetic, title "Example Act"): a House bill with the same title (`congress: 118`), a House bill with the same title (`congress: 119`, number 90, whose `hr_90_text.json` is `{"textVersions": []}`), and a House bill with a different title.
- [ ] **Step 2: Write the failing tests** in `tests/test_find_twin.py` (set `ub.OFFLINE_DIR`; replace `ub.fetch_text` with a counting fake where noted):
  - `test_identical_label_needs_no_text`: `find_twin({"congress": 119, "type": "s", "number": 4103}, {"pairs": {}, "done": []}, "2026-12-19", [5]) == {"type": "hr", "number": 2709, "how": "congress.gov"}` with `fetch_text` set to raise.
  - `test_related_pair_with_matching_text_is_a_twin`: S. 4631 → `{"type": "hr", "number": 5578, "how": "text"}`; the cache then holds key `"hr5578|s4631"` with `sim >= 0.95`.
  - `test_same_chamber_same_title_is_not_a_twin`: S. 874 is never returned for S. 4631 (the fake `fetch_text` records the URLs asked for; none belong to `s874`).
  - `test_other_congress_and_other_title_are_skipped`: for `s_9`, zero `fetch_text` calls and `find_twin(...) is None` when the same-Congress candidate has no text fixture (empty `text_urls`).
  - `test_watchlist_override_wins`: `find_twin({"congress": 119, "type": "s", "number": 4631, "identical": "hr5578"}, cache)` returns `how="watchlist"` with zero requests of any kind (patch `ub.fetch` to raise).
  - `test_cached_scores_make_no_text_requests`: a second call with the same cache makes zero `fetch_text` calls (positive score); a cached score below 95% with `"day": today` also makes zero; the same entry with yesterday's `"day"` downloads again.
  - `test_below_threshold_is_cached_with_the_day_and_rejected`: point `hr_5578_text.json`'s only version at the changed-words file in a temp copy of the fixtures; result `None`, cached entry has `sim < 0.95` and `"day"` equal to `today`.
  - `test_budget_limits_new_comparisons`: `budget = [0]` → `None`, zero `fetch_text` calls, and nothing added to `cache["pairs"]`; `budget = [1]` → one comparison, afterwards `budget == [0]`.
  - `test_no_text_versions_means_no_twin`: candidate whose text list is empty → `None`.
- [ ] **Step 3: Run to verify failure:** `python3 -m unittest discover -s tests -p "test_find_twin.py" -v`. Expected: `AttributeError` for the missing functions.
- [ ] **Step 4: Implement** `_open`, `fetch_text`, `related_bills`, `text_urls`, `find_twin` in `scripts/update_bills.py` (add `import twins`; `scripts/` is already on the path when run as a script and in tests).
- [ ] **Step 5: Run the whole suite:** `python3 -m unittest discover -s tests`. Expected: `OK` (existing tests unchanged).
- [ ] **Step 6: Commit:** `git add scripts/update_bills.py tests && git commit -m "Find a bill's identical twin"`.

---

### Task 3: Attach twins, freeze settled bills, prune storage

**Files:**
- Modify: `scripts/update_bills.py`, `.github/workflows/update-bills.yml`
- Create: `data/twins.json` (content `{"done": [], "pairs": {}}\n`)
- Test: `tests/test_attach_twins.py`

**Interfaces:**
- Consumes: `find_twin`, `build_bill`.
- Produces in `update_bills.py`:
  - `MAX_COMPARISONS_PER_RUN = 5`; `TWINS = ROOT / "data" / "twins.json"`.
  - `load_twins() -> dict` (returns `{"pairs": {}, "done": []}` when missing or unreadable); `save_twins(cache: dict) -> None` (writes `json.dumps(cache, indent=2, sort_keys=True) + "\n"` only when the text differs from the file).
  - `build_bill(entry, old=None, with_summary=True)`: when `with_summary` is false it skips `summary_from_api` (summary stays `""` unless given). Existing callers and tests are unchanged.
  - `is_settled(b: dict) -> bool`: `b["stage"] == "law"`. A vetoed bill is not settled.
  - `slim_twin(b: dict, how: str) -> dict`: keys `id, number, origin, title, stage, updated, tips, congressUrl, how`, plus `status`, `cleared`, `presented`, `vetoed` when present on `b`; never `events` or `summary`.
  - `attach_twins(watch: list[dict], bills: list[dict], cache: dict, old_by_id: dict, today: str) -> None`, mutating `bills` and `cache`, with one `budget = [MAX_COMPARISONS_PER_RUN]` for the whole run. For each bill (id = `entry.get("id") or f"{type}{number}"`):
    1. id in `cache["done"]` → keep `old_by_id[id]["twin"]` if there is one; no requests.
    2. else if `old_by_id[id]` has a twin whose `how` is not `"watchlist"` and the entry has no `identical`, skip the search and just refresh that twin (step 4); otherwise call `find_twin(entry, cache, today, budget)`.
    3. no twin found → no `twin` key.
    4. twin found or refreshed: if its stored/previous record is settled (`is_settled`) keep it unchanged; else take the already-built bill with the twin's id from `bills`, or `build_bill({"congress": c, "type": t, "number": n}, None, False)`; set `bill["twin"] = slim_twin(twin_bill, how)`.
    5. any exception in steps 2-4 → copy `old_by_id[id].get("twin")` when it exists; the bill and the run carry on.
    6. if `is_settled(bill)` and steps 2-4 finished without an exception → append the id to `cache["done"]`.
  - `prune_cache(cache: dict, watch: list[dict], bills: list[dict]) -> None`: drops every pair whose two ids are not touched by a tracked, unsettled bill (`bills` ids that are not settled); drops `done` ids not on the watchlist; keeps `done` sorted without duplicates.
  - `main` loads the cache, calls `attach_twins` (with `today = date.today().isoformat()`) then `prune_cache` then `save_twins`, and then does the existing unchanged-check and write.

- [ ] **Step 1: Write the failing tests** in `tests/test_attach_twins.py` using the Task 2 fixtures:
  - `test_twin_is_attached_in_slim_form`: build S. 4631, `attach_twins`; `bill["twin"]["number"] == "H.R. 5578"`, `["origin"] == "house"`, `["how"] == "text"`, `"events" not in bill["twin"]` and `"summary" not in bill["twin"]`, and `set(bill["twin"]) >= {"id", "number", "origin", "title", "stage", "updated", "tips", "congressUrl", "how"}`.
  - `test_watchlisted_twin_is_reused_not_rebuilt`: watch both S. 4631 and H.R. 5578; with `ub.build_bill` patched to raise after the two bills are built, S. 4631's twin has `id == "hr5578"`.
  - `test_twin_build_skips_the_summary_request`: with H.R. 5578 not on the watchlist, `ub.summary_from_api` patched to raise; attaching still works.
  - `test_failed_lookup_keeps_previous_twin`: patch `ub.find_twin` to raise `OSError`; with `old_by_id = {"s4631": {"twin": {"id": "hr5578"}}}` the bill keeps `{"id": "hr5578"}`; with no old twin the bill has no `twin` key and no exception escapes.
  - `test_known_twin_is_refreshed_not_searched_again`: with `old_by_id` holding a twin with `how == "text"`, `ub.find_twin` patched to raise: the twin is rebuilt from fixtures and no exception is swallowed into the fallback path (assert the refreshed `stage` equals the fixture's stage).
  - `test_settled_bill_is_frozen`: a bill with `stage == "law"` and an old twin: after one `attach_twins` its id is in `cache["done"]`; on a second call with `ub.find_twin` and `ub.build_bill` patched to raise, the old twin is kept unchanged.
  - `test_settled_twin_is_not_refreshed`: old twin with `stage == "law"`: `ub.build_bill` patched to raise; the old twin is kept.
  - `test_vetoed_bill_and_vetoed_twin_keep_updating`: a bill with `vetoed: True` and `stage` `"second"` is not added to `cache["done"]`, and its pairs survive `prune_cache`; an old twin with `vetoed: True` is rebuilt (so an override that makes it law is picked up).
  - `test_prune_cache`: given `pairs` `{"hr5578|s4631", "hr1|s1", "hr2|s2"}`, tracked unsettled bill `s4631`, tracked settled bill `s1`, and `done == ["s1", "gone"]` with `gone` not on the watchlist: after `prune_cache` only `"hr5578|s4631"` remains in `pairs` and `done == ["s1"]`.
  - `test_at_most_five_new_comparisons_per_run`: a watchlist of 7 bills each with one fixture-backed candidate pair; after `attach_twins`, `fetch_text` was called for no more than 5 pairs' versions and exactly 5 pairs are in `cache["pairs"]`.
  - `test_bill_without_twin_has_no_twin_key`: no related items → no `"twin"`.
- [ ] **Step 2: Run to verify failure:** `python3 -m unittest discover -s tests -p "test_attach_twins.py" -v`. Expected: `AttributeError: attach_twins`.
- [ ] **Step 3: Implement** the functions and the `main` wiring. In `.github/workflows/update-bills.yml`, change the commit step to check `git status --porcelain data/bills.js data/twins.json` and `git add data/bills.js data/twins.json`.
- [ ] **Step 4: Run the whole suite:** `python3 -m unittest discover -s tests`. Expected: `OK`.
- [ ] **Step 5: Live check (not committed):** `CONGRESS_API_KEY=dummy python3 scripts/update_bills.py` (the session proxy injects the real key). Expected: S. 4103 has a twin `H.R. 2709` with `how` `congress.gov`; S. 4631 has `H.R. 5578` with `how` `text`; `data/twins.json` has the `hr5578|s4631` pair, and `done` lists any signed bills; a second run prints `No changes.` and makes no text requests. Copy the generated file out first (`cp data/bills.js "$TMPDIR/bills_with_twins.js"`), then `git checkout data/bills.js data/twins.json` so the bot's live data is not committed.
- [ ] **Step 6: Commit:** `git add scripts/update_bills.py .github/workflows/update-bills.yml data/twins.json tests && git commit -m "Attach identical twins, freeze settled bills, prune stored scores"`.

---

### Task 4: Page: button, twin line, converging tip

**Files:**
- Modify: `js/app.js`, `css/styles.css`, `README.md`

**Interfaces:**
- Consumes: bills in `window.TRACKER.bills[]` that may carry `twin` (shape from `slim_twin`).
- Produces in `js/app.js` (inside the existing IIFE):
  - `meter(b: Bill, withPop: boolean) -> string`: the `<div class="meter">…</div>` HTML now built inline in `card(b)` (track, nodes, scale, hits), extracted unchanged so `card` calls `meter(b, true)`; the twin calls `meter(twin, false)`.
  - `prep(b: Bill) -> void`: the `_pct` / `_hay` setup now in the `BILLS.forEach`; also called for each `twin` with `BY_ID.set(twin.id, twin)` only when that id is not already in `BY_ID`, so tooltips (`BY_ID.get(el.dataset.bill)`) work on twin lines.
  - `twinBlock(b: Bill) -> string`: `""` when `b.twin` is missing; otherwise a `<button type="button" class="twintoggle" aria-expanded="false" aria-controls="tw-<id>">View identical bill (H.R. 2709: Passed the House)</button>` (text is `"View identical bill (" + twin.number + ": " + stageLabel(twin.stage, twin.origin, twin.cleared) + ")"`) and a hidden `<div class="twin" id="tw-<id>" hidden>` holding `meter(twin, false)`, a caption `"<number> · House bill"` (chamber from `twin.origin`, linked to `twin.congressUrl`), and the converging tip.
  - One delegated click handler toggles `hidden`, `aria-expanded`, and the button text (`"Hide identical bill"` when open), next to the existing `.histtoggle` handler. Open state is not persisted.

**Look (revised twice after review of the first build):** no arrow, and the bill's own line is not changed. The companion's line runs to the President column, then a perpendicular line rises to the bill's own President station, broken around the bill's own "President" label. The companion's own President station, label and hover area are hidden. The reader-facing word is "companion" (a toggle "View companion" / "Hide companion", with the companion's name beside it like the bill's own header, a smaller bold number that links to the companion's own card when it is tracked, shown open or closed; watchlist field `companion`).

- [ ] **Step 1: Refactor with no visual change:** extract `meter` and `prep`, run the page against the generated data without twins, confirm nothing changed (card HTML identical: dump `document.querySelector("#list").innerHTML` before and after with a Playwright script in `$TMPDIR`, not committed).
- [ ] **Step 2: Add `twinBlock`, the toggle handler and the CSS.** Reuse `--law`, `--track` and the `.track`, `.node`, `.seg`, `.scale` classes; add only what the converging tip needs (inline SVG or pseudo-elements). The `.twintoggle` button is styled like `.histtoggle`.
- [ ] **Step 3: Verify in the real page** with the generated data from Task 3 (`cp "$TMPDIR/bills_with_twins.js" data/bills.js` temporarily). Playwright script in `$TMPDIR`, chromium with no options; assert and screenshot at 1280 px and 375 px:
  - `#s4103` has `.twintoggle`; cards with no twin have none.
  - Clicking it sets `aria-expanded="true"`, un-hides `#tw-s4103`, and the button reads `Hide identical bill`; clicking again hides it.
  - `document.documentElement.scrollWidth <= window.innerWidth` at 375 px with the twin open.
  - Hovering the twin's third `.hit` shows `#tip` with text from `twin.tips`.
  - Tab to the button and press Enter: opens.
  - Look at both screenshots; the lines must visibly converge on one arrow tip.
  Expected: all assertions pass. Then `git checkout data/bills.js`.
- [ ] **Step 4: Update `README.md`:** add `identical` to the optional watchlist fields (`"identical": "hr5578"` forces a twin, no check); add a short "Identical bills" section: how twins are found (the three rules, 95%), `data/twins.json` is the cache and is committed by the updater, and the button on the card.
- [ ] **Step 5: Run the suite:** `python3 -m unittest discover -s tests`. Expected: `OK`.
- [ ] **Step 6: Commit:** `git add js/app.js css/styles.css README.md && git commit -m "Show an identical bill's line under the card"`.
