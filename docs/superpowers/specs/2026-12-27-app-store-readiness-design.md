# Get the iPhone app ready for the App Store

## Intent
Submit the app without being rejected for missing paperwork, accessibility gaps or other outlets' content.

## Decided
- **App only.** The website looks and behaves as it does today.
- **One list, no sort menu:** the Senate, House and President groups. In each, the bills furthest along come first.
  Search and the chamber filter are unchanged.
- **Nothing from news outlets:** no headlines, no mention counts, no unofficial vote results from news reports.

## Approaches to the app's order
1. **The groups, reordered in the app (chosen).** No news input, and no change to the website or data jobs.
2. A counts-only file of news mentions. Rejected by the owner: it is still input from outlets.

## The change
- The app no longer downloads or bundles `buzz.json`; unofficial reports are dropped from the watcher's file.
- Remove `NewsView` and the sort menu. `DonnaCore` keeps the headline and sort rules for the website parity tests.
- The data job still uses news mentions to choose up to 20 extra bills for `bills.json`; in the app they can only
  turn up in a search.

## The rest of the App Store work
- **Privacy policy and support:** `privacy.html` and `support.html` on GitHub Pages, linked from "How it works".
  The policy says the app collects nothing, that GitHub and Cloudflare serve the data and may log requests, and how
  long the app keeps its offline copy. Support goes through GitHub issues.
- **Disclaimer:** "Not affiliated with any government agency" in "How it works".
- **Share button** on each card (bill number, title, Congress.gov link), so the app does more than list links.
- **Station labels** never drop below 11 pt; they stop growing while five still fit, and a long press enlarges one.
- **Accessibility pass** on Xcode 27.3: largest text sizes, VoiceOver, 44 pt tap targets, Increase Contrast
  (brighter purple and red on the popup background, a visible unfilled track), the new iOS control styling.
- **App icon:** replace the placeholder (1024 px, no transparency).
- **Docs:** `ios/README.md` says Xcode 16; the minimum for upload is 26.

## Owner's steps (cannot be done from here)
Apple Developer Program ($99 a year); App Store Connect privacy answers, age rating, content rights, EU trader
status; screenshots from the simulator; TestFlight; submit. Check the current screenshot sizes then: Apple has
announced new ones for apps built with the iOS 27.1 SDK or later, from April 2027.

## Task order
1-2. News removed from the app; new list order.
3. Privacy and support pages, disclaimer, links.
4. Share button.
5. Labels, contrast and accessibility pass.
6. Icon, then screenshots and submission.

## Risks that remain
- The website still shows headlines and reads Google News.
- App Review may still find the app too close to a website (guideline 4.2).

## Left to the builder
How a Google News hit is marked, label layout at large sizes, page styling.
