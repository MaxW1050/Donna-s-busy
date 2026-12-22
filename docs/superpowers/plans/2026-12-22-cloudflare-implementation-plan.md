# Cloudflare implementation plan

Saved 2026-12-22. This is the to-do list for later sessions.

## What is being built

A vote watcher that shows vote results within minutes. The design was approved on 2026-12-22.

- A watcher on Cloudflare (a Durable Object that sets its own alarm) checks the floor records and news, faster as a
  vote nears its end.
- A result reported by the news shows as "Not yet official", in orange, until the official record confirms or removes
  it.
- Website code and the Python data jobs stay on GitHub. Cloudflare starts the jobs on time and serves the data files.
- The jobs upload the data files to Cloudflare themselves.
- The free plan only.

The full design is `docs/superpowers/specs/2026-12-22-vote-watcher-design.md`. **Its current version is not on
GitHub.** It is an unpushed edit in the "Backend Design with Cloudflare" session. The copy on branch
`claude/eloquent-galileo-u4d331` is older and does not have the move to Cloudflare.

## Done: static-file speed test (2026-12-22)

Bar: a new file visible within 30 seconds, 19 times in 20. **Passed.**

- Phone on cellular, reading every second: 19 of 20 within 30 seconds, slowest 32. Older copies served 48 times.
- Cloud session, reading every second: all 20 first appeared within 10 seconds (typical 5). Older copies came back,
  and only 16 of 20 stayed current within 30 seconds (slowest 42).
- Each upload deployed in 1 to 3 seconds.
- The Durable Object speed test was skipped for now. A faster target (5 seconds, checking every 3) was proposed and
  set aside.

## To do

1. Add the speed test results to the design document, in the "Backend Design with Cloudflare" session.
2. Check that the free plan allows enough deployments on a busy vote day.
3. Check that the House, Senate and news sites answer requests from Cloudflare.
4. Check that the watcher fits the free plan's limits.
5. Time how fast the floor records and news feeds update, and whether news beats the official record.
6. When building, make the page and app ignore any copy older than the one they already have.
7. Start new sessions on the Default environment. Optionally remove the `donna-vote-test` environment and the
   Cloudflare edit access.

Then build in the design's order: vote watcher and live file, Cloudflare timer for the GitHub jobs, data files served
from Cloudflare.

## Setup notes

- The test site is deleted. The Cloudflare account has no workers.dev address yet; opening Workers & Pages in the
  dashboard creates one.
- Creating things through the Cloudflare connector needs edit access for Pages and Workers Scripts.
- Two-factor sign-in is on.
