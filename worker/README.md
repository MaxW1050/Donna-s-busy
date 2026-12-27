# Vote watcher

A Cloudflare Durable Object that checks the House floor record and the news, and writes a small live file the page
and app read. Design and plan are kept in Claude Docs, not in this repository.

It publishes a second file in the same deployment, `live-app.json`, for the iPhone app: the same without news reports,
with `voteOn` and its time resting on the rest alone.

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
| `src/auth.js` | Only this repository's GitHub jobs (on `main`) may send to it |
| `src/names.js` | Asks a Workers AI model what headlines would call a bill (the `AI` binding; free allowance) |
| `../scripts/name_bills.py` | Sends it new bills and checks the answers, run by `.github/workflows/poll-buzz.yml` |
| `src/timer.js` | Starts the other GitHub jobs on time, from the same minute timer (uses `GH_TOKEN`) |
| `../scripts/poll_wires.py` | AP, Reuters and the Senate, run by `.github/workflows/watcher-read.yml` |

## How it is set up (switched on December 23, 2026)

1. Secret `PAGES_TOKEN` (Cloudflare Pages: Edit), the Pages project `donna-live`, and the variables `CF_ACCOUNT_ID` /
   `PAGES_PROJECT`, set on Cloudflare (`keep_vars` stops a deploy removing them). Without these the file is served only
   by the watcher at `/live.json`.
2. Secret `GH_TOKEN`: a fine-grained GitHub token for this repository with Actions: read and write. Without it the
   AP, Reuters and Senate job is never started. It expires: after that the job stops without any sign on the page.
3. The job and its sender check only work from `main`.
4. The page reads `https://donna-live.pages.dev/live.json` (`LIVE_URL` in `js/app.js`), and so does the iPhone app
   (`SnapshotLoader.liveFileURL`, passed in by `AppModel`).

To switch it off, empty `LIVE_URL` and delete the Worker. Removing only the cron trigger does not stop it, because
the watcher sets its own alarm.

## Known limits

- The Senate's feeds show no ordered votes, so a Senate report counts only for a bill with Senate action that day, or for a headline naming a voice vote or unanimous consent while the Senate sits.
- While a bill is on the President's desk the news feeds are read every 15 minutes, to catch a signing or veto. AP and Reuters stay hourly out of session.
- A passage by voice or unanimous consent in the Senate is not in its vote list; it is heard of only if a headline says so, and its report stays until the bill's history shows it.
- How long a news report stays is described under "Live votes" in the main README.
- Nothing has been timed on a real vote day.
