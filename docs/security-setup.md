# Security setup

What you do in GitHub and your accounts to protect the keys and the `main` branch. The code is ready for it: the
data jobs run the same before, during and after these steps, as long as you keep the order.

**Rules of thumb**

- Do the steps in order. Each has a check and an undo. Do not start the next one until the check passes.
- Menu names on GitHub change now and then. If one is not where this says, search the Settings page for the word.
- Never paste a key into a file in this repository, an issue, a pull request or a chat.
- To **run a job by hand**: repository → **Actions** → pick the workflow → **Run workflow** → branch `main`.

**What this protects, and what it does not.** It stops code on other branches from using your keys, and stops
accidents on `main`. It is not a second reviewer: anyone signed in as you can still merge a pull request or change
these settings, and code merged into `main` can use the keys. Two-factor sign-in is what protects you there.

## 1. Protect your accounts (any time; no effect on the jobs)

1. **Two-factor sign-in** for GitHub (Settings → Password and authentication), Cloudflare, your Apple Account and
   your email. A passkey or authenticator app is better than text messages. Save the recovery codes somewhere that
   is not this computer.
   - Check: sign out and back in; you are asked for the second step.
   - Undo: the same page turns it off (not advised).
2. **Private commit email.** GitHub → your picture → Settings → **Emails**: tick **Keep my email addresses private**
   and **Block command line pushes that expose my email**. Then on each computer you commit from, set git to the
   `users.noreply.github.com` address shown on that page: `git config --global user.email "ADDRESS"`.
   - Check: `git config user.email` shows the noreply address. Old commits keep the old one.
   - Undo: untick both, and set git's email back.
3. **Tokens with an expiry.** GitHub → Settings → **Developer settings** → Personal access tokens. Delete what you do
   not use, including any "classic" tokens. The watcher's `GH_TOKEN` should be a fine-grained token for this
   repository only, with **Actions: read and write** and an expiry date. Under **Applications**, remove apps you do
   not use. In Cloudflare, check the two API tokens (the one GitHub uses and the watcher's `PAGES_TOKEN`) have only
   **Cloudflare Pages: Edit**, and give them an end date if your dashboard offers one. Put each expiry date in your
   calendar: an expired watcher token stops the AP, Reuters and Senate reads without any sign on the page.
   - Check: each token list shows an expiry, and after any replacement the job that uses it still works.
   - Undo: create a new token and save it where the old one was. A deleted token cannot be brought back.
4. **Secret scanning and push protection** (GitHub → repository Settings → **Advanced Security**). Both were already
   on when this was written (December 27, 2026). Leave them on.
   - Check: both show as enabled.

## 2. Merge the pull request with these workflow changes

Nothing needs to be set up first. An environment that does not exist yet is created, empty, by the first job that
names it; the keys you have today keep working; and the deploy key line does nothing while its secret is empty.

- Check: run each of the five data jobs, **Copy the data files to Cloudflare** and **Vote watcher's reads** by hand.
  All should be green, and the publish log should say `Published the data files to Cloudflare.`
- Known before this change: **Full cards for search** was failing on December 27, 2026 ("Every bill failed to
  update"). That is a data bug, not a key problem. For that job, check only that the log does not say
  `CONGRESS_API_KEY is not set`.
- Undo: revert the pull request. After step 4 or 8 this alone would stop the jobs: the reverted workflows read only
  repository secrets and push with the job's own token. First disable step 8's ruleset, then add the repository
  secrets back (step 4's undo).

## 3. Put the keys in environments

An environment is a locked drawer for keys that only jobs from chosen branches can open.

1. Repository Settings → **Environments**. If `data-jobs` is already listed, click it. Otherwise **New environment**,
   name `data-jobs`.
2. Under **Deployment branches and tags** choose **Selected branches and tags** → **Add deployment branch or tag
   rule** → Branch → `main`. Do this at once: "Selected branches" with no rule blocks every job.
3. Untick **Allow administrators to bypass configured protection rules**, and save. Do **not** add required reviewers
   or a wait timer: the jobs would stop and wait for you.
4. **Add environment secret**: `CONGRESS_API_KEY`.
5. Do the same for a second environment, `publish`, with secrets `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`.

GitHub never shows a saved secret, so you need the values again. The Congress.gov key was emailed to you (or get a
new one at <https://api.congress.gov/sign-up/>). For Cloudflare, create a new token if you do not have the old one;
the account ID is shown in the Cloudflare dashboard. Keep the old repository secrets for now.

- Check: each environment shows its secrets and the `main` rule. Run every job by hand again: all green.
- Undo: set **Deployment branches** back to **No restriction**, or delete the environment secret (the repository
  secret is used again).

## 4. Delete the repository secrets

This is the step that closes the gap: until now a changed workflow on any branch could still read them.

Repository Settings → **Secrets and variables** → **Actions** → **Repository secrets** → delete `CONGRESS_API_KEY`,
`CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`.

- Check, straight away: run **Recently moved bills**, **All bills download** and **Copy the data files to
  Cloudflare**. All green; no log says `CONGRESS_API_KEY is not set`; no run shows the yellow warning
  `No Cloudflare key: nothing published.` (the run stays green even then, so look). Later that day, check that
  "Last update" on the site still moves.
- Also open the publish step inside a data job's run (run **All bills download**, which always publishes) and check
  it says `Published the data files to Cloudflare.`
- Undo: add the repository secrets back.

## 5. Tighten what Actions may do

Repository Settings → **Actions** → **General**.

1. **Actions permissions:** choose **Allow MaxW1050, and select non-MaxW1050, actions and reusable workflows** and
   tick **Allow actions created by GitHub**. Do **not** choose "Allow MaxW1050 actions and reusable workflows" on its
   own: that blocks `actions/checkout` and every job stops. Do not tick "Require actions to be pinned to a
   full-length commit SHA" yet (see step 9).
2. **Workflow permissions:** choose read access only, and leave "Allow GitHub Actions to create and approve pull
   requests" unticked. The workflows ask for the extra access they need themselves.

- Check: run a data job by hand: green. After its next data commit, a **pages build and deployment** run appears
  under Actions and the site updates.
- Undo: set **Allow all actions** again.

## 6. Protect `main` from deletion and force-push

Repository Settings → **Rules** → **Rulesets** → **New ruleset** → **New branch ruleset**.

- Name: `Keep main's history`. Enforcement status: **Active**. Bypass list: **empty**.
- Target branches → **Add a target** → **Include default branch**. Add nothing else: `bill-index*` and `bill-cards*`
  are replaced by force-push on purpose.
- Rules: tick **Restrict deletions** and **Block force pushes**. Nothing else in this ruleset.

- Check: the ruleset is listed as Active. Run a data job: its commit still lands.
- Undo: set the ruleset's enforcement status to **Disabled**.

## 7. Give the data jobs their own key

Do step 3 first, so only jobs on `main` can read this key.

1. On your Mac, outside any repository folder:

   ```bash
   ssh-keygen -t ed25519 -N "" -C "data jobs" -f ~/donna_deploy_key
   ```

2. **Public half first.** Repository Settings → **Deploy keys** → **Add deploy key**. Title `data jobs`, paste the
   contents of `~/donna_deploy_key.pub`, tick **Allow write access**.
3. **Then the private half**, as a secret in the `data-jobs` environment only (never a repository secret):

   ```bash
   gh secret set DATA_DEPLOY_KEY --env data-jobs --repo MaxW1050/Donna-s-busy < ~/donna_deploy_key
   ```

   Without `gh`: **Add environment secret**, and paste the whole file, the `BEGIN` and `END` lines included.
4. Delete both files: `rm ~/donna_deploy_key ~/donna_deploy_key.pub`.

This key can write to the whole repository, the workflow files included, and after step 8 it can change `main`
without a pull request. That is why it lives only in `data-jobs`. It never expires: replace it once a year, or at once
if you think it leaked.

- Check: run **Floor activity**, **Recently moved bills** and **News buzz** by hand. All green, and each
  **Run actions/checkout** step now mentions `GIT_SSH_COMMAND`. Wait for a data commit on `main`, then check a
  **pages build and deployment** run follows it and the site updates. A run with nothing new commits nothing, so
  this can take until the next change.
- If checkout fails: the key or the secret is wrong. Delete the `DATA_DEPLOY_KEY` secret; the jobs go back to how
  they pushed before.
- Undo: delete the `DATA_DEPLOY_KEY` secret, then the deploy key. (After step 8, undo step 8 first.)

## 8. Require a pull request for `main`

Only after step 7's check passed. Make a **second** ruleset, separate from step 6's, so the data key can skip the
pull request but still cannot delete or force-push `main`.

- **New branch ruleset**, name `Pull requests for main`, enforcement **Active**, target **Include default branch**.
- Bypass list → **Add bypass** → **Deploy keys**, mode **Always allow**. Add nothing else, not even "Repository
  admin". **If "Deploy keys" is not offered, stop and do not save this ruleset.** GitHub's API lists it for
  rulesets, but I could not confirm that its web page offers it for a repository like this one. In that case also
  remove the key again (step 7's undo): a write key nothing needs is only a risk.
- Rules: tick **Require a pull request before merging**, required approvals **0** (you cannot approve your own).
  Untick **Restrict deletions** and **Block force pushes** here; step 6 covers them.

- Check, the jobs: run the three jobs from step 7, and confirm new data commits keep appearing on `main`. A job that
  says `Could not push after 3 tries` means the bypass is not working: set this ruleset to **Disabled**.
- Check, yourself: on github.com open `README.md`, click the pencil, change nothing important and click **Commit
  changes**. It should only offer a new branch and a pull request, not a direct commit to `main`. Then cancel.
- Undo: set this ruleset to **Disabled**. The data jobs keep working either way. If you ever remove the deploy key,
  disable this ruleset **first**.

## 9. Later (code changes, not settings)

- Pin `actions/checkout` to a full commit SHA instead of `@v5` in the workflows, and let Dependabot propose updates.
  Only then consider the "require full-length commit SHA" setting.
- Once step 8 has worked for a while, lower `contents: write` to `contents: read` in `poll-live.yml`,
  `poll-buzz.yml` and `update-bills.yml`: they then push only with the deploy key, and the step 7 undo stops working.

## Old branches (listed December 27, 2026; nothing was deleted)

76 branches when listed; more have been added and some have new commits since, so **check each branch again before
deleting it**. `main`, `bill-index` and `bill-cards` are in use: keep them.

**Merged pull request, and nothing newer on the branch (42).** Safe to delete once you have looked.

| Branch | Pull requests |
|---|---|
| `claude/add-headlines-and-more-button-to-cards` | #53 |
| `claude/app-congress-totals` | #43 |
| `claude/ask-before-merging` | #45 |
| `claude/blissful-ptolemy-d71emi` | #33, #34, #35 |
| `claude/bump-checkout-action` | #21 |
| `claude/buzz-at-scale` | #20 |
| `claude/buzz-retry-efficiency` | #17 |
| `claude/concurrent-resolution-wording` | #48 |
| `claude/count-overridden-vetoes` | #47 |
| `claude/document-five-fixes-in-readme` | #54 |
| `claude/drop-intro-and-move-app-filters-below-counts` | #59 |
| `claude/eager-cerf-zzs1kl` | #39, #40 |
| `claude/feeds-and-aliases` | #26 |
| `claude/fix-ios-sort-option-tests` | #44 |
| `claude/fix-presented-station-tips` | #22 |
| `claude/fix-xcode-project-duplicate-ids` | #57 |
| `claude/gifted-rubin-bbk2w0` | #29, #30 |
| `claude/halo-pulse` | #18 |
| `claude/history-two-news-outlets` | #55 |
| `claude/identical-bills-twin-lines` | #27, #28 |
| `claude/loving-bohr-qblaw7` | #1, #4, #5, #6 |
| `claude/magical-davinci-3wvmnu` | #8, #9, #10, #11, #12 |
| `claude/match-headlines-to-the-right-bill` | #49 |
| `claude/nice-tesla-pcgiwi` | #13, #14, #15, #16 |
| `claude/popup-signed-per-news-reports` | #58 |
| `claude/purple-news-heading-and-tighter-cards` | #61 |
| `claude/recently-moved-by-last-active-day` | #62 |
| `claude/reclaim-space-at-top-of-app` | #60 |
| `claude/redesign-179756503015928` | #2 |
| `claude/report-tally-and-voice-vote` | #56 |
| `claude/running-total-counts` | #42 |
| `claude/search-bills-by-common-names` | #51 |
| `claude/second-station-own-actions-only` | #23 |
| `claude/show-signed-not-yet-official-popup` | #50 |
| `claude/show-stalled-and-defeated-bills` | #52 |
| `claude/sort-label-recent` | #25 |
| `claude/sort-menu-purple-outline` | #46 |
| `claude/sponsors-179756752813732` | #3 |
| `claude/weekend-live-polling` | #24 |
| `claude/wizardly-ptolemy-1z7187` | #7 |
| `ios-app` | #31 |
| `ready-lists-for-filters` | #41 |

**Merged pull request, but the branch has newer commits that are not on `main` (2).** Keep until you have checked them.

| Branch | Pull requests | Commits not on `main` |
|---|---|---|
| `claude/awesome-goldberg-qw05zk` | #36, #37, #38 | 13 |
| `claude/zealous-carson-tqplgn` | #19 | 1 |

**No pull request, with commits that are not on `main` (11).** Keep. Some may be work in progress.

| Branch | Commits not on `main` |
|---|---|
| `claude/app-store-readiness-plan` | 1 |
| `claude/chain-pollers` | 1 |
| `claude/ecstatic-goldberg-qpt8t5` | 1 |
| `claude/eloquent-galileo-u4d331` | 2 |
| `claude/ios-app-release-plan` | 3 |
| `claude/ios-government-only-app-design` | 2 |
| `claude/pensive-heisenberg-wf1u88` | 2 |
| `claude/sleepy-bell-9oeasa` | 19 |
| `claude/stage-heading-1797569285` | 1 |
| `claude/vibrant-knuth-doaf8d` | 2 |
| `claude/vote-watcher` | 1 |

**No pull request, and nothing that `main` lacks (18).** The plan says to delete only merged pull requests, so these stay unless you decide otherwise.

`claude/adoring-johnson-d6n99f`, `claude/affectionate-brahmagupta-c3t83r`, `claude/claim-signature-only-when-recorded`, `claude/confident-ride-l8q6eq`, `claude/count-all-laws-desk-and-vetoes`, `claude/descriptive-names-rule`, `claude/history-arrow-follows-line-color`, `claude/keep-every-bill-across-congresses`, `claude/open-sorted-by-media-buzz`, `claude/party-colors-for-each-congress`, `claude/quirky-newton-qweftt`, `claude/replace-early-draft-descriptions`, `claude/reported-signings-in-history`, `claude/signing-deadline-and-pocket-veto`, `claude/start-line-animation-when-line-shows`, `claude/tap-counts-to-filter-bills`, `claude/vote-watcher-build`, `claude/white-history-and-colored-companion-arrow`
