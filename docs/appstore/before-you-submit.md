# Before you submit

What is left that code in this repository cannot do. Checked against Apple's App Review Guidelines (last updated
October 16, 2026) on December 27, 2026.

## Blockers

- [ ] **Domain.** Buy one, point it at the data, and change the addresses in
      `ios/DonnaCore/Sources/DonnaCore/AppAddresses.swift` (and the test that lists them) before the first upload.
- [ ] **Privacy and support pages** (guidelines 5.1.1(i) and 1.5). Publish them and set `privacyPage` and
      `supportPage` in the same file. Until then the app has no privacy link, which Apple requires inside the app.
- [ ] **Icon** (2.1: no placeholders). Pick one in `icon-options/` and copy it over
      `ios/DonnasBusy/Assets.xcassets/AppIcon.appiconset/AppIcon.png`.
- [ ] **Bundle identifier.** `ios/DonnasBusy.xcodeproj` still has the old one. It cannot change after the first upload.
- [ ] **A Mac.** The SwiftUI screens have never been compiled. Build with Xcode 26 or later (required for uploads; Apple
      says iOS 27 SDK from April 2027) and fix what it reports.
- [ ] **On a real iPhone** (2.1): run it, airplane mode on first launch, large text, VoiceOver, Reduce Motion. Look
      for the privacy manifest in Xcode's privacy report when you archive.
- [ ] **iPad** (2.4.1): reviewers may run the iPhone app on an iPad. Try it in the iPad simulator.
- [ ] **Apple Developer Program**, 99 USD a year. Your legal name shows as the seller.

## Then, in App Store Connect

- [ ] Listing text (`app-store-description.md`), screenshots, reviewer note (`review-note.md`).
- [ ] Privacy label, age rating, content rights, EU trader status (`privacy-label-and-age-rating.md`).

## Risks to know

- **Minimum functionality** (4.2): the app is native and works offline, but it is a read-only list of public records.
  The reviewer note says what it does beyond a website.
- **App name:** check "Donna's busy" is free in App Store Connect (30 characters at most).
- **iPhone Duo:** from April 2027 Apple will ask for extra screenshots from apps built with the iOS 27.1 SDK.
