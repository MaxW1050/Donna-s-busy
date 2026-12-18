/*
 * Bill data for the Federal bill tracker.
 *
 * To add a bill: copy one object in BILLS, change its fields, and save.
 * To update a bill: change `stage`, `updated`, `next`, the matching `tips` entry,
 * and add an item to the end of `events`. Then bump AS_OF.
 *
 * stage is one of: "introduced", "committee", "first", "second", "cleared", "law"
 * origin is "house" or "senate" (where the bill started)
 * status (optional) replaces "Updated <date>" with a short bold note
 */
window.AS_OF = "2026-12-17";
window.SOURCES_NOTE = "Status taken from Senate.gov floor records, the White House and wire reports.";

window.BILLS = [
  {
    id: "hr2347",
    number: "H.R. 2347",
    origin: "house",
    title: "Bipartisan American Affordability and Jobs Act of 2026",
    summary: "Overhauls federal permitting by streamlining requirements under the National Environmental Policy Act, the Clean Water Act, the Endangered Species Act and related laws.",
    stage: "law",
    updated: "2026-12-03",
    next: "",
    tips: {
      introduced: "Rep. Lloyd Smucker (R-PA), Mar 25, 2025. Senate later swapped in the permitting text.",
      committee: "Ways and Means, 41-0, Mar 25, 2026.",
      first: "House voice vote, Apr 27, 2026.",
      second: "Senate 62-33, Nov 19, 2026.",
      cleared: "House accepted Senate version 249-176, Dec 1.",
      law: "Signed Dec 3, 2026."
    },
    congressUrl: "https://www.congress.gov/bill/119th-congress/house-bill/2347",
    events: [
      { date: "2026-12-03", text: "President signed the bill into law.",
        source: { label: "White House notice", url: "https://www.whitehouse.gov/briefings-statements/2026/12/congressional-bill-h-r-2347-signed-into-law/" } }
    ]
  },
  {
    id: "s4631",
    number: "S. 4631",
    origin: "senate",
    title: "Expanding Whistleblower Protections for Contractors Act of 2026",
    summary: "Protects whistleblowers, including federal contractors, from retaliation when a federal employee orders a reprisal. Sponsored by Sen. Gary Peters with Sen. Chuck Grassley.",
    stage: "cleared",
    updated: "2026-12-15",
    next: "Next step is presentment to the President for signature.",
    tips: {
      introduced: "Sen. Gary Peters (D-MI) with Sen. Chuck Grassley (R-IA), May 21, 2026.",
      committee: "Skipped. No committee vote.",
      first: "Senate, unanimous consent, May 21.",
      second: "House voice vote, Dec 2.",
      cleared: "Senate accepted House changes, Dec 15.",
      law: "Awaiting signature."
    },
    congressUrl: "https://www.congress.gov/bill/119th-congress/senate-bill/4631",
    events: [
      { date: "2026-05-21", text: "Introduced and passed by the Senate the same day.",
        source: { label: "GovInfo text", url: "https://www.govinfo.gov/app/details/BILLS-119s4631cps" } },
      { date: "2026-07-20", text: "House passed the companion bill, H.R. 5578, by a unanimous vote.",
        source: { label: "Congressional Record", url: "https://www.govinfo.gov/link/crec/172/h/4664" } },
      { date: "2026-12-02", text: "House passed an amended version by voice vote and sent it back to the Senate.",
        source: { label: "Bloomberg Government", url: "https://news.bgov.com/us-law-week/house-passes-new-whistleblower-protections-for-contractors" } },
      { date: "2026-12-15", text: "Senate agreed to the House amendment by unanimous consent, clearing the bill for the President.",
        source: { label: "Senate floor record", url: "https://www.senate.gov/legislative/LIS/floor_activity/12_15_2026_Senate_Floor.htm" } }
    ]
  },
  {
    id: "hr11270",
    number: "H.R. 11270",
    origin: "house",
    title: "Farm, Food, and National Security Act of 2026",
    summary: "A five-year farm bill funding USDA programs through fiscal 2031. The compromise text delays state cost-sharing for SNAP by two years and makes year-round E15 permanent.",
    stage: "first",
    status: "Senate floor action underway, final vote pending",
    updated: "2026-12-15",
    next: "Next is a Senate final passage vote. Majority Leader Thune has said he wants it on the President's desk before the Senate leaves for Christmas.",
    tips: {
      introduced: "Rep. Glenn Thompson (R-PA) and Rep. Angie Craig (D-MN), Dec 9.",
      committee: "No markup. Went through Rules Committee, Dec 9.",
      first: "House 376-43, Dec 11.",
      second: "Senate voted 83-6 to start debate (Dec 14). Final vote pending.",
      cleared: "Both chambers must agree on identical text.",
      law: "Awaiting signature."
    },
    congressUrl: "https://www.congress.gov/bill/119th-congress/house-bill/11270",
    events: [
      { date: "2026-12-06", text: "House and Senate Agriculture Committee leaders released the compromise text.",
        source: { label: "Feedstuffs", url: "https://www.feedstuffs.com/policy/2026-farm-bill-nears-the-finish-line-after-senate-action" } },
      { date: "2026-12-11", text: "House passed the bill 376 to 43.",
        source: { label: "Feedstuffs", url: "https://www.feedstuffs.com/policy/2026-farm-bill-nears-the-finish-line-after-senate-action" } },
      { date: "2026-12-14", text: "Senate voted 83 to 6 to limit debate on taking up the bill.",
        source: { label: "Senate floor record", url: "https://www.senate.gov/legislative/LIS/floor_activity/12_14_2026_Senate_Floor.htm" } },
      { date: "2026-12-15", text: "Senate agreed to take up the bill by voice vote. Leadership filed cloture on a substitute amendment.",
        source: { label: "Senate floor record", url: "https://www.senate.gov/legislative/LIS/floor_activity/12_15_2026_Senate_Floor.htm" } }
    ]
  }
];
