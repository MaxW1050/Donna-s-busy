# iPhone app on government sources only: design

## Intent

Ship the iPhone app with nothing that comes from news feeds, so it can be submitted without publisher permissions
(App Review Guideline 5.2.2, and the feeds' own terms). The website keeps working as it does now.

## Goals

- The app shows and ranks only what comes from Congress.gov, the House Clerk and the Senate.
- The app keeps its design, progress lines, companion and superseded bills, search, live House votes and official
  results.
- One repository and one app (decided December 27).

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
| Two apps: a public one, and a private one that keeps the news | Two targets to build and check after every change | Rejected |
| Same files, app hides the news | News still decides which bills load and their order | Rejected |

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

## Getting the repository ready for release (proposed, not yet agreed)

**Before the first submission**, because these are hard to change once people have the app:

- **Data address.** The app has `maxw1050.github.io` and `donna-data.pages.dev` written into it. Use a domain you own,
  so hosting or the account name can change without stranding installed apps.
- **App identifier** (`io.github.maxw1050.DonnasBusy`) and the app's name and icon (the icon is a placeholder).
- **Privacy policy and support pages**, and a check of whether the app needs a privacy manifest (`PrivacyInfo.xcprivacy`).
- **Licence.** There is none. Decide whether others may reuse the code.
- **Your details in history.** Some commits carry a personal email address or your computer's name. Turn on GitHub's
  private email setting and set the same address in git on your Mac. That covers new commits only.
- **Old branches.** About 70. Delete each after checking its pull request merged; most do not show as merged in git.

**Before wide use:**

- The app fetches each data file from both GitHub and Cloudflare. Read one, to halve the traffic. GitHub Pages has a
  soft limit of 100 GB a month.
- Find out when the watcher's GitHub token expires: the Senate reads stop silently then.

**Not proposed:** rewriting git history. It would not remove copies others already have, and it breaks existing
clones and pull request links.

No passwords or keys turned up in a pattern search of the history. That is not a full secret scan.

## Left to the builder

Function names, and how the loader is told which paths to read.
