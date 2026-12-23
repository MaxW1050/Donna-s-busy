# Year-End Accuracy and Front Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the tracker accurate about presidential action and the end of the 119th Congress, and put the news where a reader sees it.

**Architecture:** Status facts are worked out in `scripts/`, news reports in `worker/`, and drawing in `js/app.js`, ported to `ios/DonnaCore`. Each task ships on its own.

**Tech Stack:** Python 3 standard library, plain JavaScript and CSS, Cloudflare Worker, SwiftUI.

**Spec:** A review of the site as a political reporter would read it, 2026-12-23. Its findings are restated in each task.

## Deadlines

| By | What happens | Tasks that must be live |
|---|---|---|
| Dec 30 | Ten-day window ends for bills presented Dec 18, including the farm bill | 1, 3 |
| Jan 2 | Window ends for bills presented Dec 22 | 1, 3 |
| Jan 3 | **The site switches to the 120th Congress and every 119th bill leaves the page** | 2 |

Do the tasks in order. Tasks 1 to 4 are time-bound; 5 to 9 are not, except that 9's party colors matter from Jan 3.

## Decisions to confirm

1. **Task 2:** keep showing the 119th Congress until Jan 17, so late signatures and vetoes still appear. New 120th bills wait two weeks. The other choice is to switch on Jan 3 as now.
2. **Task 1:** write "It became Public Law X." when no signature is recorded, without claiming it was unsigned, since a missing record can be a delay.
3. **Task 8:** keep the companion section and only mute it.

## Global Constraints

- Scripts use the Python standard library only; tests stay offline with fixtures in `tests/fixtures`.
- No hand corrections in `data/`. Fix the rule.
- Colors are the existing CSS variables; `Theme.swift` matches them.
- A display change in `js/app.js` is ported to `Rules.swift`, then `node ios/tools/make_golden.mjs` and `cd ios/DonnaCore && swift test`.
- Pollers stay gentle: few requests, stop quietly on errors.
- Before each push: `python3 -m unittest discover -s tests` and `git pull --rebase`.
- A news report never moves a bill's line.
- Visual tasks (3, 5, 6, 8) start with `frontend-design:frontend-design` and end with `design:design-critique`; 8 also gets `design:accessibility-review`.

## Review Focus

- An enacted bill with no "Signed by President." action: no signature is claimed (Task 1).
- A presentment whose ten days cross Sundays and New Year: the date is right (Task 3).
- "Trump set to sign farm bill" and "Trump signs order on food stamps under farm bill": neither is a signing (Task 4).
- The bill list not loading: no Congress-wide line, rather than zeros (Task 5).
- A week with no bill at three headlines: no empty "In the news" heading (Task 6).

---

### Task 1: Claim a signature only when one is recorded

Today `analyze()` writes "President signed the bill." for every enacted bill that was not a veto override.

**Files:** `scripts/update_bills.py` (`analyze`, `build_bill`, `slim_twin`, `miswritten`), `js/app.js` (`STAGES`, `stageLabel`, `LABELS`), `Stage.swift`, `Rules.swift`; test `tests/test_update_bills.py`.

**Interfaces:** Produces `bill["signed"] = True` when an action starts "Signed by President".

- [ ] Tests: `test_law_without_a_recorded_signature_claims_none` asserts the law event is `"It became Public Law 119-200."` and no event contains "signed". `test_signed_law` gains the "Signed by President." action and asserts `signed is True`. `test_a_card_claiming_a_signature_without_the_flag_is_built_again` asserts `miswritten(card)`.
- [ ] Run `python3 -m unittest discover -s tests -p "test_update_bills.py"`; expect the new tests to fail.
- [ ] Implement. `miswritten` also returns True for an event starting "President signed the bill." on a card with no `signed`.
- [ ] Rename "Signed into law" to "Became law" (stage label and count). The President station's description becomes "The President signs it, or it becomes law without a signature."
- [ ] Port, regenerate golden, run all tests, commit: "Claim a presidential signature only when recorded".

### Task 2: Keep the 119th Congress up while its bills await the President

`update_index.main` uses `current_congress(today)`, which turns to 120 on Jan 3 and replaces the list the page is built from.

**Files:** `scripts/update_bills.py`, `scripts/update_index.py`; test `tests/test_update_index.py`.

**Interfaces:** Produces `list_congress(day: date) -> int` = `current_congress(day - timedelta(days=14))`, used only for the bill list.

- [ ] Test: `list_congress(date(2027, 1, 3)) == 119`, `(date(2027, 1, 16)) == 119`, `(date(2027, 1, 17)) == 120`.
- [ ] Check every other caller of `current_congress` and `sitting`, so that between Jan 3 and 16 no 119th bill is dropped by `update_bills.py` or `update_cards.py`, and no 120th headline is credited to it.
- [ ] Implement, test, commit: "Keep the outgoing Congress listed for two weeks".

### Task 3: Show the signing window and handle pocket vetoes

**Files:** `scripts/update_bills.py`, `scripts/update_index.py` (`stage_of`), `js/app.js` (`popText`, `prepList`, footer), `index.html`, `Models.swift`, `Rules.swift`; tests `tests/test_update_bills.py`.

**Interfaces:** Produces `signing_deadline(presented: date) -> date` (tenth day after, Sundays not counted) and `bill["signBy"]` (ISO date) on presented bills that are neither law nor vetoed.

- [ ] Tests: Dec 18, 2026 gives Dec 30, 2026; Dec 22, 2026 gives Jan 2, 2027. An action "Pocket Vetoed by President." gives `vetoed` and `vetoFinal`.
- [ ] Before writing the pocket-veto rule, confirm Congress.gov's wording from a past pocket veto through the API, and use it in the test.
- [ ] Popup on the desk: "Presented to the President, Dec 18" then "Sign by Dec 30". Once the date passes: "Window ended Dec 30. Awaiting the record". Never guess law or pocket veto.
- [ ] Footer copy: "The 119th Congress ends on January 3, 2027. Bills still in Congress then expire. A bill on the President's desk has ten days, not counting Sundays: unsigned, it becomes law, unless Congress has adjourned and so cannot take it back (a pocket veto)."
- [ ] Port, regenerate golden, test, commit: "Show the signing window and recognize pocket vetoes".

### Task 4: Report a signing or veto from the news as not yet official

**Files:** `worker/src/news.js`, `state.js`, `watcher.js`; `js/app.js` (`waitingFor`, `unofficial`, `popText`); `Rules.swift`; tests `worker/test/news.test.js`, `state.test.js`.

**Interfaces:** `claims()` can return `{bill, chamber: "president", outcome: "signed"|"vetoed"}`. The watcher's bill records gain `presented`, `vetoed` and `updated`.

- [ ] Tests, claimed: "Trump signs farm bill into law", "Trump vetoes Epstein bill". Not claimed: "Trump to sign farm bill", "Trump set to sign farm bill", "Will Trump sign the farm bill?", "Trump signs order on food stamps under farm bill".
- [ ] Tests in `state.test.js`: a report opens only for a presented bill, for news published after presentment, and is dropped once the bill is law or vetoed.
- [ ] Implement. History line: "AP and UPI report the President signed this bill. Not yet official." Popup: "Signing reported, not yet official".
- [ ] `(cd worker && npm test)`, port, `swift test`, commit: "Report presidential action from the news as unofficial".
- [ ] After merge, deploy the worker with `npx wrangler deploy` in `worker/`. Merging does not do it.

### Task 5: Count the whole Congress

"2 signed into law" counts only the 104 bills on the page; Congress.gov lists 166 public laws.

**Files:** `js/app.js` (`tally`, `prepList`), `css/styles.css`, `TallyView.swift`; test `tests/search.test.mjs`.

- [ ] Test: with a fixture list, the line reads "All of the 119th Congress: N became law · M on the President's desk · K vetoed." With the list blocked, there is no such line.
- [ ] Count from `index.json`: law is `stage == "law"`; desk is latest action "Presented to President"; vetoed matches the veto wording from Task 3.
- [ ] Label the existing chips "On this page". On iPhone, which has no full list, change only the label.
- [ ] Check N against `api.congress.gov/v3/law/119` (`pagination.count`) and explain any gap before shipping.
- [ ] Commit: "Show counts for the whole Congress".

### Task 6: Put the news at the top

The farm bill is 93rd of 104 in the default order.

**Files:** `js/app.js` (`render`), `css/styles.css`, `ListQuery.swift`, `Rules.swift`, `BillListView.swift`; tests `tests/search.test.mjs`, `ListQueryTests.swift`.

**Interfaces:** Produces `frontPage(rows, buzz) -> {news, rest}`: `news` is at most 5 bills with 3 or more headlines, most first; `rest` is the others in their existing order.

- [ ] Test: counts 34, 20, 1, 1 give a two-bill `news` group; all below 3 gives none and no heading.
- [ ] Show "In the news this week" and "Recently moved" headings only on the default view (no search, no count picked, default sort).
- [ ] Spot-check this week's headlines for bills the matcher missed; only 4 bills register. Record the result; change matching only in a separate task.
- [ ] Port, regenerate golden, test, commit: "Lead the list with bills in the news".

### Task 7: Refresh descriptions and say what is not tracked

**Files:** `scripts/update_bills.py` (`build_bill`), `index.html`; test `tests/test_update_bills.py`.

- [ ] Test: a bill whose `updated` changed takes the new summary; if the request returns nothing, the old one stays; an unmoved bill asks for none.
- [ ] Implement. This adds one request per moved bill, at most 20 a run.
- [ ] Add to the footer: "A bill's text can pass inside a larger bill. The tracker does not show that."
- [ ] Commit: "Refresh descriptions when a bill moves".

### Task 8: Quiet the companions that went nowhere

28 of the 32 companions on the page never passed either chamber.

**Files:** `js/app.js` (`twinBlock`), `css/styles.css`, `CompanionRow.swift`, `Rules.swift`; test `tests/pairs.test.mjs`.

- [ ] Test: a twin at `introduced` or `committee` gets class `quiet` and reads "Companion, not passed"; one at `first` or later reads "View companion". Both still open.
- [ ] Style `quiet` with `var(--gone)`, keeping the touch target; run the accessibility review.
- [ ] Port, regenerate golden, test, commit: "Mute companions that have not passed a chamber".

### Task 9: Be ready for the 120th Congress

**Files:** `js/app.js` (`CONTROL` and its users), `index.html`, `Stage.swift`, `Rules.swift`; tests `ParityTests.swift`, `tests/data.test.mjs`.

**Interfaces:** `CONTROL` becomes keyed by Congress: `CONTROL[119] = {house: "R", senate: "R", president: "R"}`, plus `CONTROL[120]`.

- [ ] Look up which party controls each chamber of the 120th Congress from an official source. Do not fill it from memory.
- [ ] Test: a 119th bill keeps 119th colors when the data is from the 120th.
- [ ] Take "119th", "2025 to 2027" and the end date in the page text from the bills' `congress`.
- [ ] Check the Senate feed address in `scripts/poll_live.py`, which names `119_2`.
- [ ] Commit: "Key party colors and page wording to the Congress".
