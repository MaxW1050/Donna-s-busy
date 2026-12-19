# Identical bills: parallel progress lines (design)

Status: awaiting approval. Date: 2026-12-19.

## Intent

When the House and Senate each hold a bill with the same text (an "identical bill", informally a "companion"), either one can be the vehicle that reaches the President. A card that shows only its own bar can sit at "Introduced" while its twin has already passed a chamber. Donna should show the two bills racing toward one signature.

## What the reader sees

A card for a bill that has an identical twin gets a button, "View identical bill (H.R. 2709, passed House)". The label names the twin and where it stands, so the news is visible before opening it. Pressing it opens the twin's progress line directly under the bill's own line. The two lines run in parallel, then angle in and meet at a single arrow tip at "President".

```
S. 4103  Senate bill                       [ View identical bill ▾ ]
Save Our Sequoias Act

 ●━━━━●━━━━●━━━━◎╌╌╌╌╌╌╌╌╲
 Intro Cmte Senate House   ╲
                            ▶ ○ President
 ●━━━━●━━━━●━━━━◎╌╌╌╌╌╌╌╌╱
 Intro Cmte House Senate
 H.R. 2709 · House bill
```

The twin's labels follow its own chamber. Pressing the button again closes it. Cards with no twin get no button.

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
   - Compare the body text (inside `<legis-body>`) word by word. A twin if the similarity is 95% or more.
   - The candidate's versions are compared by their best match, not only as introduced (see "Evidence").
3. **Watchlist override**: an optional `"identical": "hr5578"` on a bill forces the link, with no check.

## Evidence from a trial run (2026-12-19)

Word-level similarity of the bill body, fetched from Congress.gov:

| Pair | Versions compared | Similarity |
|---|---|---|
| S. 4103 vs H.R. 2709 (CRS: identical) | as introduced vs as introduced | 80% |
| S. 4103 vs H.R. 2709 | S. 4103 as introduced vs H.R. 2709 as passed by the House | 99.8% |
| S. 4631 vs H.R. 5578 (CRS: only "Related") | S. 4631 as passed by the Senate vs H.R. 5578 as introduced | 99.8% |
| S. 4631 vs H.R. 5578 | S. 4631 as passed by the Senate vs H.R. 5578 as passed by the House | 93% |

- Comparing only introduced text would have missed a CRS-confirmed pair. The Senate bill was introduced a year after the House bill and copied its amended text. So take the best match across the candidate's versions.
- Matching whole sentences (a first try) scored the same pair at 52%, because of markup and layout. Compare words in the body only.
- S. 4631's version list has no "Introduced" entry, so use the earliest version available.
- 95% is borrowed from BillMap's cut-off for "identical". Only two pairs have been tried, so re-check as more twins appear.

## Data and efficiency (constraints)

- Python standard library only, as the updater is today. No new dependencies.
- Decisions are cached in a small file (`data/twins.json`, keyed by the pair), so each pair's text is fetched and compared once. Later runs make no extra calls for known pairs.
- If the twin is also on the watchlist, reuse its already-built record. Otherwise build it with the same function as any bill, then keep only a slim record under the bill's `twin` field (number, chamber, title, stage, cleared/presented/vetoed flags, tips, status, link, and how it was found). No full history for the twin.
- On the page, one function draws a line of stations; the main bill and its twin both use it. The converging tip is drawn by the page, not added to the data.
- A twin lookup that fails keeps the previous twin data, as bills do today.

## Left to the builder

The exact drawing of the converging lines and arrow tip, the open/close animation, narrow-screen layout, and the cache file format.
