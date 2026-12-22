// Checks the order of the page and searching every bill.
//   node tests/search.test.mjs
// Renders the site from the iPhone app's saved bills; the list of every bill is served by the test, so it needs no network.
import { createRequire } from "node:module";
import { cpSync, mkdtempSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const BILLS = JSON.parse(readFileSync(join(ROOT, "ios", "DonnaCore", "Tests", "DonnaCoreTests", "Fixtures", "bills.json"), "utf8"));
const many = Array.from({ length: 60 }, (_, i) => ["s", 7000 + i, `Widget Act ${i}`, "2026-01-01", "Referred.", "introduced"]);
const INDEX = {
  congress: 119, generatedAt: "2026-12-20T12:00:00Z", fields: ["type", "number", "title", "actionDate", "action", "stage"],
  bills: [["hr", 9999, "Lighthouse <b>Repair</b> Act", "2026-03-02", "Referred to the Committee on Rules.", "introduced"],
          ["sres", 9998, "A lighthouse resolution", "2026-12-01", "Agreed to in Senate.", "first"], ...many],
};

const browser = await chromium.launch();
let failed = 0;
const contexts = [];
async function open({ index = INDEX, url = "" } = {}) {
  const site = mkdtempSync(join(tmpdir(), "search-"));
  for (const part of ["index.html", "css", "js"]) cpSync(join(ROOT, part), join(site, part), { recursive: true });
  mkdirSync(join(site, "data"));
  writeFileSync(join(site, "data", "bills.js"), "window.TRACKER = " + JSON.stringify(BILLS) + ";\n");
  const context = await browser.newContext({ viewport: { width: 1000, height: 900 } });
  contexts.push(context);
  await context.route(/^https:/, (route) => !route.request().url().includes("bill-index") ? route.abort()
    : index ? route.fulfill({ json: index, headers: { "access-control-allow-origin": "*" } }) : route.fulfill({ status: 404, headers: { "access-control-allow-origin": "*" } }));
  const page = await context.newPage();
  await page.goto("file://" + join(site, "index.html") + url);
  await page.waitForSelector("#tally .total");  // drawn; a search link may match no bill of the page's own
  return page;
}
async function test(name, fn) {
  try { await fn(); console.log("ok   " + name); }
  catch (e) { failed++; console.log("FAIL " + name + "\n     " + String(e.message).split("\n").join("\n     ")); }
  finally { await Promise.all(contexts.splice(0).map((c) => c.close())); }
}
const other = (page) => page.$$eval("#more li", (rows) => rows.map((r) => r.innerText.replace(/\s+/g, " ")));
const search = async (page, q) => { await page.fill("#q", q); await page.waitForSelector("#more:not([hidden])"); };

await test("the page opens on recently moved bills, with media buzz second", async () => {
  const page = await open();
  const options = await page.$$eval("#sort option", (o) => o.map((x) => x.textContent));
  assert.deepEqual(options.slice(0, 2), ["Recently moved", "Media buzz"]);
  const ids = await page.$$eval("#list li.card", (c) => c.map((x) => x.id));
  const updated = Object.fromEntries(BILLS.bills.map((b) => [b.id, b.updated]));
  assert.deepEqual(ids.map((i) => updated[i]), ids.map((i) => updated[i]).sort().reverse());
});

await test("a bill that is not on the page is found by number, dots and spaces ignored", async () => {
  const page = await open();
  for (const q of ["hr 9999", "H.R.9999", "9999"]) {
    await search(page, q);
    const rows = await other(page);
    assert.equal(rows.length, 1, q);
    assert.match(rows[0], /H\.R\. 9999.*Lighthouse <b>Repair<\/b> Act.*Introduced/);  // shown as text, never as markup
  }
  assert.equal(await page.getAttribute("#more li a", "href"), "https://www.congress.gov/bill/119th-congress/house-bill/9999");
  assert.equal(await page.$("#list .empty"), null);  // no "no match" beside a match
});

await test("a title search finds others, newest first, and follows the chamber filter", async () => {
  const page = await open();
  await search(page, "lighthouse");
  assert.deepEqual((await other(page)).map((r) => r.match(/(H\.R\.|S\.Res\.) \d+/)[0]), ["S.Res. 9998", "H.R. 9999"]);
  await page.selectOption("#chamber", "house");
  assert.equal((await other(page)).length, 1);
});

await test("search results get no heading", async () => {
  const page = await open();
  await search(page, "lighthouse");
  assert.equal(await page.$("#more h1, #more h2, #more h3"), null);
});

await test("only 50 other results are drawn, and the page says so", async () => {
  const page = await open();
  await search(page, "widget");
  assert.equal((await other(page)).length, 50);
  assert.match(await page.innerText("#more"), /50 of 60/);
});

await test("a shared search link works once the list arrives", async () => {
  const page = await open({ url: "?q=lighthouse" });
  await page.waitForSelector("#more li");
});

await test("with no list, the page still searches its own bills and says what is missing", async () => {
  const page = await open({ index: null });
  await page.fill("#q", "zzzz");
  await page.waitForFunction(() => /could not load/i.test(document.getElementById("more").innerText));
  await page.fill("#q", "");
  assert.ok((await page.$$("#list li.card")).length > 0);
  assert.equal(await page.isVisible("#more"), false);
});

await browser.close();
process.exit(failed ? 1 : 0);
