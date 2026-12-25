// Checks the page around the President's desk: the signing deadline, what the popup says once it has passed, a pocket
// veto's label, and the footer.
//   node tests/desk.test.mjs
// Draws the page from made-up bills with the clock fixed, so it needs no network.
import { createRequire } from "node:module";
import { cpSync, mkdtempSync, mkdirSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");

const DESK = { id: "hr1", number: "H.R. 1", origin: "house", title: "Desk Act", stage: "second", updated: "2026-12-18",
  presented: true, signBy: "2026-12-30", tips: { law: "Presented to the President, Dec 18, 2026." }, events: [] };

const site = mkdtempSync(join(tmpdir(), "desk-"));
for (const part of ["index.html", "css", "js"]) cpSync(join(ROOT, part), join(site, part), { recursive: true });
mkdirSync(join(site, "data"));
const POCKET = { ...DESK, id: "hr2", number: "H.R. 2", signBy: undefined, vetoed: true, vetoFinal: true, pocketVetoed: true,
  tips: { law: "Pocket vetoed by the President, Dec 30, 2026." } };
/* A search result without a card, as Congress.gov would list a recorded pocket veto */
const LIST = { congress: 119, fields: ["type", "number", "title", "actionDate", "action", "stage"],
  bills: [["hr", 3, "Zebra Crossing Act", "2026-12-30", "Pocket Vetoed by President.", "second"]] };
/* A companion of the pocket-vetoed bill, one step behind */
POCKET.twin = { id: "s9", number: "S. 9", origin: "senate", title: "Desk Act", stage: "first", updated: "2026-12-01", tips: {}, how: "text" };
POCKET.updated = "2026-12-30";
/* Signed on the record, still waiting for its law number */
const SIGNED = { ...DESK, id: "hr4", number: "H.R. 4", signBy: "", signed: true, tips: { law: "President signed the bill, Dec 22, 2026." } };
/* On the desk after losing a floor vote on the way */
const LOST = { ...DESK, id: "hr5", number: "H.R. 5", stalled: "Senate cloture rejected 50-45 (Dec 10)" };
writeFileSync(join(site, "data", "bills.js"), "window.TRACKER = " + JSON.stringify({ bills: [DESK, POCKET, SIGNED, LOST] }) + ";\n");
/* in the news, so media buzz, which the page opens on, lists both */
writeFileSync(join(site, "data", "buzz.js"), "window.BUZZ = " + JSON.stringify({ counts: { hr1: 1, hr2: 1, hr4: 1, hr5: 1 } }) + ";\n");

const browser = await chromium.launch();
let failed = 0;

/* What the popup reads at this moment, one entry to a line */
async function open(now, reports) {
  const context = await browser.newContext({ timezoneId: "America/Los_Angeles", locale: "en-US" });
  await context.route(/^https?:/, (route) => route.request().url().endsWith("/index.json") ? route.fulfill({ json: LIST }) : route.abort());
  const page = await context.newPage();
  await page.clock.setFixedTime(new Date(now));
  if (reports) await page.addInitScript((live) => { window.LIVE = live; }, { bills: {}, reports });
  await page.goto("file://" + join(site, "index.html"));
  return page;
}
const lines = async (locator) => (await locator.innerText()).replace(/\u00a0/g, " ").split("\n");
const popup = async (now) => lines((await open(now)).locator("#hr1 .pop"));

async function check(name, actual, expected) {
  try {
    assert.deepEqual(await actual(), expected);
    console.log("ok   " + name);
  } catch (e) {
    failed++;
    console.log("FAIL " + name + "\n" + e.message);
  }
}

await check("a bill on the desk says when the window ends", () => popup("2026-12-24T17:00:00Z"),
  ["Presented to the President, Dec 18", "Sign by Dec 30"]);
await check("the window is still open late on its last day, Eastern time", () => popup("2026-12-31T04:30:00Z"),
  ["Presented to the President, Dec 18", "Sign by Dec 30"]);
await check("once the date passes, no outcome is guessed", () => popup("2026-12-31T05:30:00Z"),
  ["Window ended Dec 30. Awaiting the record"]);

/* The watcher's live file: what the news reports and the record does not show yet */
const reported = async (outcome, now = "2026-12-24T17:00:00Z", bill = "hr1") =>
  open(now, [{ bill, chamber: "President", outcome, outlets: ["AP"], at: "2026-12-24T16:00:00Z" }]);
const reportedPopup = async (outcome, now) => lines((await reported(outcome, now)).locator("#hr1 .pop"));
await check("a reported signing replaces the deadline, marked unofficial", () => reportedPopup("signed"),
  ["Presented to the President, Dec 18", "Signed, not yet official"]);
await check("so does a reported veto", () => reportedPopup("vetoed"), ["Presented to the President, Dec 18", "Vetoed, not yet official"]);
await check("a report also replaces the note that the window ended", () => reportedPopup("signed", "2026-12-31T05:30:00Z"),
  ["Presented to the President, Dec 18", "Signed, not yet official"]);
await check("the line does not move on a report",
  async () => (await reported("signed")).locator("#hr1 .main > .meter .track").getAttribute("aria-valuenow"), "80");

await check("once the record shows the signature, no report is called unofficial", async () => {
  const page = await open("2026-12-24T17:00:00Z", [{ bill: "hr4", chamber: "President", outcome: "signed", outlets: ["AP"], at: "2026-12-22T16:00:00Z" }]);
  return [...await lines(page.locator("#hr4 .pop")), await page.locator("#hr4 .unofficial").count()];
}, ["President signed, Dec 22", 0]);

await check("only the unofficial line is orange, like the History note", async () => {
  const page = await reported("signed");
  return page.locator("#hr1").evaluate((card) => {
    const color = (el) => getComputedStyle(el).color, line = card.querySelector(".pop .live");
    return [line?.textContent, !!line && color(line) === color(card.querySelector("li.unofficial")), color(card.querySelector(".pop"))];
  });
}, ["Signed, not yet official", true, "rgb(255, 255, 255)"]);

await check("a bill on the desk never shows an earlier lost vote over the report", async () => {
  const page = await reported("signed", undefined, "hr5");
  return [...await lines(page.locator("#hr5 .pop")), await page.locator("#hr5 .node.stalled").count()];
}, ["Presented to the President, Dec 18", "Signed, not yet official", 0]);

const LABEL = "Pocket vetoed by the President";
const state = async (card) => [await card.locator(".main > .meter .track").getAttribute("aria-valuetext"),
  await card.locator(".main > .meter").evaluate((m) => m.classList.contains("bad")), await card.locator(".pop").count()];
await check("a pocket veto is labeled, red like any veto that stands",
  async () => state((await open("2027-01-08T17:00:00Z")).locator("#hr2")), [LABEL, true, 0]);
await check("a search result the record calls pocket vetoed reads the same", async () => {
  const page = await open("2027-01-08T17:00:00Z");
  await page.fill("#q", "zebra");
  await page.locator("#hr3").waitFor();
  return state(page.locator("#hr3"));
}, [LABEL, true, 0]);
await check("its companion does not say it was only presented", async () => {
  const page = await open("2027-01-08T17:00:00Z");
  await page.locator("#hr2 .twintoggle").click();
  return (await page.locator("#hr2 .twin .hit").nth(3).getAttribute("aria-label")).replace(/\u00a0/g, " ");
}, "House: Superseded H.R. 2 was pocket vetoed, Dec 30, 2026");
await check("the footer explains the ten days", async () => (await lines((await open("2026-12-24T17:00:00Z")).locator("footer p").nth(1))),
  ["The 119th Congress ends on January 3, 2027. Bills still in Congress then expire. A bill on the President's desk has ten days, not counting Sundays: unsigned, it becomes law, unless Congress has adjourned and so cannot take it back (a pocket veto)."]);

await browser.close();
rmSync(site, { recursive: true, force: true });
process.exit(failed ? 1 : 0);
