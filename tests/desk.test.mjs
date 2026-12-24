// Checks the popup over a bill on the President's desk: the signing deadline, and what it says once that has passed.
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
writeFileSync(join(site, "data", "bills.js"), "window.TRACKER = " + JSON.stringify({ bills: [DESK] }) + ";\n");

const browser = await chromium.launch();
let failed = 0;

/* What the popup reads at this moment, one entry to a line */
async function popup(now) {
  const context = await browser.newContext({ timezoneId: "America/Los_Angeles", locale: "en-US" });
  await context.route(/^https?:/, (route) => route.abort());
  const page = await context.newPage();
  await page.clock.setFixedTime(new Date(now));
  await page.goto("file://" + join(site, "index.html"));
  const text = await page.locator(".card .pop").innerText();
  await context.close();
  return text.replace(/\u00a0/g, " ").split("\n");
}

async function check(name, now, lines) {
  try {
    assert.deepEqual(await popup(now), lines);
    console.log("ok   " + name);
  } catch (e) {
    failed++;
    console.log("FAIL " + name + "\n" + e.message);
  }
}

await check("a bill on the desk says when the window ends", "2026-12-24T17:00:00Z",
  ["Presented to the President, Dec 18", "Sign by Dec 30"]);
await check("the window is still open late on its last day, Eastern time", "2026-12-31T04:30:00Z",
  ["Presented to the President, Dec 18", "Sign by Dec 30"]);
await check("once the date passes, no outcome is guessed", "2026-12-31T05:30:00Z",
  ["Window ended Dec 30. Awaiting the record"]);

await browser.close();
rmSync(site, { recursive: true, force: true });
process.exit(failed ? 1 : 0);
