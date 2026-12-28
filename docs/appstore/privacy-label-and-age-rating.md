# Draft: privacy label and age rating answers

You answer these yourself in App Store Connect. These are suggestions from reading the app's code and Apple's
definitions on December 27, 2026.

## App privacy

**Data collection: "No, we do not collect data from this app."** The label then reads "Data Not Collected".

Why: Apple counts data as collected when it is sent off the phone and can be read for longer than it takes to answer
the request. The app sends nothing about you; it only downloads files. Change this answer if you add analytics, crash
reporting or a sign-up, or turn on request logging that you keep.

No tracking. The app's `PrivacyInfo.xcprivacy` says the same.

## Age rating

| Question | Suggested answer |
|---|---|
| Parental controls, age assurance | No |
| Unrestricted web access (links open in Safari; there is no browser inside the app) | No |
| User-generated content, social media, messaging, shared location, advertising | No |
| Profanity, horror | None |
| Alcohol, tobacco or drug use or references | None. **Your call:** some bills are about drug policy. "Infrequent" raises the rating to 13+ |
| Dating, medical or treatment information, health or wellness | None |
| Mature or suggestive themes (bills cover war, crime, abuse and abortion) | Infrequent |
| Sexual content, graphic sexual content | None |
| Cartoon, realistic or graphic violence | None |
| Guns or other weapons (bills mention firearms) | Infrequent |
| Gambling, simulated gambling, contests, loot boxes | None / No |
| Kids category, rating override | Not applicable |

With these answers Apple's table gives **9+**.

## Other forms

- **Content rights:** yes, the app shows third-party content and you may use it: public U.S. government records. The
  Figtree font is under the SIL Open Font License, which ships inside the app.
- **Export compliance:** answered in the app (`ITSAppUsesNonExemptEncryption` is false: only the https built into iOS).
- **EU trader status:** App Store Connect asks every developer to declare it, even one who does not sell in the EU.
  A trader is someone acting for a trade, business, craft or profession. **Your call:** if you are not one, choose
  "This is not a trader account": you give no contact details, the app can still be sold in the EU, and EU users are
  told that consumer protection law does not apply. A trader's address (or P.O. box), phone and email show on the app's
  EU store pages.
