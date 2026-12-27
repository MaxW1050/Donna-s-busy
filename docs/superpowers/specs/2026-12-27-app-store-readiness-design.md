# Get the iPhone app ready for the App Store

## Intent
Submit the app without being rejected for missing paperwork, accessibility gaps or other outlets' content.

## Decided
- **App only.** The website looks and behaves as it does today.
- **One list, no sort menu:** bills in the news first (most mentions first, then furthest along), then the 25 most
  recently moved that are not already listed. Search and the chamber filter are unchanged.
- **No headlines in the app:** none shown, downloaded or bundled.
- **Google News feeds do not count** toward the app's ranking.

## Approaches to the app's ranking data
1. **A counts-only file, `data/app_buzz.json` (chosen).** The app never receives headline text, and the Google News
   feeds can be left out of its counts without touching the website. Costs one more generated file.
2. Hide the headlines in the app and keep downloading `buzz.json`. Less work, but headline text still ships in the
   app, and AP and Reuters still count.
3. Stop counting news at all. Safest, but loses the ranking.

## The headline change
- `scripts/poll_buzz.py` also writes `app_buzz.json`: `{"counts": {...}, "checkedAt": "..."}`, counting only hits
  seen in a feed that is not Google News. A story carried by both still counts. Rewritten only when counts change.
- The file joins `DATA_FILES` in `scripts/publish_data.py` and the `git add` in `poll-buzz.yml`, and is committed
  once by hand so publishing never finds it missing.
- The app downloads, caches and bundles `app_buzz.json` in place of `buzz.json`.
- Remove `NewsView`, the sort menu, `BillSort`, headline models and their text in "How it works".
- Unofficial vote results: AP and Reuters are removed from the outlet names; a report naming no other outlet is hidden.
- The app now differs from the website on purpose. Parity tests stop comparing headlines and list order; new tests
  in `RulesTests` cover the app's order. `README.md`, `ios/README.md` and `CLAUDE.md` say so.

## The rest of the App Store work
- **Privacy policy and support:** `privacy.html` and `support.html` on GitHub Pages, linked from "How it works".
  The policy says the app collects nothing, that GitHub and Cloudflare serve the data and may log requests, and how
  long the app keeps its offline copy. Needs a contact email from the owner.
- **Disclaimer:** "Not affiliated with any government agency" in "How it works".
- **Share button** on each card (bill number, title, Congress.gov link), so the app does more than list links.
- **Station labels** never drop below 11 pt; at large text sizes the labels wrap or stack.
- **Accessibility pass** on Xcode 27.3: largest text sizes, VoiceOver, 44 pt tap targets, Increase Contrast
  (brighter purple and red on the popup background, a visible unfilled track), the new iOS control styling.
- **App icon:** replace the placeholder (1024 px, no transparency).
- **Docs:** `ios/README.md` says Xcode 16; the minimum for upload is 26.

## Owner's steps (cannot be done from here)
Apple Developer Program ($99 a year); App Store Connect privacy answers, age rating, content rights, EU trader
status; screenshots from the simulator; TestFlight; submit. Check the current screenshot sizes then: Apple has
announced new ones for apps built with the iOS 27.1 SDK or later, from April 2027.

## Task order
1. Counts-only file (script, tests, workflow, publishing).
2. App reads it; headlines, sort menu and AP/Reuters names removed; new list order.
3. Privacy and support pages, disclaimer, links.
4. Share button.
5. Labels, contrast and accessibility pass.
6. Icon, then screenshots and submission.

## Risks that remain
- Ranking still reads other outlets' feeds, many of which allow personal, non-commercial use only. Apple's
  guideline 5.2.2 covers using third-party content, not just showing it.
- The website still shows headlines and reads Google News.
- App Review may still find the app too close to a website (guideline 4.2).

## Left to the builder
How a Google News hit is marked, label layout at large sizes, page styling.
