# Vote watcher

A Cloudflare Durable Object that checks the House floor record and the news, and writes a small live file the page
and app read. Design and plan are kept in Claude Docs, not in this repository. **Not deployed yet.**

```bash
npm test                 # offline, Node only
npx wrangler dev         # run it on your machine
npx wrangler deploy      # starts watching at once (a cron restarts it every minute if it stops)
```

| Part | What it does |
|---|---|
| `src/house.js` | Votes ordered and under way, when a result is due, passage results |
| `src/news.js` | Which headlines count as a report |
| `src/state.js` | Reports, official results, pace, and the live file |
| `src/watcher.js` | The checks themselves, one alarm after another |
| `src/publish.js` | Uploads the live file to Cloudflare Pages |
| `src/auth.js` | Only this repository's GitHub job (on `main`) may send to it |
| `../scripts/poll_wires.py` | AP, Reuters and the Senate, run by `.github/workflows/watcher-read.yml` |

## To switch it on

1. Secret `PAGES_TOKEN` (Cloudflare Pages: Edit), a Pages project, and `CF_ACCOUNT_ID` / `PAGES_PROJECT` in
   `wrangler.jsonc`. Without these the file is served only by the watcher at `/live.json`.
2. Secret `GH_TOKEN`: a fine-grained GitHub token for this repository with Actions: read and write. Without it the
   AP, Reuters and Senate job is never started.
3. Merge to `main` (the job and its sender check only work from `main`).
4. Put the live file's address in `LIVE_URL` in `js/app.js`, and `watcherURL` in the app's `SnapshotLoader`.

## Known limits

- The Senate's feeds show no ordered votes, so a Senate report counts only for a bill with Senate action that day.
- A passage by voice or unanimous consent in the Senate is not in its vote list; a report of it is removed after 3 hours.
- Nothing has been timed on a real vote day.
