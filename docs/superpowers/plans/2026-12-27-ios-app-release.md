# iPhone app release plan

Written December 27, 2026. Design: [`../specs/2026-12-27-ios-government-only-app-design.md`](../specs/2026-12-27-ios-government-only-app-design.md).

**Goal:** put the iPhone app in the App Store using government sources only, with the repository still public and
harder to damage. The website keeps working as it does now.

## The phases

| | Phase | What you get at the end | What you do |
|---|---|---|---|
| 0 | Decide | Answers to the questions below | One sitting |
| 1 | Lock the doors | Keys and the `main` branch are protected | Change some settings |
| 2 | Own address | The app's data lives at a domain you own | Buy a domain |
| 3 | News-free data | New files for the app. Website unchanged | Say yes to one merge |
| 4 | The app | An app that reads only those files | Say yes to one merge |
| 5 | Try it on your iPhone | It builds, runs and passes TestFlight (Apple's test install) | Use your Mac and phone |
| 6 | Submit | In the App Store | Apple forms, then press Submit |
| 7 | After launch | A short upkeep list | A few reminders a year |

Do them in this order. Phases 1 to 4 must be done before the first submission. Start the Apple sign-up (Phase 6,
step 1) early, because you wait on Apple for it.

## What you do yourself

No one else can do these, because they need your accounts, your money, your Mac or your yes.

**Phase 1**
- [ ] Turn on two-factor sign-in for GitHub, Cloudflare, your Apple Account and your email. Save the recovery codes.
- [ ] GitHub → repository Settings → Rules → Rulesets: protect `main` against deletion and force-push (rewriting what
      is already there). Do not include `bill-index*` or `bill-cards*`, which are replaced that way on purpose.
- [ ] GitHub → Settings → Advanced Security (or "Code security"): check secret scanning and push protection are on.
- [ ] GitHub → Settings → Actions → General: default workflow permission "read", and allow only actions made by GitHub.
- [ ] GitHub → your account → Settings → Applications and Developer settings: remove apps and tokens you don't use.
- [ ] Note when the two Cloudflare tokens and the watcher's GitHub token expire, and set calendar reminders.
- [ ] GitHub → your account → Settings → Emails: "Keep my email addresses private" and "Block command line pushes
      that expose my email". On your Mac, set git's email to the `noreply` address shown there.
- [ ] Re-enter the secrets in their new places when asked (the builder cannot read them).

**Phase 2**
- [ ] Buy a domain. Buying it through Cloudflare is the simplest, since the rest is there already.

**Phases 3 and 4**
- [ ] Say yes before each merge.

**Phase 5**
- [ ] On your Mac: install Xcode, open the project, run it, and paste any errors back.
- [ ] Choose the app's name and icon.

**Phase 6**
- [ ] Join the Apple Developer Program (99 USD a year).
- [ ] Fill in the App Store forms and submit.

## Questions for you

You have not told me you reviewed the design line by line, so item 1 matters. Items 3 to 8 come from the design's
"Getting the repository ready for release" section, which is marked **proposed**. Apart from item 2, nothing here is agreed until you say.

| # | Question | My recommendation |
|---|---|---|
| 1 | Is the design right? The app would open on "Recently moved", lose the Media buzz sort and headlines, and hear of Senate voice votes, signings and vetoes later. | Yes |
| 2 | How much GitHub separation? (next section) | **Decided:** levels 1 and 2 |
| 3 | Buy a domain, and have the app read only from it? | Yes |
| 4 | App name, icon and Apple identifier (now `io.github.maxw1050.DonnasBusy`). The identifier is fixed once you upload. | Base the identifier on the new domain |
| 5 | Licence: may others reuse the code? | No licence file, which keeps your rights. Add one only if you want reuse |
| 6 | Turn on private email for future commits, and leave old history alone? | Yes |
| 7 | Delete old branches (74 on GitHub today, including the live ones)? You would see the list first. | Yes, only ones whose pull request merged |
| 8 | Privacy and support pages: on the new domain, or on the current website? | The new domain, so the website stays as it is |
| 9 | Offer the app in the European Union? If you count as a "trader" there, Apple shows your address, phone and email on the store page. | Decide before submitting. Leaving the EU out at first is the simplest |
| 10 | Let the app open only secure (`https`) links, so altered data cannot send people somewhere odd? (new idea) | Yes |

Apple also shows your **legal name** as the seller if you join as an individual. Be ready for that.

## GitHub separation: what it could mean

The real risk: anything that can push to this repository (you, a leaked token, an AI coding session) can change the
code, and a changed workflow on any branch can use your keys. "Separation" can limit that without going private.

| Level | What it does | Cost | |
|---|---|---|---|
| 1. Separate the keys | Each key is usable only by jobs running from `main`. Protect `main` from deletion and rewriting. | Small. Website untouched | **Recommended** |
| 2. Separate code from data by who may write | Changes to `main` need a pull request. Only the data jobs, using their own key, push directly. | Small. One new key to look after | **Recommended** |
| 3. Move generated data to its own branch | Data and code never share a branch | Large: website hosting, the watcher, tests and the app all change | Not now |
| 4. Move data or app to another repository | Full split | Every rule fixed twice (the design rejected this) | No |

What level 2 does **not** do: it is not a second reviewer. Anything signed in as you can still open a pull request and
merge it, or change the rule. It stops accidents and simple misuse, and leaves a record. Two-factor sign-in is what
protects the account itself.

**Decided (you, December 2026):** levels 1 and 2. The repository stays public. If deploy keys turn out not to be
available as a bypass (step 1B checks first), stay at level 1 and tell you.

---

## Phase by phase

The rest is the working detail for whoever builds it.

> **For agentic workers:** use superpowers:executing-plans or superpowers:subagent-driven-development, task by task,
> with superpowers:test-driven-development for behaviour changes.

**Stack:** Python 3 standard library, Node (watcher, no packages), SwiftUI, GitHub Actions, Cloudflare Pages and Workers.

**Rules for every task** (from `CLAUDE.md` and the design):
- The website's files and feeds stay as they are.
- Nothing from news feeds reaches the app: not bills picked, not order, not a downloaded file it ignores.
- No new Congress.gov requests. No keys in any file. Tests stay offline.
- Run the Python tests and `git pull --rebase` before each push. Every change reaches `main` by pull request, after a yes.

**Review focus** (most likely to hurt a person; each is tested in the task named):
1. A key moved to its new place but a job cannot see it: data silently stops (1A).
2. The Cloudflare copy stops: the app, now reading only that, shows old data. It must still show the saved copy and
   say the refresh failed (4A).
3. A bill picked only for its news gets into the app through `movedCards`, order or counts (3A).
4. A new install with no connection: the bundled news-free file loads and no headlines appear (4A).
5. A live file with reports reaches the app: it must be `live-app.json`, which has none (3B).

## Phase 1: Lock the doors

Your settings changes are listed above. Then:

### 1A. Move the keys into GitHub environments (level 1)

An "environment" is a locked drawer for keys that only jobs from a chosen branch can open. GitHub offers them on
public repositories on the free plan.

**Files:** all seven in `.github/workflows/` except `watcher-read.yml` (it uses no stored key); `README.md`.

| Environment (branch: `main` only) | Holds | Used by |
|---|---|---|
| `data-jobs` | `CONGRESS_API_KEY` (and in 1B, `DATA_DEPLOY_KEY`) | the five data jobs |
| `publish` | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | the job in `publish-data.yml` |

- [ ] You create both environments and add the keys there, **keeping** the old repository secrets for now.
- [ ] Add `environment: { name: ..., deployment: false }` to each job (`deployment: false` avoids a log entry every
      five minutes). Leave `secrets: inherit` in place.
- [ ] Merge, then run each workflow by hand. Each must be green and publish.
- [ ] Only then delete the repository secrets, run each again, and check the site's "Last update" moves.

**Undo:** add the repository secrets back.

### 1B. Require pull requests, with one key for the data jobs (level 2)

**Files:** `poll-live.yml`, `poll-buzz.yml`, `update-bills.yml`, `CLAUDE.md`. (`update-index.yml` and
`update-cards.yml` only write their own branches.)

- [ ] In the `main` ruleset's bypass list, check that **Deploy keys** can be chosen. If not, stop: stay at level 1.
      (A personal repository reportedly cannot list GitHub Actions itself there, which is why a key is needed.)
- [ ] You create a deploy key with write access (the builder gives the two commands) and store the private half as
      `DATA_DEPLOY_KEY` in `data-jobs`.
- [ ] Give each `actions/checkout` in the three files `ssh-key: ${{ secrets.DATA_DEPLOY_KEY }}`.
- [ ] Merge, run each by hand, check the data commit lands and GitHub Pages rebuilds.
- [ ] Add "Require a pull request before merging" (0 approvals) to the ruleset, bypass list: deploy keys only, not
      "Repository admin". Run the three jobs again. Check a direct push from your own account is refused.

**Undo:** remove the pull-request rule. Data jobs keep working either way.

### 1C. Look for leaks where the earlier check did not

- [ ] Search workflow run logs, issues, and pull request comments for keys. The earlier search covered files on all
      branches only. Anything found gets replaced with a new key, not just deleted.

### 1D. Tidy up (needs your yes to questions 5 and 7)

- [ ] List each old branch with its pull request's state. Delete only merged ones, after you see the list. Keep
      `main`, `bill-index*`, `bill-cards*`, and anything with no merged pull request.

## Phase 2: Own address

An installed app cannot be told a new address without an update, so this comes before the app change.

| Address | Points to | Used by |
|---|---|---|
| `data.<domain>` | Cloudflare Pages project `donna-data` | app |
| `live.<domain>` | Cloudflare Pages project `donna-live` | app |
| `<domain>` or `app.<domain>` | a new small project for privacy and support pages | App Store, app |

- [ ] Add each address in that Pages project's "Custom domains" (adding only a DNS record gives an error).
- [ ] Check `https://data.<domain>/data/bills.json` and `https://live.<domain>/live.json` load.
- [ ] In the Cloudflare dashboard, look at how many Pages deployments are used a month against the free plan's limit
      of 500 builds. I could not confirm whether direct uploads, which this project uses, count.

The website keeps its current address. Do **not** set a custom domain on GitHub Pages: that would move the website.

## Phase 3: News-free data (pull request 1)

First tag current `main` as `ios-with-news`.

### 3A. The app's bill file

**Files:** modify `scripts/update_bills.py`, `scripts/publish_data.py`, `.github/workflows/update-bills.yml`;
create `data/app/bills.json`; test in `tests/`.

**Produces:** `data/app/bills.json`, same shape as `data/bills.json`.
- `bills`: the already-built cards for `home_entries(listed, {}, older)`, in that order.
- `moved`: `moved_groups(all cards, {})`. `movedCards`, `counts`: worked out from the app's own bill list.
- Written when either file's content changed, or when it does not exist.
- `publish_data.DATA_FILES` gains `"app/bills.json"`; the workflow commits it.

- [ ] Write the failing tests:
  - `test_news_only_bill_is_not_in_app_file`: a bill chosen only for headlines, not in a moved group, is in
    `data/bills.json` and nowhere in the app file.
  - `test_news_counts_do_not_change_app_order`: with and without counts, the app's `bills`, `moved` and `movedCards`
    are identical.
  - `test_website_file_unchanged`: same input gives the same website data as before, `generatedAt` aside.
  - `test_app_file_is_published`: `collect()` includes `/data/app/bills.json`.
- [ ] Run `python3 -m unittest discover -s tests` and see them fail.
- [ ] Implement, run again, all pass. Commit.

### 3B. The app's live file

**Files:** modify `worker/src/state.js`, `worker/src/publish.js`, `worker/src/watcher.js`; tests in `worker/test/`.

**Produces:** `liveAppFile(live)`: the same object with `reports: []` and `voteOn: live.votes.length > 0`.
`publish(env, files, fetcher)` takes `{ "/live.json": text, "/live-app.json": text }` in one deployment, because a
deployment replaces every file.

- [ ] Failing tests: `live-app has no reports`, `live-app voteOn is false when only a report is fresh`,
      `live.json is unchanged`, `both files are in one deployment`.
- [ ] `(cd worker && npm test)` fails, implement, passes. Commit.

### 3C. Release it

- [ ] Open the pull request. After your yes, merge into `main`.
- [ ] `npx wrangler deploy` in `worker/` (merging does not do this; it needs your Cloudflare sign-in).
- [ ] Check `https://data.<domain>/data/app/bills.json` and `https://live.<domain>/live-app.json`, and that the
      website still looks and updates as before.

## Phase 4: The app (pull request 2)

### 4A. Read only the new files

**Files:** `ios/DonnaCore/Sources/DonnaCore/SnapshotLoader.swift`, `ios/DonnasBusy/AppModel.swift`,
`ios/DonnasBusy.xcodeproj/project.pbxproj`, `ios/DonnaCore/Tests/DonnaCoreTests/LoaderTests.swift`.

- Base `https://data.<domain>/data/`, bill path `app/bills`, watcher `https://live.<domain>/live-app.json`.
- No second copy: GitHub's address and `mirrorURL` go. No `buzz` anywhere in loading or in the bundle.
- Bundled bills come from `../data/app/bills.json`. The cache folder gets a new name (`SnapshotGov`), so an earlier
  install cannot show saved news.

- [ ] Failing tests: `testRequestsOnlyAppFilesFromOwnDomain` (no URL contains `buzz`, `github.io` or `pages.dev`),
      `testFailedRefreshKeepsSavedCopy`, `testBundledSnapshotHasNoNews`.
- [ ] `cd ios/DonnaCore && swift test` fails, implement, passes, parity tests unchanged. Commit.

### 4B. Screens and words

**Files:** `ios/DonnasBusy/Views/BillListView.swift`, `StepsSheet.swift`, `BillCardView.swift`, delete
`NewsView.swift`; `AppModel.swift`; `CLAUDE.md`, `README.md`, `ios/README.md`.

- Open on Recently moved. Remove the sort pill, the "Media buzz" row in "How it works", the headlines view and the
  empty-list message about the news. `DonnaCore`'s display rules stay.
- "How it works" names the House Clerk and the Senate beside Congress.gov, says the app is not a government app, and
  links the privacy and support pages.
- `CLAUDE.md`: app and website stay in step **except for news**.

- [ ] Use `frontend-design:frontend-design` first, then `design:accessibility-review`.
- [ ] Make the changes. These screens cannot be compiled here; Phase 5 checks them.

### 4C. Store readiness in the code

- [ ] New app icon (the current one is a placeholder; Apple rejects placeholders), name and identifier.
- [ ] Question 10: links open only if they start with `https://`, with a test.
- [ ] Privacy manifest: the app's code uses none of the five kinds of Apple functions that need a stated reason
      (saved settings, file times, time since restart, disk space, keyboard list) and collects no data. I found no
      rule that requires the file in that case. Adding one that declares nothing collected is cheap; do it, then read
      Xcode's privacy report when you archive.
- [ ] Write the privacy page (what the app collects: nothing; the hosting companies see ordinary web requests) and the
      support page (a real way to contact you). Put them where question 8 says.
- [ ] Read Congress.gov's terms for its API and add any credit they ask for (not checked yet).
- [ ] Open the pull request. After your yes, merge into `main`.

## Phase 5: On your Mac and iPhone

- [ ] Run in the simulator, then on your iPhone. Send back any build errors; fix until clean.
- [ ] Walk the "Check on the first run" list in `ios/README.md`.
- [ ] Also check: no headlines or "news reports" wording anywhere; airplane mode on first launch; large text and
      Reduce Motion; search; a companion bill; both Congresses after January 3, 2027.
- [ ] Run `code-review` on the app, fix what matters.
- [ ] Upload a build and install it through TestFlight.

## Phase 6: Submit

1. [ ] Join the Apple Developer Program: 99 USD a year, two-factor sign-in required, your legal name shown as seller.
2. [ ] Keep Apple's signing files and keys on your Mac and in Apple's portal. Never commit them. Add `*.p8`, `*.p12`,
       `*.cer` and `*.mobileprovision` to `.gitignore` (builder).
3. [ ] Build with Xcode 26 or later (required now). Third-party sites say Xcode 27 is required from April 2027.
4. [ ] In App Store Connect: name, description, screenshots, **privacy policy link** (required for every app),
       **support link** (required), privacy answers ("data not collected"), age rating questions, EU trader status
       (question 9).
5. [ ] In the note to Apple's reviewer: the app shows public records from Congress.gov, the House Clerk and the Senate,
       uses no news feeds, has no sign-in, and is not affiliated with the government.
6. [ ] Submit. If Apple rejects it, paste the message back.

## Phase 7: After launch

- When the watcher's GitHub token or a Cloudflare token expires, replace it. The first one fails silently.
- Keep the domain renewing automatically. If it lapses, every installed app stops updating.
- Each new Congress: add the party line to `CONTROL` in `js/app.js` and `Control.byCongress` in `Stage.swift`, then
  ship an app update.
- Each spring: check Apple's minimum Xcode version before the next update.

## What I checked, and what I did not

**Read on December 27, 2026:**
[App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) (contact, placeholders, minimum
usefulness, privacy policy, third-party content; partly as a summary),
[upcoming requirements](https://developer.apple.com/news/upcoming-requirements/),
[enrolling](https://developer.apple.com/programs/enroll/),
[support link](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information),
[privacy link](https://developer.apple.com/help/app-store-connect/reference/app-information/app-privacy) (summary),
[EU trader rules](https://developer.apple.com/help/app-store-connect/manage-compliance-information/manage-european-union-digital-services-act-trader-requirements),
[functions that need a reason](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api),
[Cloudflare custom domains](https://developers.cloudflare.com/pages/configuration/custom-domains/),
[Cloudflare limits](https://developers.cloudflare.com/pages/platform/limits/),
[Cloudflare token permissions](https://developers.cloudflare.com/fundamentals/api/reference/permissions/) (the Pages
permission appears to cover every project in the account).

**GitHub, from search excerpts of its docs, not full pages:**
[environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments),
[`deployment: false`](https://docs.github.com/actions/reference/workflow-syntax-for-github-actions),
[rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository),
[private email](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/blocking-command-line-pushes-that-expose-your-personal-email-address).

**Not confirmed:**
- That deploy keys can be chosen as a bypass on your repository (1B checks this first).
- Your repository's current settings for Actions, secrets, scanning and Pages. This session could not read them; it
  did see that `main` has no rulesets.
- The exact menu names on GitHub, which change.
- Screenshot sizes and Apple's encryption question at upload.
- How long Apple takes, and domain prices.
- The April 2027 Xcode requirement is not on Apple's requirements page as I read it.
