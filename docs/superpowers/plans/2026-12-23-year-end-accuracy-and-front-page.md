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
| Jan 3 | The 120th Congress starts; without Task 2 every 119th bill leaves the site | 2 |

Do the tasks in order. Tasks 1 to 4 are time-bound; 5 to 9 are not, except that 9's party colors matter from Jan 3.

## Decisions to confirm

1. **Task 2:** expired 119th bills turn grey. The other choice is to leave their lines as they were.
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
- Visual tasks (3, 5, 8) start with `frontend-design:frontend-design` and end with `design:design-critique`; 8 also gets `design:accessibility-review`.

## Review Focus

- An enacted bill with no "Signed by President." action: no signature is claimed (Task 1).
- A presentment whose ten days cross Sundays and New Year: the date is right (Task 3).
- "Trump set to sign farm bill" and "Trump signs order on food stamps under farm bill": neither is a signing (Task 4).
- The bill list not loading: no Congress-wide line, rather than zeros (Task 5).
- A day with no headlines at all: the default list still reads sensibly, ordered by progress (Task 6).
- "hr1" exists in both Congresses: neither takes the other's history, buzz or companion (Task 2).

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

### Task 2: Keep every bill up when the next Congress starts

Decided Dec 24: no reset. The 119th Congress stays on the site and the 120th is added beside it. Today `update_index.build` drops the old list when the Congress changes, and ids ("hr1") repeat in every Congress.

**Files:** `scripts/update_bills.py` (`entry_id`, `parse_ref`, `home_entries`), `scripts/update_index.py`, `scripts/update_cards.py`, `scripts/publish_data.py`, `js/app.js` (`prepList`, `useCards`, `loadList`, `loadCards`), `js/data.js`, `worker/src/watcher.js`, `Rules.swift` and the iPhone list loading; tests `tests/test_update_bills.py`, `tests/test_update_index.py`, `tests/search.test.mjs`.

**Interfaces:**
- A 119th bill keeps its id ("hr1"), so shared links still work. A later Congress's id carries its number: "120-hr1". `entry_id` writes it and `parse_ref` still returns `(type, number)`.
- When the Congress changes, the finished list and cards stay published on branches `bill-index-119` and `bill-cards-119`, and search reads both Congresses.

- [ ] Tests: `entry_id` gives "hr1" for 119 and "120-hr1" for 120. Building the 120th list leaves the 119th's published. A search for "hr 1" finds both, each labeled with its Congress. `#s4631` still opens the 119th bill.
- [ ] Keep updating the 119th list until Jan 31, 2027, so a late signature or veto reaches bills already on the President's desk.
- [ ] The front page takes its bills from both lists, newest movement first, so 119th bills give way as 120th bills move.
- [ ] A 119th bill that never became law, and is not on the President's desk, shows grey with "Expired when the 119th Congress ended". Its line never reads as waiting.
- [ ] Buzz, floor notes and news reports credit only the sitting Congress (`sitting` already does this; keep it so).
- [ ] Port, regenerate golden, run all tests, commit: "Keep the 119th Congress on the site beside the 120th".

### Task 3: Show the signing deadline and label a pocket veto

Decided Dec 24: show the deadline date. Label a bill "Pocket vetoed by the President" only once a pocket veto has actually happened, even if Congress.gov does not use those words: its deadline passed, it was not signed, and Congress had adjourned for good before the deadline. A passed date alone is not enough, since with Congress still meeting the bill becomes law. Congress.gov recorded the 2007 pocket veto of H.R. 1585 only as "Vetoed by President."

**Files:** `scripts/update_bills.py`, `scripts/update_index.py` (`stage_of`), `js/app.js` (`popText`, `prepList`, `stageLabel`, footer), `index.html`, `Models.swift`, `Rules.swift`; tests `tests/test_update_bills.py`.

**Interfaces:** Produces `signing_deadline(presented: date) -> date` (tenth day after, Sundays not counted) and `bill["signBy"]` (ISO date) on presented bills that are neither law nor vetoed.

- [ ] Tests: Dec 18, 2026 gives Dec 30, 2026; Dec 22, 2026 gives Jan 2, 2027. Deadline passed, no law and Congress adjourned for good gives `vetoed`, `vetoFinal` and `pocketVetoed`; a passed deadline alone, or an adjournment not known, gives none of them.
- [ ] Find an official source that says when Congress has adjourned for good, and test against a saved response. If none can be read, stop and ask before going further.
- [ ] Label it "Pocket vetoed by the President", with the red line of a veto that stands.
- [ ] Popup on the desk: "Presented to the President, Dec 18" then "Sign by Dec 30". Once the date passes: "Window ended Dec 30. Awaiting the record". Never guess the outcome.
- [ ] Footer copy: "The 119th Congress ends on January 3, 2027. Bills still in Congress then expire. A bill on the President's desk has ten days, not counting Sundays: unsigned, it becomes law, unless Congress has adjourned and so cannot take it back (a pocket veto)."
- [ ] Port, regenerate golden, test, commit: "Show the signing deadline and label pocket vetoes".

### Task 4: Report a signing or veto from the news as not yet official

Decided Dec 24: the report shows in History only. It changes nothing on the progress line, including the popup over it.

**Files:** `worker/src/news.js`, `state.js`, `watcher.js`; `js/app.js` (`waitingFor`, `unofficial`); `Rules.swift`; tests `worker/test/news.test.js`, `state.test.js`.

**Interfaces:** `claims()` can return `{bill, chamber: "president", outcome: "signed"|"vetoed"}`. The watcher's bill records gain `presented`, `vetoed` and `updated`.

- [ ] Tests, claimed: "Trump signs farm bill into law", "Trump vetoes Epstein bill". Not claimed: "Trump to sign farm bill", "Trump set to sign farm bill", "Will Trump sign the farm bill?", "Trump signs order on food stamps under farm bill".
- [ ] Tests in `state.test.js`: a report opens only for a presented bill, for news published after presentment, and is dropped once the bill is law or vetoed.
- [ ] Implement. History line: "AP and UPI report the President signed this bill. Not yet official."
- [ ] `(cd worker && npm test)`, port, `swift test`, commit: "Report presidential action from the news as unofficial".
- [ ] After merge, deploy the worker with `npx wrangler deploy` in `worker/`. Merging does not do it.

### Task 5: Count the whole Congress

Decided Dec 24: build it, from the list of every bill the page already downloads.

"2 signed into law" counts only the 104 bills on the page; Congress.gov lists 166 public laws.

**Files:** `js/app.js` (`tally`, `prepList`), `css/styles.css`, `TallyView.swift`; test `tests/search.test.mjs`.

- [ ] Test: with a fixture list, the line reads "All of the 119th Congress: N became law · M on the President's desk · K vetoed." With the list blocked, there is no such line.
- [ ] Count from `index.json`: law is `stage == "law"`; desk is latest action "Presented to President"; vetoed is latest action starting "Vetoed by President".
- [ ] Label the existing chips "On this page". On iPhone, which has no full list, change only the label.
- [ ] Check N against `api.congress.gov/v3/law/119` (`pagination.count`) and explain any gap before shipping.
- [ ] Commit: "Show counts for the whole Congress".

### Task 6: Open the page sorted by media buzz

Decided Dec 24: the page starts sorted by "Media buzz", in place of "Recently moved". No separate "In the news" group. The iPhone app already starts this way (`AppModel.swift`), so it does not change.

**Files:** `index.html` (`#sort`), `js/app.js` (`readParams`, `writeParams`), `README.md`; test `tests/search.test.mjs`.

- [ ] Test: with no address setting the menu reads "Media buzz" and the list runs from most headlines to fewest; `?sort=updated` still gives "Recently moved" and survives a reload.
- [ ] Make "Media buzz" the first and selected choice. `writeParams` leaves out `sort=buzz` and writes `sort=updated`.
- [ ] Bills with equal buzz keep sorting by progress, as now.
- [ ] Update the README where it says recently moved comes first.
- [ ] Regenerate golden, run all tests, commit: "Open the list sorted by media buzz".

### Task 7: Replace early-draft descriptions and say what is not tracked

Decided Dec 24: do not re-fetch descriptions every time a bill moves. Replace only those written about an early draft.

**Files:** `scripts/update_bills.py` (`describe`, `undescribed`), `index.html`; test `tests/test_update_bills.py`.

- [ ] Test: a summary opening "The following analysis is based on draft bill text" is asked for again, at most once a day; it is replaced only by a description that is not about a draft. Any other summary is left alone.
- [ ] Implement, using the existing once-a-day retry and `DESCRIBE_PER_RUN` limit.
- [ ] Add to the footer: "A bill's text can pass inside a larger bill. The tracker does not show that."
- [ ] Commit: "Replace early-draft descriptions".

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
- [ ] Make the page text name both Congresses once both are shown, taken from the bills' `congress`.
- [ ] Commit: "Key party colors and page wording to the Congress".
