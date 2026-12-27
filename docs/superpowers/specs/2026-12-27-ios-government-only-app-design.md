# iPhone app on government sources only: design

## Intent

Ship the iPhone app with nothing that comes from news feeds, so it can be submitted without publisher permissions
(App Review Guideline 5.2.2, and the feeds' own terms). The website keeps working as it does now.

## Goals

- The app shows and ranks only what comes from Congress.gov, the House Clerk and the Senate.
- The app keeps its design, progress lines, companion and superseded bills, search, live House votes and official
  results.
- One repository and one app.

## Non-goals

- Changing anything the website shows, or which feeds it reads. The legal review's advice to drop the two Google News
  feeds is a separate decision.
- GDELT. It can come later as a ranking file for the app, once a test shows it matches bills well.
- Asking outlets for permission.

## Anti-goals

- News reaching the app unseen, through which bills are picked, their order, or a downloaded file the app ignores.
- A second copy of the display rules.

## Approaches

| Approach | Trade-off | |
|---|---|---|
| Same repository; the app gets its own news-free files | Two extra outputs to keep working | **Chosen** |
| Long-lived app branch | Data is committed to `main` all day, so the branch needs constant merging | Rejected |
| Separate repository | Every rule fix twice, and a second set of data jobs or a dependency on this one | Rejected |
| Same files, app hides the news | News still decides which bills load and their order | Rejected |

## Alternative: keep both app versions (not yet decided)

The same data work (sections 1 and 2 below), with two targets in the one Xcode project:

| | Public app (App Store) | Private app (your own phone) |
|---|---|---|
| Reads | `app/bills.json`, `live-app.json` | today's files, including `buzz.json` |
| Opens on | Recently moved | Media buzz |
| Headlines and news result lines | none | as today |
| News code and files | not compiled in or bundled | included |

- A second target, not only a build setting, because each target carries its own bundled files. It also gets its own
  app identifier and name, so both can be installed at once.
- One setting, `NEWS`, set on the private target only, picks the files and shows the sort pill and `NewsView`.
- The display rules and nearly all the views are shared.
- Cost: two targets to build and check after every app change, and two sets of loader paths to test.
- The private app still rests on the news feeds, so their terms still apply to that data. It only keeps them out of
  what Apple reviews.
- With a free Apple ID, an app installed on your own phone expires after a few days and has to be installed again
  (not checked here).

The sections below describe the single app.

## What news touches today

| In the app | Comes from |
|---|---|
| Media buzz sort, headlines on cards | `buzz.json` |
| Early vote, signing and veto lines, "per news reports" | `reports` in the watcher's `live.json` |
| Up to 20 extra bills | `home_entries` in `scripts/update_bills.py` |
| Order inside Recently moved | `moved_order` in `scripts/update_bills.py` |

## Design

### 1. App bill file: `data/app/bills.json`

`scripts/update_bills.py` writes it in the same run as `data/bills.json`, in the same shape.

- **Bills:** the ones `home_entries` picks with no news counts, taken from those already built. They are a subset of
  the website's, so there are no extra Congress.gov requests.
- **Recently moved:** `moved_groups` with no counts, so bills order by how far they have got, then type and number.
- **`movedCards`, `counts`:** worked out from the app's own bill list.
- It is written when either output changed, or when it does not exist yet.
- `update-bills.yml` commits it, and `scripts/publish_data.py` copies it to `donna-data`.

### 2. App live file: `live-app.json`

The watcher publishes it in the same deployment as `live.json` (one deployment replaces every file). It is the same
content with `reports` empty, and `voteOn` true only when `votes` is not empty. Official votes, results and floor notes
do not depend on headlines. `worker/` needs `npx wrangler deploy` after merging.

`data/live.json` already comes only from government feeds, so the app keeps reading it.

### 3. The app

- Reads `app/bills.json`, `live.json`, `names.json` and `common_names.json`, and `live-app.json` from the watcher.
- Never downloads or bundles `buzz.json`. The bundled bills file becomes `data/app/bills.json`.
- Opens on Recently moved. The sort pill goes, since one choice is left. So do the Media buzz row in "How it works",
  `NewsView` and the empty-list message about the news.
- "How it works" names the House Clerk and the Senate beside Congress.gov.
- Uses a new cache folder, so an earlier install cannot show saved news.

The display rules in `DonnaCore` stay. With no `buzz` and no `reports` they draw no headlines and no news lines, so the
parity checks against the web page still hold. `names.json` stays: it is made from bill titles and summaries, not from
headlines.

### 4. What the app gives up

- Early word of results, above all Senate voice and unanimous consent votes, which the Senate's vote list never shows.
  Those lines move when Congress.gov records them.
- Early word of a signing or veto.
- The news ranking, and the extra bills it brought into the app's search.

## Testing

- Python: a bill picked only for its news is absent from the app file; counts do not change the app's order; the
  website's file is the same as before for the same input; the app file is published.
- Worker: `live-app.json` has no reports, `live.json` is unchanged, and both are in one deployment.
- Swift: the loader asks for the new files and never for `buzz`; parity tests pass unchanged.
- The app's views cannot be compiled here. Build and look at it in Xcode on a Mac.

## Rollout

1. Tag the current `main` as `ios-with-news`.
2. Pull request 1: the bill file and the live file, with a first `data/app/bills.json`. Merge, deploy the watcher,
   check both files are served.
3. Pull request 2: the app. In the same change, update `CLAUDE.md` (the app and website stay in step **except for
   news**), `README.md` and `ios/README.md`.

## Left to the builder

Function names, and how the loader is told which paths to read.
