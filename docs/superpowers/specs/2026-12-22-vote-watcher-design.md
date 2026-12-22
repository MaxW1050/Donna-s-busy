# Vote watcher: show results within minutes

Date: 2026-12-22. Status: waiting for approval.

## Why

Floor notes should follow a vote closely. The floor job is scheduled every 5 minutes, but recent runs on GitHub
started about 40 to 55 minutes apart, and a page that is already open never reloads the notes.

## Goals

- Check about every minute around a vote, and faster when a result is due.
- Show a result reported by the news before the official record, clearly marked, in the bill's history.
- Replace that disclaimer with the official result as soon as there is one.
- An open page picks up changes without a reload.

Not goals: a live vote tally, paid news wires, any AI calls, another hosting account.

## Approaches

1. **Self-pacing watcher (chosen).** One long GitHub job that sets its own pace. No new account. Its start can
   still be late.
2. **Outside timer service** (for example a Cloudflare Worker). More punctual, but another account to look after.
3. **Keep the schedule, only refresh the page.** Smallest, but notes could still be 40 minutes old.

## Design

### The watcher
- Started by the existing schedule well before a chamber meets. It stays running while a chamber sits, and hands
  over to a fresh run before GitHub's 6-hour job limit. Only one runs at a time.
- Pace:

  | What it sees | Checks |
  |---|---|
  | No chamber sitting | stops |
  | Sitting, no vote expected | every 5 minutes |
  | House roll call ordered and postponed | every 2 minutes |
  | House vote series under way, or Senate sitting with a followed bill up | every minute |
  | A House result is about due | every 20 to 30 seconds |

- "About due" is estimated from the gaps between results in the current series. The floor records show no countdown.
- The existing manners stay: small requests, pauses, stop quietly if a feed refuses, one failing feed never stops
  the others.

### News
- A separate, fast headline check, run by the watcher. The hourly buzz job and its counts, which rank bills, stay as
  they are. The fast check reuses its feed reading and bill matching.
- It runs only while a vote is expected on a followed bill, on a few of the quickest feeds, and speeds up as the
  result nears:

  | Where the vote is | Reads news |
  |---|---|
  | Ordered, not yet under way | every 5 minutes |
  | Under way | every 2 minutes |
  | Result about due, or just in but not yet reported | every 30 to 60 seconds |

- The Senate has no sign that a vote is ending, so its news pace stays at every 1 to 2 minutes.
- A feed that refuses or slows us is dropped back to a slower pace.
- A report counts when the headline names the bill (the buzz job's matching), says it passed or failed in a named
  chamber, and comes from AP or Reuters, or from two different outlets. (My proposal.)
- A counted report also makes the watcher check the official record at once.

### What the reader sees
- History line: "AP reports the House passed this bill. Not yet official."
- When the House floor record or Senate vote list has the result, the line becomes the official one and the
  disclaimer is gone.
- If the official record disagrees, or shows nothing within 3 hours, the news line is removed. (My proposal.)
- News never moves the progress line. An official passage vote does, without waiting for Congress.gov. (My
  proposal.) Only clear passage votes count; procedural votes only add a note.
- The same on the iPhone app: the rule is ported to `Rules.swift` and `golden.json` rebuilt.

### Publishing
- Live results go to their own one-commit branch, like `bill-index`, so `main` and the site are not rebuilt
  every minute.
- The open page and the app re-read them every minute while a chamber is sitting.

## To prove first

- **Delivery speed.** The raw file address used for the other branches lets copies be kept for 5 minutes. Find an
  address that is fresh within about a minute and stays within GitHub's limits. If there is none, say so before
  building the rest.
- **How fast the floor records update.** Time it on a real session day.
- **How soon each feed shows a new story,** and which ones allow frequent reads. AP and Reuters come through Google
  News searches, which may run late.
- **Whether news beats the official record** often enough to be worth showing.

## Left to the builder

File names, the data shape of live results, and the exact headline wording rules, with tests from saved feeds.
