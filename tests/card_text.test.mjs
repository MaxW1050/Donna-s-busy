// Checks the text on a card: headlines, the More button and the official title of a bill with no description.
//   node tests/card_text.test.mjs
import { createRequire } from "node:module";
import { cpSync, mkdtempSync, mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");

const WHO = "Sponsored by Rep. Ann Lee (D-ME).";
const LONG = "This bill repairs lighthouses along every coast of the United States. ".repeat(7) + WHO;
const bill = (n, more) => ({
  id: "hr" + n, congress: 119, number: "H.R. " + n, origin: "house", title: "Lighthouse Act " + n, summary: LONG, stage: "committee",
  updated: "2026-12-01", tips: {}, events: [], congressUrl: "https://www.congress.gov/bill/119th-congress/house-bill/" + n, ...more,
});
const BILLS = { generatedAt: "2026-12-20T12:00:00Z", bills: [
  bill(1),
  bill(2, { summary: "Short and sweet, and there is no more to say. " + WHO }),
  bill(3, { summary: WHO, longTitle: "To provide for the repair of lighthouses, " + "and of the keepers' cottages, ".repeat(12) + "and for other purposes." }),
  bill(4, { summary: WHO, longTitle: "Lighthouse act 4." }),  // says what the heading already does
  bill(5, { summary: "", longTitle: "To mend <b>lamps</b>." }),
] };
const headline = (n, more) => ({ title: "Headline <" + n + ">", url: "https://news.example/" + n, source: "Outlet " + n, date: "2026-12-1" + n, ...more });
const BUZZ = { counts: { hr1: 4, hr2: 1, hr3: 1, hr4: 1, hr5: 1 }, headlines: {
  hr1: [headline(3), headline(2), headline(1), headline(0)],
  hr2: [headline(1, { url: "javascript:alert(1)" })],
  hr9: [headline(1)],
} };

const browser = await chromium.launch();
const site = mkdtempSync(join(tmpdir(), "card-text-"));
for (const part of ["index.html", "css", "js"]) cpSync(join(ROOT, part), join(site, part), { recursive: true });
mkdirSync(join(site, "data"));
writeFileSync(join(site, "data", "bills.js"), "window.TRACKER = " + JSON.stringify(BILLS) + ";\n");
writeFileSync(join(site, "data", "buzz.js"), "window.BUZZ = " + JSON.stringify(BUZZ) + ";\n");
let failed = 0;
async function test(name, fn, width = 1000) {
  const context = await browser.newContext({ viewport: { width, height: 900 } });
  await context.route(/^https?:/, (route) => route.abort());
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.goto("file://" + join(site, "index.html"));
  await page.waitForSelector("#list li.card");
  try { await fn(page); assert.deepEqual(errors, []); console.log("ok   " + name); }
  catch (e) { failed++; console.log("FAIL " + name + "\n     " + String(e.message).split("\n").join("\n     ")); }
  finally { await context.close(); }
}

await test("a bill in the news lists at most three linked headlines, in the order published", async (page) => {
  const news = page.locator("#hr1 .news");
  assert.equal(await news.locator("h3").textContent(), "In the news");
  assert.deepEqual(await news.locator("a").allTextContents(), ["Headline <3>", "Headline <2>", "Headline <1>"]);
  const first = news.locator("a").first();
  assert.equal(await first.getAttribute("href"), "https://news.example/3");
  assert.equal(await first.getAttribute("target"), "_blank");
  assert.match(await news.locator("li").first().textContent(), /Outlet 3, Dec 13, 2026/);
});

await test("no headline block without a web link, or on a card outside media buzz", async (page) => {
  assert.equal(await page.locator("#hr2 .news").count(), 0);
  assert.equal(await page.locator("#hr3 .news").count(), 0);
});

await test("More opens the whole description and a Congress.gov link, and Less closes it", async (page) => {
  const more = page.locator("#hr1 .fulltoggle"), sum = page.locator("#hr1 .sum");
  const link = sum.locator("a");
  assert.equal(await more.textContent(), "More");
  assert.equal(await link.isVisible(), false);
  const closed = (await sum.boundingBox()).height;
  await more.click();
  assert.equal(await more.textContent(), "Less");
  assert.equal(await more.getAttribute("aria-expanded"), "true");
  assert.ok((await sum.boundingBox()).height > closed);
  assert.equal(await link.textContent(), "Congress.gov");
  assert.equal(await link.getAttribute("href"), BILLS.bills[0].congressUrl);
  const look = (l) => l.evaluate((a) => { const s = getComputedStyle(a); return [s.color, s.borderBottom, s.textDecorationLine, s.fontWeight].join(); });
  assert.equal(await look(link), await page.evaluate(() => {  // like any source link
    const a = document.body.appendChild(document.createElement("a"));
    a.href = "#"; const s = getComputedStyle(a);
    return [s.color, s.borderBottom, s.textDecorationLine, s.fontWeight].join();
  }));
  await more.click();
  assert.equal((await sum.boundingBox()).height, closed);
}, 500);

await test("no More button when the description already shows in full", async (page) => {
  assert.equal(await page.locator("#hr2 .fulltoggle").isVisible(), false);
});

await test("More appears when a narrower screen cuts the description off", async (page) => {
  assert.equal(await page.locator("#hr2 .fulltoggle").isVisible(), false);
  await page.setViewportSize({ width: 320, height: 900 });
  await page.locator("#hr2 .fulltoggle").waitFor({ state: "visible", timeout: 2000 });
});

await test("an opened description stays open when the list is drawn again", async (page) => {
  await page.click("#hr1 .fulltoggle");
  /* a floor note arrives, as it does on an open page */
  await page.route("https://donna-live.pages.dev/**", (route) => route.fulfill({ headers: { "access-control-allow-origin": "*" },
    json: { checkedAt: "2030-01-01T00:00:00Z", bills: { hr2: { note: "House cloture agreed", at: "2030-01-01T00:00:00Z", chamber: "House" } } } }));
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await page.locator("#hr2 .pop").waitFor();
  assert.equal(await page.locator("#hr1 .fulltoggle").getAttribute("aria-expanded"), "true");
});

await test("an opened description keeps its Less button when a wider screen fits it all", async (page) => {
  await page.setViewportSize({ width: 320, height: 900 });
  await page.click("#hr2 .fulltoggle");
  await page.setViewportSize({ width: 1000, height: 900 });
  await page.route("https://donna-live.pages.dev/**", (route) => route.fulfill({ headers: { "access-control-allow-origin": "*" },
    json: { checkedAt: "2030-01-01T00:00:00Z", bills: { hr1: { note: "House cloture agreed", at: "2030-01-01T00:00:00Z", chamber: "House" } } } }));
  await page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  await page.locator("#hr1 .pop").waitFor();
  assert.equal(await page.locator("#hr2 .fulltoggle").isVisible(), true);
});

await test("a bill with no description shows its official title over the sponsor, two lines at most", async (page) => {
  const title = page.locator("#hr3 .longtitle");
  assert.match(await title.textContent(), /^To provide for the repair/);
  const lines = await title.evaluate((p) => p.clientHeight / parseFloat(getComputedStyle(p).lineHeight));
  assert.ok(Math.round(lines) === 2, "lines: " + lines);
  assert.equal(await page.locator("#hr3 .sum").textContent(), WHO);
  assert.equal(await page.locator("#hr3 .fulltoggle").count(), 0);
  assert.equal(await page.locator("#hr5 .longtitle").textContent(), "To mend <b>lamps</b>.");
}, 400);

await test("an official title that only repeats the heading is left out", async (page) => {
  assert.equal(await page.locator("#hr4 .longtitle").count(), 0);
});

await browser.close();
process.exit(failed ? 1 : 0);
