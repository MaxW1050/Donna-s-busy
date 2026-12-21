// Checks how the page draws a bill and its partner when one of them has become law.
//   node tests/pairs.test.mjs
// Renders the site from the iPhone app's saved fixtures with the clock fixed, so it needs no network.
import { createRequire } from "node:module";
import { cpSync, mkdtempSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const FIX = join(ROOT, "ios", "DonnaCore", "Tests", "DonnaCoreTests", "Fixtures");
const NOW = "2026-12-20T20:00:00Z";
const PREFIX = { bills: "window.TRACKER = ", live: "window.LIVE = ", buzz: "window.BUZZ = " };

const browser = await chromium.launch();
let failed = 0;

/* Render the page with the fixture data, after `edit` has changed the bills (parsed JSON) */
async function open(edit = () => {}) {
  const site = mkdtempSync(join(tmpdir(), "pairs-"));
  for (const part of ["index.html", "css", "js"]) cpSync(join(ROOT, part), join(site, part), { recursive: true });
  mkdirSync(join(site, "data"));
  for (const [name, prefix] of Object.entries(PREFIX)) {
    const data = JSON.parse(readFileSync(join(FIX, name + ".json"), "utf8"));
    if (name === "bills") edit(data);
    writeFileSync(join(site, "data", name + ".js"), prefix + JSON.stringify(data) + ";\n");
  }
  const context = await browser.newContext({ timezoneId: "America/New_York", locale: "en-US", viewport: { width: 1000, height: 900 } });
  const page = await context.newPage();
  await page.clock.setFixedTime(new Date(NOW));
  await page.goto("file://" + join(site, "index.html"));
  await page.waitForSelector("#list li.card");
  return page;
}
async function openTwin(page, id) {
  await page.click(`#${id} .twintoggle`);
  await page.waitForSelector(`#tw-${id} .meter`);
  return `#tw-${id}`;
}
async function tipOver(page, selector, i) {
  await page.dispatchEvent(`${selector} .hit:nth-child(${i + 1})`, "mouseover");
  return page.evaluate(() => { const t = document.getElementById("tip"); return t.hidden ? null : t.innerText.replace(/\u00a0/g, " "); });
}
async function test(name, fn) {
  try { await fn(); console.log("ok   " + name); }
  catch (e) { failed++; console.log("FAIL " + name + "\n     " + String(e.message).split("\n").join("\n     ")); }
}

await test("a twin whose partner became law stops at a dashed stop, grey, with nothing after it", async () => {
  const page = await open();
  const twin = await openTwin(page, "hr8552");  // S. 4487 never left Introduced; H.R. 8552 is law
  const meter = `${twin} .meter`;
  assert.ok(await page.$(`${meter}.gone`), "the twin's line is marked gone");
  assert.equal((await page.$$(`${meter} .track > .node`)).length, 2, "only the reached station and the dashed stop are drawn");
  assert.ok(await page.$(`${meter} .track > .node.done`), "the reached station is filled");
  assert.ok(await page.$(`${meter} .track > .node.gone-stop`), "the first station it never reached is dashed");
  assert.deepEqual(await page.$$eval(`${meter} .scale span`, (s) => s.map((x) => x.textContent)), ["Introduced", "Committee"]);
  assert.equal(await page.$(`${twin} .merge path`), null, "no line rises to the other bill's President station");
  assert.equal(await page.$(`${meter} .pop`), null, "a superseded line has no next-session popup");
});

await test("tapping the dashed stop says the other bill became law", async () => {
  const page = await open();
  const twin = await openTwin(page, "hr8552");
  assert.equal(await tipOver(page, `${twin} .meter`, 1), "Superseded\nH.R. 8552 became law, Nov 23");
});

await test("a bill whose partner is only on the President's desk keeps its normal line", async () => {
  const page = await open();
  assert.equal(await page.$("#s4631 .meter.gone"), null);
  assert.equal((await page.$$("#s4631 .meter .track > .node")).length, 5);
  const twin = await openTwin(page, "s4631");
  assert.equal(await page.$(`${twin} .meter.gone`), null, "H.R. 5578 is not grey while S. 4631 awaits signature");
});

await test("a partner line that is not grey shows the next-session popup on its waiting station", async () => {
  const page = await open();
  const twin = await openTwin(page, "s4631");  // H.R. 5578 passed the House; the Senate is next
  const pop = (await page.textContent(`${twin} .meter .pop`)).replace(/\u00a0/g, " ");
  assert.match(pop, /^Next session Dec 21, 10 AM ET$/);
  assert.notEqual(await page.$eval(`${twin} .meter .pop`, (el) => el.style.width), "", "the popup is fitted to its text when the companion opens");
});

await test("a superseded line says so to a screen reader", async () => {
  const page = await open();
  const twin = await openTwin(page, "hr8552");
  assert.match(await page.getAttribute(`${twin} .track`, "aria-valuetext"), /superseded/i);
});

await test("a tracked bill whose partner became law draws its own line grey too", async () => {
  const page = await open((data) => {
    const b = data.bills.find((x) => x.id === "s2437");
    b.twin.stage = "law";  // pretend H.R. 3857 was signed
  });
  assert.ok(await page.$("#s2437 > .main > .meter.gone"), "S. 2437's own line is grey");
  assert.equal((await page.$$("#s2437 > .main > .meter .track > .node")).length, 5, "it had reached the second chamber, so the dashed stop is the President");
});

await browser.close();
if (failed) { console.log(`\n${failed} failed`); process.exit(1); }
console.log("\nall passed");
