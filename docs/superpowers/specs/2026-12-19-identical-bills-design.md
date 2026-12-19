# Identical bills: parallel progress lines (design)

Status: awaiting approval. Date: 2026-12-19.

## Intent

When the House and Senate each hold a bill with the same text (an "identical bill", informally a "companion"), either one can be the vehicle that reaches the President. A card that shows only its own bar can sit at "Introduced" while its twin has already passed a chamber. Donna should show the two bills racing toward one signature.

## What the reader sees

*Terminology: readers see "companion bill". The code and this document say "twin" internally, and Congress.gov's own label, "Identical bill", is used only where it is matched.*

A card for a bill that has a companion gets one row under the bill's line: a toggle, "View companion" (it reads "Hide companion" when open), and the companion's name written the way the bill's own header is: its number in bold ("H.R. 2709"), in a smaller size. There is no Congress.gov link in the row. When the companion is also on the watchlist, the number is a link to its own card on the page (clearing any search or filter that hides it); otherwise it is plain text, because Donna only has cards for tracked bills. The row looks the same open or closed, so the number appears once. Its left edge lines up with the "Introduced" label of the bill's own line above it (measured, since that label is centred under the first station). Pressing the toggle opens the companion's progress line directly under that row. **The bill's own line is left exactly as it is.** The companion's line runs right to the same column as the President station, then turns up in a perpendicular line that rises to that station. The perpendicular line is broken where the bill's own "President" label sits, so the label reads as part of the line. The companion's own President station and label are not drawn: the bill's are the ones both lines lead to.

```
S. 4103  Senate bill                       
Save Our Sequoias Act

 ●━━━━●━━━━●━━━━◎╌╌╌╌╌╌╌╌○
 Intro Cmte Senate House  ┆
 ▾ Hide companion  H.R. 2709
                           President
                              ┆
 ●━━━━●━━━━●━━━━●━━━━━━━━━┘
 Intro Cmte House Senate
```

The perpendicular line is purple once the companion has reached the President, gray before. The companion's labels follow its own chamber. Pressing the toggle again closes the line and leaves the card exactly as it was. Cards with no companion get no button.

## Goals

- Show true identical twins as two parallel lines meeting at the President.
- Find twins automatically; let the watchlist force or override a link.
- Keep the code small and the API traffic low.

## Non-goals and anti-goals

- No "related bills" display. A major bill can have 50+ related bills; parallel lines mean "same text" only.
- No "possibly identical" or "ask to confirm" step. A pair is a twin or it is not.
- No paid or closed data sources.
- Not designed here: what the card shows once the twins merge into one bill and only one reaches the President. That comes later.
- Not decided here: any "very similar bill" pointer for 80-95% matches.

## How twins are found

1. **Congress.gov's identical-bill link.** The related-bills list marks pairs "Identical bill" (a human call by the Congressional Research Service). This is trusted as is. Example: S. 4103 and H.R. 2709.
2. **Text comparison for pairs the API tags only "Related"** (example: S. 4631 and H.R. 5578).
   - Candidates: bills in the *other chamber* from the bill's related list, and only those whose normalized title equals the bill's title. This keeps the farm bill's ~50 related bills from triggering ~50 downloads. Identical bills with different titles are caught by rule 3.
   - Score the body text (inside `<legis-body>`): the share of each text's words that sit inside a 4-word stretch the other text also contains, taking the lower of the two directions. A twin if the score is 95% or more. The work is linear in length. (A first version used difflib's ratio, which took 73 seconds for one comparison of the 204,000-word farm bill and could have run a job past its 10-minute limit.)
   - The candidate's versions are compared by their best match, not only as introduced (see "Evidence").
3. **Watchlist override**: an optional `"identical": "hr5578"` on a bill forces the link, with no check.

## Evidence from trial runs (2026-12-19)

Scores of the bill body, fetched from Congress.gov. "Old ratio" is the first version's difflib ratio; "Score" is the 4-word-stretch measure now used.

| Pair | Versions compared | Old ratio | Score |
|---|---|---|---|
| S. 4103 vs H.R. 2709 (CRS: identical) | as introduced vs as introduced | 80% | 82% |
| S. 4103 vs H.R. 2709 | S. 4103 as introduced vs H.R. 2709 as passed by the House | 99.8% | 100% |
| S. 4631 vs H.R. 5578 (CRS: only "Related") | S. 4631 as passed by the Senate vs H.R. 5578 as introduced | 99.8% | 99.8% |
| S. 4631 vs H.R. 5578 | S. 4631 as passed by the Senate vs H.R. 5578 as passed by the House | 93% | 88% |
| S. 2754 vs H.R. 5911 (found by text in the live run) | best over all versions | 100% | 100% |
| H.R. 185 vs S. 5005 (found by text in the live run) | best over all versions | 100% | 98% |

- Comparing only introduced text would have missed a CRS-confirmed pair. The Senate bill was introduced a year after the House bill and copied its amended text. So take the best match across the versions, in both directions.
- Matching whole sentences scored the same pair at 52%, because of markup and layout. Compare words in the body only.
- S. 4631's version list has no "Introduced" entry, so use the earliest version available.
- The stretch length was chosen on these pairs. At 8 words a real twin with a few stray edits scored 95.5%, too close to the line; at 4 words real twins score 97.7% or more and the known near-misses 88% or less.
- 95% is borrowed from BillMap's cut-off for "identical". Only a handful of pairs have been tried, so re-check as more twins appear.
- On the farm bill (about 204,000 words per version, four versions), scoring a pair takes about 1.6 seconds.

## Data and efficiency (constraints)

- Python standard library only, as the updater is today. No new dependencies.
- No bill text is ever written to disk. Text is downloaded into memory, compared, and dropped. Only two small things are stored: pair scores in `data/twins.json`, and a slim `twin` record inside each bill in `data/bills.js`.
- If the twin is also on the watchlist, reuse its already-built record. Otherwise build it with the same function as any bill, then keep only a slim record under the bill's `twin` field (number, chamber, title, stage, cleared/presented/vetoed flags, tips, status, link, and how it was found). No full history for the twin.
- On the page, one function draws a line of stations; the main bill and its twin both use it. The converging tip is drawn by the page, not added to the data.
- A twin lookup that fails keeps the previous twin data, as bills do today.

## Housekeeping and scale (discarding what is stored)

Everything below keeps the stored data and the work per run bounded by the number of *active* bills, so dozens of twin pairs stay cheap.

- **Settled bills freeze.** A bill is settled only when it has become law, by signature or by an overridden veto. A vetoed bill is not settled, because Congress can still override the veto. On the first run where a settled bill's lookup succeeds, its twin record is kept as it is and the bill is marked done in `twins.json`. From then on Donna makes no twin requests for it.
- **Settled bills' scores are deleted.** Each run drops every pair score unless at least one of its two bills is a tracked, unsettled bill. A bill removed from the watchlist drops its pairs and its done mark the same way.
- **A twin that is itself settled** is no longer refreshed; its stored record is kept.
- **Known twins are not searched for again**, only refreshed (the tracked bill's own record, as today). Bills with no twin are searched again every run (one request), since the other chamber can introduce a twin at any time.
- **Scores expire.** A score below 95% is trusted for one day, then re-checked (a bill can gain a new text version). A score of 95% or more is final until pruned.
- **A search the cap cut short is not a result.** It is repeated next run, and a bill that became law is not frozen on the strength of it.
- **A cap on new text comparisons per run** (`MAX_COMPARISONS_PER_RUN = 5`). Extra pairs wait for the next 30-minute run, so a first run with dozens of candidate pairs is spread out and never nears the 10-minute job limit.
- **The twin build skips the summary request.** A twin's summary is never shown, so building one costs two requests (bill, actions), not three.

## Left to the builder

The exact drawing of the converging lines and arrow tip, the open/close animation, narrow-screen layout, and the cache file format.
