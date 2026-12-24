# Ready lists for each filter: design

## Intent
Each view opens on its own short list that is already downloaded. Search, and "Show more" on a status, reach the rest.

## Behavior
- Media buzz (default): only bills with a headline in the past week, most headlines first.
- Recently moved: the 25 newest that moved past introduction.
- Both progress sorts are removed.
- Status buttons count and list every bill of the Congress. 25 per status are preloaded, newest latest-action
  date first (for a law, the day it became law). "Show 25 more" downloads the full list and cards, once.

## Approaches
- Separate list file per filter: more files to publish and keep in step, for the same bills.
- **Chosen:** one `data/bills.js` holding the union (25 recent, buzz, 25 per status); the page picks from it.

## Data
`home_entries` picks the union. `congress_counts` counts every status. "Voted down" is not in the full list,
so it covers only the preloaded bills.

## Not in this change
Downloading the full list in the iPhone app.
